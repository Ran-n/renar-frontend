#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:36.174444
Revised: 2026/12/14 18:05:03.697631

Replacing the installed folder with a downloaded release: unpack beside it, move the old folder aside, move the new one
into place, restore the old one if that fails, and remove leftovers older than 40 minutes (after each replacement, and
at each start of the app, `runtime.py`).

The desktop build is a folder (the runner exe and its data), so the whole folder is swapped, not one file. The helper
that does this (`helper.py`) runs from a copy of the folder, outside the one it replaces, so the folder is free to move.

Exit codes of a replacement (`EXIT_*`): 0 installed, 1 failed (the old folder is back in place; if it could not be
moved back either, it stays unmarked at `<name>.old-<time>`, the install folder is then absent, and the ERROR log names
both paths; the helper then starts the exe in that aside copy), 2 refused (the download is not the one that was asked
for; nothing was changed).

The download is read once into memory (at most MAX_RELEASE_BYTES, else refused) and both its BLAKE3 check and its
extraction use those same bytes. The zip sits in the user-writable cache, and the helper can run elevated, so reading
the file again after the hash would let the same user swap in unverified bytes between the two.
"""

import io
import logging
import os
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, NoReturn

from app_update_release import MAX_RELEASE_BYTES
from update import LOGGER_NAME, registration
from update.marked_folders import MARK_NAME, discard, is_marked, mark, mark_quietly, remove_marked, unmark
from update.signature import blake3_of_bytes
from update.target import RELEASE_TARGETS

_log = logging.getLogger(LOGGER_NAME)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_REFUSED = 2
STAGE_SUFFIX = ".new"
ASIDE_MARK = ".old-"
LEFTOVER_AGE_S = 40 * 60.0
WAIT_FOR_APP_S = 60.0  # the app may still be closing: the folder is retried this long before giving up
RETRY_STEP_S = 0.5
MAX_UNPACKED_BYTES = 2 * 1024**3  # a portable build is a few hundred MB; more than this is refused, not written
COPY_CHUNK_BYTES = 1024 * 1024


class SwapFailed(Exception):
    """The new folder could not be put in place; the old one is back where it was (or is named in the message)."""


# What a downloaded update's file name starts with, before the release zip's own name (controller.py).
DOWNLOAD_PREFIX = "renar-update-"
PORTABLE_SUFFIX = "-portable.zip"  # the end of a release's portable zip name: renar-<version>-<target>-portable.zip


@dataclass(frozen=True)
class Replacement:
    """One replacement: the installed folder, the zip, its BLAKE3, the exe's name, and a `label` for the log."""

    install_dir: Path
    download: Path
    blake3_hex: str
    exe_name: str
    label: str


def stage_dir(install_dir: Path) -> Path:
    return install_dir.with_name(install_dir.name + STAGE_SUFFIX)


def read_download(path: Path) -> bytes:
    """The download's bytes, read once. The caller hashes and extracts these same bytes, never the file again.

    OSError when it cannot be read; ValueError past MAX_RELEASE_BYTES. The size is checked on the open file and again on
    what was read, since the file can grow after the first check."""
    with path.open("rb") as source:
        data = source.read(MAX_RELEASE_BYTES + 1)  # bounded even if the file grows after it was opened
    if len(data) > MAX_RELEASE_BYTES:
        raise ValueError(f"the download is over the {MAX_RELEASE_BYTES} byte limit")
    return data


def unpack(zip_source: Path | BinaryIO, install_dir: Path, exe_name: str) -> Path:
    """Extract the zip beside `install_dir` as `<name>.new`; the zip holds the folder's files at its root.

    `zip_source` is a path or an open file; the helper passes the verified bytes in memory (`replace_installed`), so
    nothing is read from disk after the hash. ValueError when the zip has no `exe_name`, tries to write outside its
    folder, or unpacks past MAX_UNPACKED_BYTES; the staged folder is removed then. FileExistsError when an unmarked
    `<name>.new` with something in it is in the way: it is not deleted. An empty one (a stop between removing the mark
    and the folder) is removed.
    """
    dest = stage_dir(install_dir)
    if dest.exists():
        if dest.is_dir() and not dest.is_symlink() and not any(dest.iterdir()):
            # empty: what a stop between removing the mark and the folder leaves; nothing in it can be lost
            dest.rmdir()
        elif is_marked(dest):
            remove_marked(dest)  # an OSError here stays in place: the unpack fails, and the folder stays marked
        else:
            raise FileExistsError(f"{dest} is in the way and was not made by the updater; it is not deleted")
    dest.mkdir()
    try:
        mark(dest)
        _extract(zip_source, dest)
        if not (dest / exe_name).is_file():
            raise ValueError(f"the download has no {exe_name}")
    except Exception:
        discard(dest)
        raise
    return dest


def _extract(zip_source: Path | BinaryIO, dest: Path) -> None:
    """Write the zip's files under `dest`, refusing a path outside it, the mark's own name, or more bytes than the cap.

    The cap is checked on the declared sizes first, then on the bytes actually written (a size can be understated)."""
    root = dest.resolve()
    with zipfile.ZipFile(zip_source) as archive:
        members = archive.infolist()
        declared = sum(member.file_size for member in members)
        if declared > MAX_UNPACKED_BYTES:
            raise ValueError(f"the download unpacks to {declared} bytes, over the {MAX_UNPACKED_BYTES} byte limit")
        written = 0
        for member in members:
            target = root / member.filename
            if not target.resolve().is_relative_to(root) or member.filename == MARK_NAME:
                raise ValueError(f"the download writes outside its folder: {member.filename}")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as sink:
                written += _copy_capped(source, sink, MAX_UNPACKED_BYTES - written)


def _copy_capped(source, sink, budget: int) -> int:
    """Copy `source` to `sink` in chunks; ValueError once more than `budget` bytes would come. Returns the size."""
    copied = 0
    while chunk := source.read(COPY_CHUNK_BYTES):
        copied += len(chunk)
        if copied > budget:
            raise ValueError(f"the download unpacks past the {MAX_UNPACKED_BYTES} byte limit")
        sink.write(chunk)
    return copied


@dataclass(frozen=True)
class Timing:
    """How the helper waits: the clock it reads, the sleep it takes between tries (fakes in tests), and how long a
    folder that is in use is retried (`wait_s`; 0 means one try)."""

    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    wait_s: float = WAIT_FOR_APP_S


def swap(install_dir: Path, staged: Path, now: float, *, timing: Timing | None = None) -> Path:
    """Move `install_dir` aside as `<name>.old-<now>`, then `staged` into its place. An OSError moving the folder aside
    is raised for `swap_when_free` to retry. A failure to place the new folder moves the old one back, retried for
    `timing.wait_s` (see `_move_back`). Returns the folder moved aside."""
    aside = install_dir.with_name(f"{install_dir.name}{ASIDE_MARK}{int(now)}")
    os.replace(install_dir, aside)
    try:
        os.replace(staged, install_dir)
    except OSError as placing:
        _move_back(aside, install_dir, placing=placing, timing=timing or Timing(wait_s=0.0))
    unmark(install_dir)  # the new copy is the installed one: it must never be taken for a leftover
    mark_quietly(aside)  # the old copy is now a leftover the updater may delete
    _stamp_swap_time(aside, now)
    return aside


def _move_back(aside: Path, install_dir: Path, *, placing: OSError, timing: Timing) -> NoReturn:
    """Move the old folder back into `install_dir` after the new one could not be placed, retried for `timing.wait_s`.
    Raises SwapFailed either way. If that also fails, the old folder stays unmarked at `aside` and `install_dir` is
    absent: SwapFailed names both paths, and the caller (`replace_installed`) logs it at ERROR once."""
    deadline = timing.clock() + timing.wait_s
    while True:
        try:
            os.replace(aside, install_dir)
        except OSError as restore_exc:
            if timing.clock() >= deadline:
                raise SwapFailed(
                    f"the new copy failed and the old one could not be moved back: it stays at {aside}, and "
                    f"{install_dir} is absent: {restore_exc}"
                ) from restore_exc
            timing.sleep(RETRY_STEP_S)
            continue
        raise SwapFailed(f"the new copy could not be put in place: {placing}") from placing


def _stamp_swap_time(aside: Path, now: float) -> None:
    """Give the folder moved aside the swap's time as its mtime. A rename keeps the old folder's mtime, and
    remove_leftovers ages by mtime: unstamped, the copy just replaced would look old and be deleted at once.
    The swap is complete by now, so a failure here is logged and the swap stands."""
    try:
        os.utime(aside, (now, now))
    except OSError:
        _log.warning("could not stamp the old copy %s with the swap time", aside, exc_info=True)


def swap_when_free(install_dir: Path, staged: Path, timing: Timing) -> Path:
    """`swap`, retried while the folder is in use (the app is still closing), for `timing.wait_s`."""
    deadline = timing.clock() + timing.wait_s
    while True:
        try:
            return swap(install_dir, staged, time.time(), timing=timing)
        except SwapFailed:
            raise
        except OSError as exc:
            if timing.clock() >= deadline:
                raise SwapFailed(f"the folder stayed in use: {exc}") from exc
            timing.sleep(RETRY_STEP_S)


def remove_leftovers(install_dir: Path, now: float) -> list[Path]:
    """Delete the swap leftovers beside `install_dir` (`<name>.old-*`, `<name>.new`) older than 40 minutes.

    Only folders the updater marked are deleted; a matching folder without the mark is logged and left alone. A folder
    that cannot be read or deleted is logged and skipped, so the others are still swept."""
    removed = []
    prefix, staged = f"{install_dir.name}{ASIDE_MARK}", stage_dir(install_dir).name
    for path in install_dir.parent.iterdir():
        if not path.is_dir() or not (path.name.startswith(prefix) or path.name == staged):
            continue
        if not is_marked(path):
            _log.warning("%s is not an update leftover of the updater; it is left in place", path)
            continue
        try:
            if now - path.stat().st_mtime <= LEFTOVER_AGE_S:
                continue
            remove_marked(path)
        except OSError:
            _log.warning("could not remove the old update leftover %s", path, exc_info=True)
            continue
        removed.append(path)
    return removed


def replace_installed(job: Replacement, timing: Timing | None = None) -> int:
    """Run one replacement and return its exit code (`EXIT_*`). Nothing is deleted before the new copy is in place."""
    timing = timing or Timing()
    try:
        data = read_download(job.download)
        actual = blake3_of_bytes(data)
    except (OSError, ValueError, ImportError) as exc:
        _log.error("cannot check the update download %s: %s", job.download, exc)
        return EXIT_REFUSED
    if actual != job.blake3_hex.lower():
        _log.error("update %s refused: its BLAKE3 is %s, not the one asked for", job.label, actual)
        return EXIT_REFUSED
    try:
        staged = unpack(io.BytesIO(data), job.install_dir, job.exe_name)
    # Any failure: zipfile raises more than OSError and BadZipFile (RuntimeError for an encrypted member,
    # NotImplementedError for an unknown compression, zlib.error and lzma.LZMAError for a bad stream), and the helper
    # must still exit with a code, record the failure and restart the old copy.
    except Exception as exc:
        _log.error("update %s could not be unpacked: %s", job.label, exc, exc_info=True)
        return EXIT_FAILED
    try:
        swap_when_free(job.install_dir, staged, timing)
    except SwapFailed as exc:
        _log.error("update %s not installed: %s", job.label, exc)
        discard(staged)
        return EXIT_FAILED
    registration.record_installed(job.install_dir, version_of_label(job.label))
    sweep_leftovers_quietly(job.install_dir)
    _log.info("update %s installed in %s", job.label, job.install_dir)
    return EXIT_OK


def sweep_leftovers_quietly(install_dir: Path) -> None:
    """The 40-minute sweep of the swap leftovers beside `install_dir`: after a replacement, and at each start of the app
    (`runtime.py`). An error is logged, never raised, since the update is already in place or the app is starting."""
    try:
        remove_leftovers(install_dir, time.time())
    except OSError:
        _log.warning("could not clean up the old update leftovers beside %s", install_dir, exc_info=True)


def version_of_label(label: str) -> str:
    """The version in a portable zip's name (`renar-<version>-<target>-portable.zip`), pre-release suffix included
    (`0.29.0-rc1`). A downloaded zip keeps the release's name behind `DOWNLOAD_PREFIX`, which is dropped first. The
    label itself is returned when the name has no release target in it."""
    name = label.removeprefix(DOWNLOAD_PREFIX)
    if not (name.startswith("renar-") and name.endswith(PORTABLE_SUFFIX)):
        return label
    stem = name[len("renar-") : -len(PORTABLE_SUFFIX)]
    for target in RELEASE_TARGETS:
        if stem.endswith(f"-{target}") and len(stem) > len(target) + 1:
            return stem[: -len(target) - 1]
    return label
