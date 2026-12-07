#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:47:20.742942
Revised: 2026/12/07 17:22:54.994182

Keeps the build machine's user name out of what `uv run build` produces.

Python keeps each module's source path in its compiled code, and Flutter keeps
the project's path, so a build run inside the user's home folder (or with the
temp folder there) ships that folder name in every APK. ``neutral_temp``
gives the build a temp folder outside the user's own; ``files_with_name``
searches the output, zips inside zips included, for the name.
"""

import io
import logging
import os
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path

_log = logging.getLogger(__name__)

TEMP_ENV = "RENAR_BUILD_TMP"
# Shorter names are only matched between path separators, so they don't hit
# ordinary words in the code.
_SHORT_NAME = 4
_MEMBER_SEPARATOR = "!"


def name_pattern(name: str) -> re.Pattern[bytes]:
    """The bytes to look for: ``name`` in any case, and for a short name only
    as a whole path component."""
    escaped = re.escape(name.encode("utf-8"))
    if len(name) < _SHORT_NAME:
        separator = re.escape(b"\\") + b"|/"
        escaped = b"(?:" + separator + b")" + escaped + b"(?:" + separator + b")"
    return re.compile(escaped, re.IGNORECASE)


def _hits_in_bytes(label: str, data: bytes, pattern: re.Pattern[bytes]) -> Iterator[str]:
    """``label`` when ``data`` holds the name; each hit inside it when it is a zip."""
    if data[:2] == b"PK":  # noqa: PLR1702 until BACKLOG B67 splits it
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for member in archive.infolist():
                    if not member.is_dir():
                        yield from _hits_in_bytes(
                            label + _MEMBER_SEPARATOR + member.filename, archive.read(member), pattern
                        )
                    elif pattern.search(member.filename.encode("utf-8")):
                        yield label + _MEMBER_SEPARATOR + member.filename
            return
        except zipfile.BadZipFile, EOFError:
            _log.info("%s starts like a zip but isn't one; searching it as a plain file", label)
    if pattern.search(data) or pattern.search(label.encode("utf-8")):
        yield label


def files_with_name(root: Path, name: str) -> list[str]:
    """Every file under ``root`` (members of zips as ``archive!member``) whose
    path or content holds ``name``, in any case."""
    pattern = name_pattern(name)
    hits: list[str] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        hits += _hits_in_bytes(path.relative_to(root).as_posix(), path.read_bytes(), pattern)
    return hits


def neutral_temp() -> Path | None:
    """The folder named by ``RENAR_BUILD_TMP``, created if missing; None when unset."""
    configured = os.environ.get(TEMP_ENV, "").strip()
    if not configured:
        return None
    folder = Path(configured)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def leak_message(hits: list[str], shown: int = 5) -> str:
    """Why the build stopped, naming up to ``shown`` files and never the name."""
    listed = "\n  ".join(hits[:shown])
    more = f"\n  ... and {len(hits) - shown} more" if len(hits) > shown else ""  # ASCII: Windows consoles
    return (
        f"The build output carries this machine's user folder name in {len(hits)} file(s):\n  {listed}{more}\n"
        f"Build from a folder outside your user folder, with {TEMP_ENV} in .env set to a folder outside it too."
    )
