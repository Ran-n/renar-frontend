#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:53:14.142780
Revised: 2026/12/14 02:53:48.516234

What a folder mark means, and why only marked folders are deleted.

The updater marks each folder it makes: the staged `<name>.new` (marked before anything is extracted into it) and
each folder it moves aside as `<name>.old-<time>`. The mark is a `.renar-update-folder` file inside the folder. A
marked folder is one the updater made, so it may be emptied and deleted. A folder without the mark is someone else's
and is left alone, and so is a link (symlink or junction), since deleting through it would empty its target. The
installed copy is never marked.
"""

import logging
import shutil
from pathlib import Path

from update import LOGGER_NAME

_log = logging.getLogger(LOGGER_NAME)

# A folder the updater made carries this file. Only marked folders are ever deleted: an unmarked `<install>.new` or
# `<install>.old-*` is someone else's, and is left alone.
MARK_NAME = ".renar-update-folder"
MARK_TEXT = "Made by the Renar updater. Only the updater removes this folder.\n"


def mark(folder: Path) -> None:
    (folder / MARK_NAME).write_text(MARK_TEXT, encoding="utf-8")


def mark_quietly(folder: Path) -> None:
    """Marks the old copy moved aside: if that fails it is only never cleaned up, which is logged."""
    try:
        mark(folder)
    except OSError:
        _log.warning("could not mark %s as an update leftover; it is kept", folder, exc_info=True)


def unmark(folder: Path) -> None:
    """Unmarks the folder now installed, so it is never taken for a leftover."""
    try:
        (folder / MARK_NAME).unlink(missing_ok=True)
    except OSError:
        _log.warning("could not clear the update mark in %s", folder, exc_info=True)


def is_marked(folder: Path) -> bool:
    """A link (symlink or junction) is never one the updater made, whatever it points at: deleting through it would
    empty its target."""
    if folder.is_symlink() or folder.is_junction():
        return False
    return (folder / MARK_NAME).is_file()


def remove_marked(folder: Path) -> None:
    """Delete a marked folder: every entry but the mark, then the mark, then the folder. A partial delete (a file still
    held open) raises OSError with the mark still in place, so the folder stays one the 40-minute sweep may remove."""
    failures: list[OSError] = []
    for child in folder.iterdir():
        if child.name == MARK_NAME:
            continue
        try:
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        except OSError as exc:
            failures.append(exc)
    if failures:
        raise OSError(f"{len(failures)} entries of {folder} could not be deleted; first: {failures[0]}") from failures[
            0
        ]
    (folder / MARK_NAME).unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        _remark_after_failed_removal(folder)
        raise


def _remark_after_failed_removal(folder: Path) -> None:
    """The folder is empty but still in place: its mark goes back, so the next unpack or sweep finishes the removal.
    A failure to put the mark back is logged, and the removal error still goes up."""
    try:
        mark(folder)
    except OSError:
        _log.error(
            "could not mark %s again after its removal failed; it is not removed by the updater", folder, exc_info=True
        )


def discard(folder: Path) -> None:
    """`remove_marked` for a cleanup where another error is already being reported: a failure is logged, not raised."""
    try:
        remove_marked(folder)
    except OSError:
        _log.warning("could not delete the update folder %s; the 40-minute sweep retries it", folder, exc_info=True)
