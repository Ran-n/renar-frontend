#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 13:20:00.000000
Revised: 2026/12/10 13:11:16.411623

Every APK a build writes carries the app version in its name (`renar-<version>-<abi>.apk`, the name the in-app updater
checks and the release statement names), with its .sha1. The rename runs once per build and changes nothing on a
second run; a file for an ABI the app doesn't ship is left alone; the Windows build ships its helper interpreter.
"""

import pytest

from renar_frontend import launcher


def _apk(folder, abi, *, checksum=True):
    apk = folder / f"renar-frontend-{abi}.apk"
    apk.write_bytes(abi.encode())
    if checksum:
        (folder / f"{apk.name}.sha1").write_text("0" * 40, encoding="utf-8")
    return apk


def test_each_abi_apk_and_its_checksum_take_the_app_version(tmp_path):
    _apk(tmp_path, "arm64-v8a")
    _apk(tmp_path, "x86_64")

    launcher._version_apks(tmp_path, "0.27.5")

    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "renar-0.27.5-arm64-v8a.apk",
        "renar-0.27.5-arm64-v8a.apk.sha1",
        "renar-0.27.5-x86_64.apk",
        "renar-0.27.5-x86_64.apk.sha1",
    ]
    assert (tmp_path / "renar-0.27.5-x86_64.apk").read_bytes() == b"x86_64"


def test_renaming_twice_changes_nothing(tmp_path):
    _apk(tmp_path, "arm64-v8a")
    launcher._version_apks(tmp_path, "0.27.5")
    before = sorted(p.name for p in tmp_path.iterdir())

    launcher._version_apks(tmp_path, "0.27.5")

    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_an_apk_without_a_checksum_is_still_renamed(tmp_path):
    _apk(tmp_path, "arm64-v8a", checksum=False)
    launcher._version_apks(tmp_path, "0.27.5")
    assert [p.name for p in tmp_path.iterdir()] == ["renar-0.27.5-arm64-v8a.apk"]


def test_a_file_for_an_unknown_abi_is_left_alone(tmp_path):
    odd = tmp_path / "renar-frontend-mips.apk"
    odd.write_bytes(b"x")
    launcher._version_apks(tmp_path, "0.27.5")
    assert odd.exists()


@pytest.mark.parametrize(("target", "shipped"), [("windows", True), ("apk", False), (None, False)])
def test_only_a_windows_build_ships_the_helper_interpreter(monkeypatch, target, shipped):
    calls: list = []
    monkeypatch.setattr(launcher, "ship_helper_interpreter", lambda output: calls.append(output))
    monkeypatch.setattr(launcher, "_version_apks", lambda folder, version: None)
    monkeypatch.setattr(launcher, "_project_version", lambda path: "0.27.5")
    launcher._name_outputs(target)
    assert bool(calls) is shipped
