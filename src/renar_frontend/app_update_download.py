#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:40:00.000000
Revised: 2026/12/14 18:21:15.702753

Streams an update's APK into its `.part` file. A dropped connection resumes
from the bytes already on disk (HTTP Range); a cancel (the app closing) stops
the stream at its next chunk. Whether the finished file is the signed release
is checked here, by `app_update_release.file_problem`.
"""

import logging
import math
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import httpx

from api_client import InsecureRedirectError
from app_update_release import MAX_RELEASE_BYTES, Verdict, file_verdict

_log = logging.getLogger(__name__)

# A download that drops is resumed from the bytes already on disk this many
# times in all, pausing a little longer before each try.
_DOWNLOAD_ATTEMPTS = 3
_RETRY_PAUSE_S = 2.0
# The whole download, retries included, must finish within this many seconds.
DOWNLOAD_DEADLINE_S = 30 * 60


class DownloadCancelled(Exception):
    """Raised inside a download once its cancel event is set."""


class DownloadTimedOut(Exception):
    """Raised when a download runs past DOWNLOAD_DEADLINE_S. Not a transport error, so it is never retried."""


class DownloadTooLarge(Exception):
    """Raised before any byte is requested when the release announces more than MAX_RELEASE_BYTES."""


class DownloadNotHttps(Exception):
    """Raised before a request is sent to an address that isn't https, including a redirect's next hop."""


@contextmanager
def _not_https_refusal() -> Iterator[None]:
    """A built copy's client refuses a plain-http hop before the download's own hook sees it (api_client raises
    InsecureRedirectError): the same refusal as the download's, so it is reported the same way."""
    try:
        yield
    except InsecureRedirectError as exc:
        raise DownloadNotHttps(str(exc)) from exc


def refuse_plain_http(request: httpx.Request) -> None:
    """httpx request hook: every request of a download, redirect hops included, must be https.

    The address is left out of the message: a download link may carry a token.
    """
    if request.url.scheme != "https":
        raise DownloadNotHttps("a request was about to go to an address that isn't https")


@dataclass(frozen=True)
class _Run:
    """One download's announced size, its cancel switch, its progress callback and its deadline on the clock."""

    expected: int
    cancel: threading.Event
    on_percent: Callable[[int], None]
    deadline: float = math.inf


@dataclass(frozen=True)
class DownloadSetup:
    """How a download reaches the server (`client_factory`), which CPU build it fetches (`abi`), and the `clock`
    its deadline is read from."""

    client_factory: Callable[[], httpx.Client]
    abi: str
    clock: Callable[[], float] = time.monotonic


class Downloader:
    """Fetches one release's APK. Built per download, so a session that was swapped meanwhile is the one used."""

    def __init__(self, api, setup: DownloadSetup):
        self._api = api
        self._client_factory = setup.client_factory
        self._abi = setup.abi
        self._clock = setup.clock

    # Size reason: over the limits until BACKLOG B67 splits it.
    def fetch(self, release: dict, part: Path, cancel: threading.Event, on_percent: Callable[[int], None]) -> Verdict:
        """Stream the APK into `part` until it has the announced size, then return its verdict: damaged when the size
        or SHA-256 is wrong, unsigned when the release signature doesn't hold, else intact. A dropped connection is
        resumed, up to `_DOWNLOAD_ATTEMPTS` tries in all; the last failure propagates. Raises DownloadCancelled when
        `cancel` is set, DownloadTimedOut when DOWNLOAD_DEADLINE_S has passed since the call began, and
        DownloadTooLarge for an announced size over MAX_RELEASE_BYTES."""
        run = _Run(release["size_bytes"], cancel, on_percent, self._clock() + DOWNLOAD_DEADLINE_S)
        if run.expected > MAX_RELEASE_BYTES:
            raise DownloadTooLarge(f"the release announces {run.expected} bytes")
        part.parent.mkdir(parents=True, exist_ok=True)
        url = self._api.app_release_download_url(release)
        for attempt in range(1, _DOWNLOAD_ATTEMPTS + 1):
            self._check_deadline(run)
            try:
                self._stream_into(url, part, run)
                break
            except httpx.TransportError as exc:
                if attempt == _DOWNLOAD_ATTEMPTS:
                    raise
                _log.warning(
                    "update download interrupted (%s): resuming, attempt %d of %d", exc, attempt + 1, _DOWNLOAD_ATTEMPTS
                )
                if cancel.wait(_RETRY_PAUSE_S * attempt):
                    raise DownloadCancelled from exc
        written = part.stat().st_size
        if written != run.expected:
            verdict, problem = Verdict.DAMAGED, f"{written} of {run.expected} bytes"
        else:
            verdict, problem = file_verdict(release, part, self._abi)
        if problem:
            _log.error("downloaded update %s is damaged or not the signed release: %s", release["version"], problem)
        return verdict

    def _check_deadline(self, run: _Run) -> None:
        """Raise DownloadTimedOut once the run's deadline has passed on the clock."""
        if self._clock() > run.deadline:
            raise DownloadTimedOut(f"not finished after {DOWNLOAD_DEADLINE_S} seconds")

    def _stream_into(self, url: str, part: Path, run: _Run) -> None:
        """Append the bytes `part` lacks: a Range request from its current end
        when it has some (a server that ignores Range sends everything again,
        and the file restarts)."""
        offset = part.stat().st_size if part.exists() else 0
        if offset >= run.expected:
            return
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        with self._client_factory() as client, _not_https_refusal():
            client.event_hooks["request"].append(refuse_plain_http)
            with client.stream("GET", url, headers=headers) as response:
                response.raise_for_status()
                resumed = offset > 0 and response.status_code == 206
                written = offset if resumed else 0
                with part.open("ab" if resumed else "wb") as out:
                    self._write_chunks(response, out, written, run)

    # Size reason: over the limits until BACKLOG B67 splits it.
    def _write_chunks(self, response: httpx.Response, out: BinaryIO, written: int, run: _Run) -> None:
        """Write the streamed body to `out`, reporting progress, and stop once it runs past the announced size."""
        # each piece as it arrives (not 64 KiB at a time), so a slow server still meets the cancel and deadline checks
        for chunk in response.iter_bytes():
            if run.cancel.is_set():
                raise DownloadCancelled
            self._check_deadline(run)
            out.write(chunk)
            written += len(chunk)
            if written > run.expected:
                break
            run.on_percent(min(99, written * 100 // max(run.expected, 1)))
