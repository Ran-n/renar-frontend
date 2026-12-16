#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:23:52.289566
Revised: 2026/12/14 01:05:34.872038

The older all-users copy: found through the all-users record only when it is an older copy in another folder,
and removed by running its own uninstaller elevated, with the exit code reported (`registration.py`, `removal.py`).
"""

import logging
from pathlib import Path

import pytest

from update import LOGGER_NAME
from update.registration import OldCopy, other_copy, split_command
from update.removal import RemovalProblem, remove


class FakeRecord:
    """An uninstall record as a dict: `get` returns None for a missing value, as the registry wrapper does."""

    def __init__(self, values: dict[str, str]):
        self.values = values

    def get(self, name: str) -> str | None:
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        self.values[name] = value


def _record(folder: Path, *, shown: str | None = "0.27.0", command: str | None = None, location: str | None = None):
    values = {
        "InstallLocation": location if location is not None else str(folder),
        "UninstallString": command if command is not None else f'"{folder / "unins000.exe"}" /SILENT',
    }
    if shown is not None:
        values["DisplayVersion"] = shown
    return FakeRecord(values)


def test_an_older_copy_in_another_folder_is_offered_with_its_uninstaller(tmp_path):
    old = tmp_path / "Old Renar"
    old.mkdir()
    found = other_copy(tmp_path / "Renar", "0.27.5", _record(old))
    assert found is not None
    assert found.folder == old
    assert Path(found.uninstaller) == old / "unins000.exe"
    assert found.arguments == "/SILENT"


def test_the_running_copy_is_never_offered(tmp_path):
    install = tmp_path / "Renar"
    install.mkdir()
    assert other_copy(install, "0.27.0", _record(install)) is None


@pytest.mark.parametrize("shown", ["0.27.5", "0.28.0"])
def test_a_copy_that_is_not_older_than_this_one_is_not_offered(tmp_path, shown):
    old = tmp_path / "Other"
    old.mkdir()
    assert other_copy(tmp_path / "Renar", "0.27.5", _record(old, shown=shown)) is None


def test_a_copy_whose_folder_is_gone_is_not_offered(tmp_path):
    assert other_copy(tmp_path / "Renar", "0.27.5", _record(tmp_path / "Gone")) is None


def test_an_uninstaller_outside_its_folder_is_refused(tmp_path):
    old = tmp_path / "Old Renar"
    old.mkdir()
    elsewhere = tmp_path / "elsewhere" / "unins000.exe"
    record = _record(old, command=f'"{elsewhere}" /SILENT')
    assert other_copy(tmp_path / "Renar", "0.27.5", record) is None


def test_a_record_without_an_uninstaller_offers_nothing(tmp_path):
    old = tmp_path / "Old Renar"
    old.mkdir()
    record = FakeRecord({"InstallLocation": str(old), "DisplayVersion": "0.27.0"})
    assert other_copy(tmp_path / "Renar", "0.27.5", record) is None


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ('"C:/Old/unins000.exe" /SILENT', ("C:/Old/unins000.exe", "/SILENT")),
        ("C:/Old/unins000.exe /S /D=x", ("C:/Old/unins000.exe", "/S /D=x")),
        ("C:/Old/unins000.exe", ("C:/Old/unins000.exe", "")),
        ('"C:/Old/unins000.exe', ("C:/Old/unins000.exe", "")),
    ],
)
def test_an_uninstall_string_splits_into_program_and_arguments(command, expected):
    assert split_command(command) == expected


def test_a_successful_uninstaller_removes_the_copy(tmp_path):
    calls = []

    def run(program, arguments, folder):
        calls.append((program, arguments, folder))
        return 0

    old = OldFolder(tmp_path)
    result = remove(old.copy, run)
    assert result.problem is None
    assert calls == [(str(old.exe), "/SILENT", old.folder)]


def test_an_uninstaller_that_gives_up_reports_its_exit_code(tmp_path):
    result = remove(OldFolder(tmp_path).copy, lambda *a: 1605)
    assert result.problem is RemovalProblem.FAILED
    assert result.code == 1605


def test_a_refused_prompt_is_no_permission(tmp_path):
    def refuse(*_a):
        raise PermissionError("refused")

    assert remove(OldFolder(tmp_path).copy, refuse).problem is RemovalProblem.NO_PERMISSION


def test_an_uninstaller_that_cannot_start_is_start_failed(tmp_path):
    def broken(*_a):
        raise OSError("no such program")

    assert remove(OldFolder(tmp_path).copy, broken).problem is RemovalProblem.START_FAILED


def test_the_removal_logs_its_outcome_to_the_updater_logger(tmp_path, caplog):
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME):
        remove(OldFolder(tmp_path).copy, lambda *a: 3)
    assert any("stopped with code 3" in record.getMessage() for record in caplog.records)


class OldFolder:
    """An older copy on disk: its folder, the uninstaller inside it, and the `OldCopy` that describes both."""

    def __init__(self, root: Path):
        self.folder = root / "Old Renar"
        self.folder.mkdir()
        self.exe = self.folder / "unins000.exe"
        self.copy = OldCopy(self.folder, str(self.exe), "/SILENT")


def test_an_unquoted_uninstaller_path_with_spaces_splits_at_its_exe(tmp_path):
    program = tmp_path / "Old Renar Copy" / "unins000.exe"
    program.parent.mkdir()
    program.write_bytes(b"x")
    assert split_command(f"{program} /SILENT /NORESTART") == (str(program), "/SILENT /NORESTART")
    assert split_command(str(program)) == (str(program), "")


def test_an_unquoted_program_that_is_no_file_splits_at_the_first_space():
    assert split_command("C:/Nope Here/unins000.exe /S") == ("C:/Nope", "Here/unins000.exe /S")


def test_an_older_copy_with_spaces_in_its_uninstaller_path_is_offered(tmp_path):
    old = tmp_path / "Old Renar"
    old.mkdir()
    uninstaller = old / "unins 000.exe"
    uninstaller.write_bytes(b"x")
    found = other_copy(tmp_path / "Renar", "0.27.5", _record(old, command=f"{uninstaller} /SILENT"))
    assert found is not None
    assert Path(found.uninstaller) == uninstaller
    assert found.arguments == "/SILENT"


class _UnreadableRecord(FakeRecord):
    def get(self, name: str) -> str | None:
        raise OSError("the registry is busy")


def test_an_unreadable_record_offers_nothing_and_is_logged_once(tmp_path, caplog):
    with caplog.at_level(logging.ERROR, logger=LOGGER_NAME):
        assert other_copy(tmp_path, "0.27.5", _UnreadableRecord({})) is None
    errors = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert len(errors) == 1
    assert "could not read the all-users registry record" in errors[0].getMessage()
