#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/18 21:00:00.000000
Revised: 2026/12/14 01:03:31.506361

Persistent on-device cache for poster/avatar images.

Flet's `ft.Image` is Flutter's stock `NetworkImage`, which only keeps an
in-memory LRU cache for the life of the running process — nothing is kept
across app restarts on desktop/mobile (the web build gets this for free
from the browser's own HTTP cache, which does honor our backend's
`Cache-Control: immutable` header). This module adds that missing layer for
desktop/mobile: once an image has been shown, it's saved under the
platform's app-cache directory and reused on the next cold start instead of
going over the network again, even though the server would answer fast.
"""

import hashlib
import itertools
import logging
import os
import threading
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import httpx

from api_client import _tls_context, new_http_client

_log = logging.getLogger(__name__)

_cache_dir: Path | None = None
_inflight: set[str] = set()
_inflight_lock = threading.Lock()

# Bounded so a grid full of cache-misses (e.g. 30-40 posters on first Explore
# open) doesn't fire that many concurrent threads/connections at once —
# each is its own TCP+TLS handshake to the backend's image proxy, and doing
# them all at once was measurably slowing down the very load they're meant
# to make faster next time. A shared client also reuses connections instead
# of establishing a new one per image.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="poster-warm")
_pending_warmups: set[Future] = set()
_pending_lock = threading.Lock()
_client: httpx.Client | None = None  # built by _http() on the first fetch
_client_lock = threading.Lock()


# About 5,000 posters. Pruned at every start and every _PRUNE_EVERY images.
_MAX_CACHE_BYTES = 200 * 1024 * 1024
_PRUNE_EVERY = 200
_LEFTOVER_AGE_S = 600.0  # a .tmp file this old belongs to a write that died
_saved_count = itertools.count(1)


def _submit(task, *args) -> None:
    """Queue a background job, remembered until it runs so stop() can drop it."""
    future = _executor.submit(task, *args)
    with _pending_lock:
        _pending_warmups.add(future)
    future.add_done_callback(_forget)


def _forget(future: Future) -> None:
    with _pending_lock:
        _pending_warmups.discard(future)


def stop() -> None:
    """Quit: drop the warm-ups still queued. A download already running
    finishes on its own, bounded by its timeout, so quitting doesn't wait on
    a grid of posters the app no longer shows."""
    with _pending_lock:
        pending = list(_pending_warmups)
    for future in pending:
        future.cancel()


def init(path: str | None) -> None:
    """Call once at startup with `StoragePaths.get_application_cache_directory()`
    (or leave unset on web, where this cache is a no-op — the browser already
    disk-caches immutable responses)."""
    global _cache_dir
    if not path:
        return
    directory = Path(path) / "posters"
    directory.mkdir(parents=True, exist_ok=True)
    _cache_dir = directory
    _submit(_prune, directory)


def _prune(directory: Path) -> None:
    """Delete half-written leftovers, then the oldest images over
    `_MAX_CACHE_BYTES` (each is simply fetched again if it's needed)."""
    try:
        files = list(directory.iterdir())
    except OSError:
        _log.warning("could not prune the image disk cache %s", directory, exc_info=True)
        return
    known = [(stat, file) for file in files if (stat := _stat(file)) is not None]
    kept = 0
    for stat, file in sorted(known, key=lambda pair: pair[0].st_mtime, reverse=True):
        leftover = file.suffix == ".tmp" and time.time() - stat.st_mtime > _LEFTOVER_AGE_S
        if leftover or kept + stat.st_size > _MAX_CACHE_BYTES:
            _delete(file)
        else:
            kept += stat.st_size


def _stat(file: Path) -> os.stat_result | None:
    """None for a file that is gone (a finished write renames its .tmp) or
    can't be read: it must not stop the others from being pruned."""
    try:
        return file.stat()
    except FileNotFoundError:
        return None
    except OSError:
        _log.warning("could not read the cached image %s", file, exc_info=True)
        return None


def _delete(file: Path) -> None:
    try:
        file.unlink(missing_ok=True)
    except OSError:
        _log.warning("could not delete the cached image %s", file, exc_info=True)


def _key(src: str) -> str:
    suffix = Path(src).suffix
    if suffix not in (".jpg", ".jpeg", ".png", ".webp"):
        suffix = ".jpg"
    return hashlib.sha256(src.encode()).hexdigest() + suffix


def cached_path(src: str) -> Path | None:
    """Local file already holding `src`'s bytes, or None if not cached (or
    disk caching is unavailable on this platform)."""
    if _cache_dir is None:
        return None
    path = _cache_dir / _key(src)
    return path if path.is_file() else None


def warm(src: str) -> None:
    """Fetch `src` in the background and save it for next app start.

    Fire-and-forget: the current render already shows `src` over the
    network as usual, this only saves a copy for later. No-op when disk
    caching isn't available, already cached, or a fetch for the same URL
    is already in flight (a grid can ask for the same poster from several
    cards before the first fetch finishes).
    """
    if _cache_dir is None or cached_path(src) is not None:
        return
    with _inflight_lock:
        if src in _inflight:
            return
        _inflight.add(src)

    def _fetch() -> None:
        try:
            _fetch_and_save(src, _cache_dir / _key(src))
        except Exception:
            _log.warning("could not warm image disk cache for %s", src, exc_info=True)
        finally:
            with _inflight_lock:
                _inflight.discard(src)

    _submit(_fetch)


def _http() -> httpx.Client:
    """The shared client, built on first use with the process's TLS context (api_client._tls_context), as every
    other client is. Built here rather than at import, so the certificates load on the worker thread."""
    global _client
    with _client_lock:
        if _client is None:
            _client = new_http_client(timeout=15, follow_redirects=True, verify=_tls_context())
        return _client


def _fetch_and_save(src: str, final_path: Path) -> None:
    resp = _http().get(src)
    content_type = resp.headers.get("content-type", "")
    if resp.status_code != 200 or not content_type.startswith("image/"):
        # an error, or a Wi-Fi sign-in page answering 200 for everything:
        # saved under the image's name it would be a broken image for good
        _log.info("not caching %s: HTTP %s, %s", src, resp.status_code, content_type or "no content type")
        return
    _save(final_path, resp.content)
    if next(_saved_count) % _PRUNE_EVERY == 0:
        _prune(final_path.parent)


def _save(final_path: Path, content: bytes) -> None:
    """Write to a sibling temp file, then atomically rename it into place.

    `Path.write_bytes` alone creates/truncates the target at open() time,
    before the bytes land — a concurrent reader (e.g. the same poster shown on
    a second card, or another `warm()` call racing this one) that calls
    `cached_path()` in that window sees a real, `is_file()`-true but incomplete
    file, and Image decoding fails on it as a broken image. The rename is
    atomic on both POSIX and Windows, so any reader only ever sees the old
    (missing) path or the fully-written new one, never a partial file."""
    tmp_path = final_path.parent / f".{final_path.name}.{uuid.uuid4().hex}.tmp"
    try:
        tmp_path.write_bytes(content)
        os.replace(tmp_path, final_path)
    finally:
        tmp_path.unlink(missing_ok=True)
