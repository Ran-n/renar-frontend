#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/18 21:00:00.000000
Revised: 2026/08/18 10:36:53.330037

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
import logging
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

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
_client = httpx.Client(timeout=15, follow_redirects=True)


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
            resp = _client.get(src)
            if resp.status_code == 200:
                # Write to a sibling temp file, then atomically rename it into
                # place. `Path.write_bytes` alone creates/truncates the target
                # at open() time, before the bytes land — a concurrent reader
                # (e.g. the same poster shown on a second card, or another
                # `warm()` call racing this one) that calls `cached_path()` in
                # that window sees a real, `is_file()`-true but incomplete
                # file, and Image decoding fails on it as a broken image. The
                # rename is atomic on both POSIX and Windows, so any reader
                # only ever sees the old (missing) path or the fully-written
                # new one, never a partial file.
                final_path = _cache_dir / _key(src)
                tmp_path = _cache_dir / f".{final_path.name}.{uuid.uuid4().hex}.tmp"
                tmp_path.write_bytes(resp.content)
                os.replace(tmp_path, final_path)
        except Exception:
            _log.warning("could not warm image disk cache for %s", src, exc_info=True)
        finally:
            with _inflight_lock:
                _inflight.discard(src)

    _executor.submit(_fetch)
