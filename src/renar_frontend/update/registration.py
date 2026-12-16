#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:08:38.125052
Revised: 2026/12/14 01:48:24.661731

The all-users install's registry record: after a replacement, its `DisplayVersion` names the new version.

Only a record whose `InstallLocation` is the folder that was replaced is touched, so a copy that is not the registered
one never changes it. `DisplayVersion` is written last, so a failure part-way leaves the old version named.
Windows only; on other systems there is no record and nothing is written.
"""

import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app_update_release import is_newer
from update import LOGGER_NAME

_log = logging.getLogger(LOGGER_NAME)

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Renar"


class RegistryValues(Protocol):
    """The values of one uninstall record: `get` returns None for a missing value."""

    def get(self, name: str) -> str | None: ...

    def set(self, name: str, value: str) -> None: ...


class AllUsersRecord:
    """The all-users (HKLM) uninstall record, through winreg; the import is local so other systems never need it."""

    def get(self, name: str) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY, 0, winreg.KEY_READ) as key:
                value, _kind = winreg.QueryValueEx(key, name)
        except FileNotFoundError:
            return None
        return str(value)

    def set(self, name: str, value: str) -> None:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def same_folder(recorded: str, folder: Path) -> bool:
    """Whether the registry's `InstallLocation` names `folder` (Windows paths ignore case and a trailing slash)."""
    left, right = Path(recorded.strip().rstrip("\\/")), folder
    if sys.platform == "win32":
        return str(left).lower() == str(right).lower()
    return left == right


def record_version(values: RegistryValues, install_dir: Path, version: str) -> bool:
    """Name `version` in `values` when its `InstallLocation` is `install_dir`; False for another copy's record."""
    location = values.get("InstallLocation")
    if not location or not same_folder(location, install_dir):
        return False
    values.set("DisplayVersion", version)
    return True


def record_installed(install_dir: Path, version: str, values: RegistryValues | None = None) -> bool:
    """`record_version` on the all-users record (or `values`); a failure is logged, never raised."""
    if values is None and sys.platform != "win32":
        return False
    try:
        return record_version(values or AllUsersRecord(), install_dir, version)
    except OSError:
        _log.error("could not update the all-users registry record to %s", version, exc_info=True)
        return False


@dataclass(frozen=True)
class OldCopy:
    """An older all-users copy in another folder: the folder, and the uninstaller the record names."""

    folder: Path
    uninstaller: str
    arguments: str


def split_command(command: str) -> tuple[str, str]:
    """Split an `UninstallString` into the program and its arguments, honouring a quoted program path. An unquoted
    path may hold spaces: see `_unquoted_program`."""
    text = command.strip()
    if text.startswith('"'):
        end = text.find('"', 1)
        if end == -1:
            return text.strip('"'), ""
        return text[1:end], text[end + 1 :].strip()
    return _unquoted_program(text)


def _unquoted_program(text: str) -> tuple[str, str]:
    """The longest prefix ending in .exe that is an existing file is the program; else the text before a space."""
    cuts = [len(text), *(i for i, ch in reversed(list(enumerate(text))) if ch == " ")]
    for cut in cuts:
        program = text[:cut]
        if program.lower().endswith(".exe") and Path(program).is_file():
            return program, text[cut:].strip()
    program, _, arguments = text.partition(" ")
    return program, arguments.strip()


def _inside(folder: Path, program: str) -> bool:
    """Whether `program` is a file inside `folder` (the uninstaller of a copy is never run from elsewhere)."""
    try:
        Path(program).resolve().relative_to(folder.resolve())
    except ValueError:
        return False
    return True


def other_copy(install_dir: Path, current: str, values: RegistryValues | None = None) -> OldCopy | None:
    """The registered all-users copy when it is an older version in a folder other than `install_dir`, else None.

    Needs the record's `InstallLocation`, `DisplayVersion` and `UninstallString`; an uninstaller outside its own folder
    is refused (and logged), since it runs with administrator rights.
    """
    if values is None and sys.platform != "win32":
        return None
    record = _read_record(values)
    if record is None:
        return None
    location, shown, command = record
    if not location or not command or same_folder(location, install_dir):
        return None
    if shown and not is_newer(current, shown):
        return None  # a registered copy that is not older than this one is not the old copy
    return _offered(Path(location.strip().rstrip("\\/")), command)


def _read_record(values: RegistryValues | None) -> tuple[str | None, ...] | None:
    """The record's InstallLocation, DisplayVersion and UninstallString; None when the registry cannot be read."""
    try:
        record = values if values is not None else AllUsersRecord()
        return tuple(record.get(name) for name in ("InstallLocation", "DisplayVersion", "UninstallString"))
    except OSError:
        _log.error("could not read the all-users registry record", exc_info=True)
        return None


def _offered(folder: Path, command: str) -> OldCopy | None:
    """The copy when its folder is still there and its uninstaller lies inside that folder."""
    if not folder.is_dir():
        return None  # already removed: nothing to offer
    program, arguments = split_command(command)
    if not _inside(folder, program):
        if not Path(program).is_file():
            # Its own outcome: an unquoted path with spaces that is gone splits at its first space, so the program
            # named here is not the real one and must not be reported as a program outside its folder.
            _log.warning("the all-users uninstaller named in the registry is missing (%r); not offered", command)
        else:
            _log.warning("the all-users uninstaller %s is not inside %s; not offered", program, folder)
        return None
    if not Path(program).is_file():
        _log.warning("the all-users uninstaller %s is missing; the old copy is offered, its removal will fail", program)
    return OldCopy(folder, program, arguments)
