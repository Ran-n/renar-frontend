#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.333460
Revised: 2026/11/29 23:26:20.664038

Where share cards are written: the cache folder set at startup, a fresh PNG per card, and the
sweep of cards past their maximum age.
"""

import logging
import tempfile
import time
import uuid
from pathlib import Path

_log = logging.getLogger(__name__)

# Long enough for whatever app a card was shared to to have read it.
_CARD_MAX_AGE_S = 3600.0


_cache_dir: Path | None = None


def init(path: str | None) -> None:
    """Call once at startup with the same application-cache directory
    `image_disk_cache.init()` gets — share cards render into their own
    subfolder there. Left unset (web, or when the platform call fails) means
    `_output_dir()` falls back to the system temp dir instead. Cheap: does
    not touch Pillow."""
    global _cache_dir
    if not path:
        return
    directory = Path(path) / "share"
    directory.mkdir(parents=True, exist_ok=True)
    _cache_dir = directory


def _output_dir() -> Path:
    if _cache_dir is not None:
        return _cache_dir
    directory = Path(tempfile.gettempdir()) / "renar-share"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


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
