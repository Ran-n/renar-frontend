#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:40:00.000000
Revised: 2026/12/07 17:22:54.866815

Streams an update's APK into its `.part` file. A dropped connection resumes
from the bytes already on disk (HTTP Range); a cancel (the app closing) stops
the stream at its next chunk. Whether the finished file is the signed release
is checked here, by `app_update_release.file_problem`.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import httpx
from app_update_release import FILE_CHUNK, file_problem

_log = logging.getLogger(__name__)

# A download that drops is resumed from the bytes already on disk this many
# times in all, pausing a little longer before each try.
_DOWNLOAD_ATTEMPTS = 3
_RETRY_PAUSE_S = 2.0


class DownloadCancelled(Exception):
    """Raised inside a download once its cancel event is set."""


@dataclass(frozen=True)
class _Run:
    """One download's announced size, its cancel switch and its progress callback."""

    expected: int
    cancel: threading.Event
    on_percent: Callable[[int], None]


class Downloader:
    """Fetches one release's APK. Built per download, so a session that was swapped meanwhile is the one used."""

    def __init__(self, api, client_factory: Callable[[], httpx.Client], abi: str):
        self._api = api
        self._client_factory = client_factory
        self._abi = abi

    # Size reason: over the limits until BACKLOG B67 splits it.
    def fetch(self, release: dict, part: Path, cancel: threading.Event, on_percent: Callable[[int], None]) -> bool:
        """Stream the APK into `part` until it has the announced size, then
        whether its SHA-256 is the announced one. A dropped connection is
        resumed, up to `_DOWNLOAD_ATTEMPTS` tries in all; the last failure
        propagates. Raises DownloadCancelled when `cancel` is set."""
        run = _Run(release["size_bytes"], cancel, on_percent)
        part.parent.mkdir(parents=True, exist_ok=True)
        url = self._api.app_release_download_url(release)
        for attempt in range(1, _DOWNLOAD_ATTEMPTS + 1):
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
        problem = (
            f"{written} of {run.expected} bytes" if written != run.expected else file_problem(release, part, self._abi)
        )
        if problem:
            _log.error("downloaded update %s is damaged or not the signed release: %s", release["version"], problem)
        return problem is None

    def _stream_into(self, url: str, part: Path, run: _Run) -> None:
        """Append the bytes `part` lacks: a Range request from its current end
        when it has some (a server that ignores Range sends everything again,
        and the file restarts)."""
        offset = part.stat().st_size if part.exists() else 0
        if offset >= run.expected:
            return
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        with self._client_factory() as client, client.stream("GET", url, headers=headers) as response:
            response.raise_for_status()
            resumed = offset > 0 and response.status_code == 206
            written = offset if resumed else 0
            with part.open("ab" if resumed else "wb") as out:
                self._write_chunks(response, out, written, run)

    # Size reason: over the limits until BACKLOG B67 splits it.
    def _write_chunks(self, response: httpx.Response, out: BinaryIO, written: int, run: _Run) -> None:
        """Write the streamed body to `out`, reporting progress, and stop once it runs past the announced size."""
        for chunk in response.iter_bytes(FILE_CHUNK):
            if run.cancel.is_set():
                raise DownloadCancelled
            out.write(chunk)
            written += len(chunk)
            if written > run.expected:
                break
            run.on_percent(min(99, written * 100 // max(run.expected, 1)))
