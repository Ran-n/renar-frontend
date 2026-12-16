#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 23:27:29.188643
Revised: 2026/12/14 01:03:38.262935

Where the Windows app keeps its data, and the one-time move from the folder older
versions used. Flutter names the app's data folder after the company in the exe's
version resource: up to 0.27.x pyproject.toml had no `[tool.flet] company`, so Flet's
placeholder made it `%APPDATA%\\Your Company\\Renar`; from then on it is
`%APPDATA%\\Breren\\Renar`. On the first start of a Breren build, every file still in the
old folder moves to the same place in the new one (a move, not a copy, so no stale
twin is left), and the emptied old folders are removed. The same is done under %LOCALAPPDATA%, where 0.27.x
also kept the poster and share caches and console.log. A file the new folder already has is kept and the old
one left where it is. Only the packaged Windows app moves
anything: the move runs when its data folder (FLET_APP_STORAGE_DATA) lies under the
Breren folder, which no dev run, web server or phone has. It runs when main.py is
imported, before the first paint reads the splash cache from that folder and before
the page connects, so it never holds the UI loop.
"""

import logging
import os
from collections.abc import Mapping
from pathlib import Path

_log = logging.getLogger(__name__)

PRODUCT = "Renar"
COMPANY = "Breren"
OLD_COMPANY = "Your Company"  # Flet's placeholder, used up to 0.27.x


def move_old_company_folder(environ: Mapping[str, str] = os.environ) -> int:
    """Move the old folders' files into the Breren ones (APPDATA and LOCALAPPDATA); returns how many moved."""
    appdata, data = environ.get("APPDATA"), environ.get("FLET_APP_STORAGE_DATA")
    if not appdata or not data:
        return 0
    if not Path(data).is_relative_to(Path(appdata) / COMPANY / PRODUCT):
        return 0
    return sum(_move_root(old_root, new_root) for old_root, new_root in _roots(environ))


def _roots(environ: Mapping[str, str]) -> list[tuple[Path, Path]]:
    """(old, new) folder pairs for each Windows base folder the environment names: APPDATA and LOCALAPPDATA."""
    roots = []
    for name in ("APPDATA", "LOCALAPPDATA"):
        base = environ.get(name)
        if base:
            roots.append((Path(base) / OLD_COMPANY / PRODUCT, Path(base) / COMPANY / PRODUCT))
    return roots


def _move_root(old_root: Path, new_root: Path) -> int:
    """Move one old folder into its Breren folder; returns how many files moved (0 when there is no old folder)."""
    if not old_root.is_dir():
        return 0
    try:
        moved = _move_files(old_root, new_root)
        _remove_empty_folders(old_root)
    except OSError:
        _log.warning(
            "could not move the app data from %s to %s; starting with the new folder", old_root, new_root, exc_info=True
        )
        return 0
    _log.info("moved %d file(s) of app data from %s to %s", moved, old_root, new_root)
    return moved


def _move_files(old_root: Path, new_root: Path) -> int:
    moved = 0
    for source in sorted(p for p in old_root.rglob("*") if p.is_file()):
        target = new_root / source.relative_to(old_root)
        if target.exists():
            _log.info("%s is already in the new folder: the old copy stays", target.name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(source, target)
        moved += 1
    return moved


def _remove_empty_folders(old_root: Path) -> None:
    """Remove the emptied folders, deepest first, then the old company folder if nothing else is in it."""
    for folder in sorted((p for p in old_root.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if not any(folder.iterdir()):
            folder.rmdir()
    for folder in (old_root, old_root.parent):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
