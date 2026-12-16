#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:29.542824
Revised: 2026/12/14 03:22:04.396934

Streams a desktop release's zip into the update cache: HTTPS only (redirects included), at most 200 MiB, stopped by a
cancel at the next chunk, by 60 s without data, or by 30 minutes in all. A file that doesn't verify is deleted.

The zip is written to `<name>.part` and renamed once `signature.verify_file` has accepted it, so a finished file is
always the signed one. There is no resume: a failed download starts again from zero next time.
"""

import enum
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from api_client import InsecureRedirectError, new_http_client
from app_update_release import MAX_RELEASE_BYTES
from update import LOGGER_NAME
from update.check import Offer
from update.signature import verify_file

_log = logging.getLogger(LOGGER_NAME)

MAX_BYTES = MAX_RELEASE_BYTES  # the spec's 200 MiB cap
STALL_S = 60.0  # no data for this long stops the download (the httpx read timeout)
DEADLINE_S = 30 * 60.0  # the whole download, in clock seconds
CONNECT_S = 10.0
CHUNK = 64 * 1024
FIRST_BYTE_WARN_S = 60.0  # a first byte later than this, counted from the request, is logged (the download goes on)
RATE_WINDOW_S = 10.0  # the transfer rate is judged once this long has passed since the first byte
RATE_FLOOR = 20 * 1024  # bytes per second; a slower transfer is logged (the download goes on)


class Reason(enum.StrEnum):
    TOO_LARGE = "too_large"  # announced or received more than MAX_BYTES
    NOT_HTTPS = "not_https"  # the link, or a redirect it led to, isn't https
    STALLED = "stalled"  # no data for STALL_S, or the server never answered
    DEADLINE = "deadline"  # still running after DEADLINE_S
    CANCELLED = "cancelled"  # the user's Cancel, or the app closed, while the download ran
    FAILED = "failed"  # a network or HTTP error, or the disk
    DAMAGED = "damaged"  # the BLAKE3 hash or the size differs from the release's
    UNSIGNED = "unsigned"  # the release key's signature over the bytes doesn't hold
    NO_BLAKE3 = "no_blake3"  # this build cannot verify a download


class DownloadError(Exception):
    """A download that did not produce a verified file; `reason` says why, `detail` is for the log."""

    def __init__(self, reason: Reason, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else str(reason))
        self.reason = reason


def default_client(user_agent: str = "Renar") -> httpx.Client:
    return new_http_client(
        timeout=httpx.Timeout(CONNECT_S, read=STALL_S),
        follow_redirects=True,
        headers={"User-Agent": user_agent},
    )


def _refuse_plain_http(request: httpx.Request) -> None:
    if request.url.scheme != "https":
        raise DownloadError(Reason.NOT_HTTPS, "a request was about to go to an address that isn't https")


@dataclass(frozen=True)
class Transfer:
    """How a download runs: its cancel switch, progress callback, clock, and the HTTP client it uses."""

    cancel: threading.Event
    on_percent: Callable[[int], None] = field(default=lambda _p: None)
    clock: Callable[[], float] = time.monotonic
    client_factory: Callable[[], httpx.Client] = default_client


@dataclass
class _Pace:
    """When the bytes came. A slow first byte and a slow rate are each logged once; the download itself goes on."""

    started: float  # the request's start, on the transfer's clock
    clock: Callable[[], float]
    first_at: float | None = None
    written: int = 0
    slow_rate_logged: bool = False

    def arrived(self, size: int) -> None:
        now = self.clock()
        if self.first_at is None:
            self.first_at = now
            if now - self.started > FIRST_BYTE_WARN_S:
                _log.warning("the update download's first byte took %.0f s", now - self.started)
        self.written += size
        elapsed = now - self.first_at
        if not self.slow_rate_logged and elapsed >= RATE_WINDOW_S and self.written < RATE_FLOOR * elapsed:
            self.slow_rate_logged = True
            _log.warning(
                "the update download runs at %.1f KiB/s, below %d KiB/s",
                self.written / elapsed / 1024,
                RATE_FLOOR // 1024,
            )


@dataclass(frozen=True)
class _Run:
    transfer: Transfer
    deadline: float
    pace: _Pace


def fetch(offer: Offer, dest: Path, transfer: Transfer) -> Path:
    """Download the offer's zip to `dest`, verified; DownloadError (with the reason) when it can't be."""
    if offer.zip.size is not None and offer.zip.size > MAX_BYTES:
        raise DownloadError(Reason.TOO_LARGE, f"the release announces {offer.zip.size} bytes")
    part = dest.with_name(dest.name + ".part")
    part.parent.mkdir(parents=True, exist_ok=True)
    started = transfer.clock()
    run = _Run(transfer, started + DEADLINE_S, _Pace(started, transfer.clock))
    try:
        _stream(offer, part, run)
        problem, detail = verify_file(part, offer)
        if problem is not None:
            raise DownloadError(Reason(problem), detail)
        part.replace(dest)
    except DownloadError as exc:
        _discard(part)
        _log.debug("downloaded update %s refused: %s", offer.release.version, exc)  # the job logs the failure
        raise
    except OSError as exc:
        _discard(part)
        # the job logs the failure once, at ERROR; this is the traceback for a developer
        _log.debug("could not keep the downloaded update %s: %s", offer.release.version, exc, exc_info=True)
        raise DownloadError(Reason.FAILED, f"could not check or keep the download: {exc}") from exc
    return dest


def _discard(part: Path) -> None:
    try:
        part.unlink(missing_ok=True)
    except OSError:
        _log.warning("could not delete the unfinished update download %s", part, exc_info=True)


def _stream(offer: Offer, part: Path, run: _Run) -> None:
    """Write the body of the zip to `part`; DownloadError for every limit and for transport failures."""
    try:
        with run.transfer.client_factory() as client:
            client.event_hooks["request"].append(_refuse_plain_http)
            with client.stream("GET", offer.zip.url) as response:
                response.raise_for_status()
                _write_body(response, part, run)
    except httpx.TimeoutException as exc:
        raise DownloadError(Reason.STALLED, str(exc)) from exc
    except InsecureRedirectError as exc:
        raise DownloadError(Reason.NOT_HTTPS, str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise DownloadError(Reason.FAILED, f"the server answered {exc.response.status_code}") from exc
    except httpx.TransportError as exc:
        raise DownloadError(Reason.FAILED, str(exc)) from exc
    except OSError as exc:
        raise DownloadError(Reason.FAILED, f"could not write the download: {exc}") from exc


def _announced_size(response: httpx.Response) -> int | None:
    """The Content-Length, when it can be compared with the decoded body: none when the body is encoded.

    An encoded body's length counts the encoded bytes, while the chunks written are decoded, so they are not equal.
    """
    encoding = response.headers.get("content-encoding", "identity").strip().lower()
    announced = response.headers.get("content-length")
    if encoding not in ("", "identity") or not announced or not announced.isascii() or not announced.isdigit():
        return None
    return int(announced)


def _write_body(response: httpx.Response, part: Path, run: _Run) -> None:
    total = _announced_size(response)
    if total is not None and total > MAX_BYTES:
        raise DownloadError(Reason.TOO_LARGE, f"the server announces {total} bytes")
    written = 0
    with part.open("wb") as out:
        for chunk in response.iter_bytes(CHUNK):
            _check_running(run)
            run.pace.arrived(len(chunk))
            written += len(chunk)
            if written > MAX_BYTES:
                raise DownloadError(Reason.TOO_LARGE, "more than 200 MiB arrived")
            out.write(chunk)
            if total:
                run.transfer.on_percent(min(99, written * 100 // total))
    if total is not None and written != total:
        raise DownloadError(Reason.DAMAGED, f"{written} of {total} bytes")


def _check_running(run: _Run) -> None:
    if run.transfer.cancel.is_set():
        raise DownloadError(Reason.CANCELLED)
    if run.transfer.clock() > run.deadline:
        raise DownloadError(Reason.DEADLINE, f"not finished after {DEADLINE_S:.0f} seconds")
