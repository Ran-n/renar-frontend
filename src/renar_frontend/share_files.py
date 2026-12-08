#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.333460
Revised: 2026/12/08 18:44:05.302280

Where share cards are written: the cache folder set at startup, else one of the folders Flet
gives the running app (web has no StoragePaths, but Flet exports them), else a private folder of
this process that is deleted when it quits; never a shared system temp folder. A fresh PNG per
card, and the sweep of cards past their maximum age.
"""

import atexit
import logging
import os
import shutil
import tempfile
import time
import uuid
from pathlib import Path

_log = logging.getLogger(__name__)

# Long enough for whatever app a card was shared to to have read it.
_CARD_MAX_AGE_S = 3600.0
# The folders a running Flet app is given, most fitting first.
_FLET_STORAGE = ("FLET_APP_STORAGE_CACHE", "FLET_APP_STORAGE_TEMP", "FLET_APP_STORAGE_DATA")


_cache_dir: Path | None = None


def init(path: str | None) -> None:
    """Call once at startup with the same application-cache directory
    `image_disk_cache.init()` gets — share cards render into their own
    subfolder there. Left unset (web, or when the platform call fails) means
    `_output_dir()` picks a fallback (`_fallback_dir`). Cheap: does not touch
    Pillow."""
    global _cache_dir
    if not path:
        return
    directory = Path(path) / "share"
    directory.mkdir(parents=True, exist_ok=True)
    _cache_dir = directory


def _output_dir() -> Path:
    global _cache_dir
    if _cache_dir is None:
        _cache_dir = _fallback_dir()
    return _cache_dir


def _fallback_dir() -> Path:
    """A `share` folder in the first storage folder Flet gave the app; with none
    (a bare `python` run), a folder only this user can open (mkdtemp makes it
    0700), removed at exit."""
    for name in _FLET_STORAGE:
        base = os.environ.get(name)
        if base:
            directory = Path(base) / "share"
            directory.mkdir(parents=True, exist_ok=True)
            return directory
    directory = Path(tempfile.mkdtemp(prefix="renar-share-"))
    atexit.register(_remove_folder, directory)
    _log.info("no app storage folder: share cards go to %s until the app quits", directory)
    return directory


def _remove_folder(directory: Path) -> None:
    def _report(_function, path, error) -> None:
        _log.warning("could not delete %s: %s", path, error)

    shutil.rmtree(directory, onexc=_report)


def _new_card_path(prefix: str) -> Path:
    """A file of its own for a new card: two made in the same millisecond must
    not overwrite each other. Cards left behind by earlier shares go."""
    directory = _output_dir()
    _delete_old_cards(directory)
    return directory / f"{prefix}-{uuid.uuid4().hex}.png"


def _delete_old_cards(directory: Path) -> None:
    for card in directory.glob("*.png"):
        try:
            if time.time() - card.stat().st_mtime > _CARD_MAX_AGE_S:
                card.unlink(missing_ok=True)
        except OSError:
            _log.warning("could not delete the old share card %s", card, exc_info=True)
