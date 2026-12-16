#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:45:12.956942
Revised: 2026/12/10 09:45:34.574583

The all-users registry record (`update/registration.py`) through a fake: it is written only when its InstallLocation
is the replaced folder, DisplayVersion is written last, and a missing record changes nothing.
"""

from pathlib import Path

from update.registration import UNINSTALL_KEY, record_version, same_folder


class FakeValues:
    def __init__(self, values: dict[str, str]):
        self.values = dict(values)
        self.writes: list[str] = []

    def get(self, name: str):
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        self.writes.append(name)
        self.values[name] = value


def test_the_record_of_the_replaced_folder_gets_the_new_version_last(tmp_path):
    folder = tmp_path / "Renar"
    values = FakeValues({"InstallLocation": str(folder), "DisplayVersion": "0.27.5"})
    assert record_version(values, folder, "0.28.0") is True
    assert values.values["DisplayVersion"] == "0.28.0"
    assert values.writes == ["DisplayVersion"]


def test_another_copys_record_is_left_alone(tmp_path):
    values = FakeValues({"InstallLocation": str(tmp_path / "Other"), "DisplayVersion": "0.27.5"})
    assert record_version(values, tmp_path / "Renar", "0.28.0") is False
    assert values.writes == []


def test_a_missing_record_changes_nothing(tmp_path):
    values = FakeValues({})
    assert record_version(values, tmp_path / "Renar", "0.28.0") is False
    assert values.writes == []


def test_windows_folder_names_compare_without_case_or_trailing_slash(monkeypatch):
    import update.registration as registration

    monkeypatch.setattr(registration.sys, "platform", "win32")
    assert same_folder("C:\\Program Files\\Renar\\", Path("c:/program files/renar"))


def test_the_record_key_is_the_renar_uninstall_key():
    assert UNINSTALL_KEY.endswith(r"Uninstall\Renar")
