#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:10:00.000000
Revised: 2026/12/14 01:48:24.851802

The older all-users copy's uninstaller as the registry names it (`update/registration.py`): an uninstaller that is
already gone is reported as missing, not as a program "outside its folder" (an unquoted path with spaces used to split
at its first space and name "C:\\Program"), while a present uninstaller inside the folder is still offered.
"""

import logging

from update.registration import other_copy

CURRENT = "0.28.0"


class FakeValues:
    def __init__(self, values: dict[str, str]):
        self.values = dict(values)

    def get(self, name: str):
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        self.values[name] = value


def _record(folder, command: str) -> FakeValues:
    return FakeValues({"InstallLocation": str(folder), "DisplayVersion": "0.27.0", "UninstallString": command})


def test_a_gone_unquoted_uninstaller_with_spaces_in_its_path_is_reported_as_missing(tmp_path, caplog):
    folder = tmp_path / "Old Copy"
    folder.mkdir()
    command = f"{folder / 'unins000.exe'} /SILENT"  # gone: the file was never written, or was deleted
    with caplog.at_level(logging.WARNING):
        assert other_copy(tmp_path / "Renar", CURRENT, _record(folder, command)) is None
    assert "is missing" in caplog.text
    assert "not inside" not in caplog.text


def test_a_gone_quoted_uninstaller_inside_its_folder_is_offered_with_a_warning(tmp_path, caplog):
    folder = tmp_path / "Old Copy"
    folder.mkdir()
    uninstaller = folder / "unins000.exe"  # gone, but the quoted path is exact
    with caplog.at_level(logging.WARNING):
        old = other_copy(tmp_path / "Renar", CURRENT, _record(folder, f'"{uninstaller}" /SILENT'))
    assert old is not None
    assert old.uninstaller == str(uninstaller)
    assert "is missing" in caplog.text


def test_a_present_uninstaller_inside_the_old_folder_is_offered(tmp_path):
    folder = tmp_path / "Old Copy"
    folder.mkdir()
    uninstaller = folder / "unins000.exe"
    uninstaller.write_bytes(b"exe")
    old = other_copy(tmp_path / "Renar", CURRENT, _record(folder, f'"{uninstaller}" /SILENT'))
    assert old is not None
    assert old.folder == folder
    assert old.uninstaller == str(uninstaller)
    assert old.arguments == "/SILENT"


def test_a_present_uninstaller_outside_the_old_folder_is_still_refused(tmp_path, caplog):
    folder = tmp_path / "Old"
    folder.mkdir()
    elsewhere = tmp_path / "elsewhere.exe"
    elsewhere.write_bytes(b"exe")
    with caplog.at_level(logging.WARNING):
        assert other_copy(tmp_path / "Renar", CURRENT, _record(folder, f'"{elsewhere}"')) is None
    assert "not inside" in caplog.text
