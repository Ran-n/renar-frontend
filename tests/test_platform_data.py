#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 23:27:29.221730
Revised: 2026/12/14 01:05:35.181096

The Windows app's one-time move of its data from Flet's placeholder company folder
("Your Company") to Breren's (platform_data.py): an old folder only, a new folder only,
both, a failing move, and the runs that must never move anything.
"""

import logging
import os

import pytest

import platform_data


@pytest.fixture
def roaming(tmp_path):
    """An %APPDATA% with the packaged app's environment pointing at the Breren data folder."""
    appdata = tmp_path / "Roaming"
    env = {"APPDATA": str(appdata), "FLET_APP_STORAGE_DATA": str(appdata / "Breren" / "Renar" / "data")}
    return appdata, env


def _write(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_an_old_folder_alone_moves_whole_and_is_removed(roaming, caplog):
    appdata, env = roaming
    _write(appdata / "Your Company" / "Renar" / "data" / ".splash_colors.json", '{"bg": "#282828"}')
    _write(appdata / "Your Company" / "Renar" / "data" / "sub" / "other.txt")
    with caplog.at_level(logging.INFO, logger=platform_data.__name__):
        assert platform_data.move_old_company_folder(env) == 2
    new = appdata / "Breren" / "Renar" / "data"
    assert (new / ".splash_colors.json").read_text(encoding="utf-8") == '{"bg": "#282828"}'
    assert (new / "sub" / "other.txt").is_file()
    assert not (appdata / "Your Company").exists()
    assert "moved 2 file(s)" in caplog.text


def test_files_arrive_even_when_flutter_already_made_the_new_folder(roaming):
    appdata, env = roaming
    (appdata / "Breren" / "Renar" / "data").mkdir(parents=True)  # made by the app before Python starts
    _write(appdata / "Your Company" / "Renar" / "data" / ".splash_colors.json")
    assert platform_data.move_old_company_folder(env) == 1
    assert (appdata / "Breren" / "Renar" / "data" / ".splash_colors.json").is_file()


def test_a_new_folder_alone_moves_nothing(roaming):
    appdata, env = roaming
    _write(appdata / "Breren" / "Renar" / "data" / ".splash_colors.json", "new")
    assert platform_data.move_old_company_folder(env) == 0
    assert (appdata / "Breren" / "Renar" / "data" / ".splash_colors.json").read_text(encoding="utf-8") == "new"


def test_with_both_the_new_files_win_and_the_old_copies_stay(roaming):
    appdata, env = roaming
    _write(appdata / "Breren" / "Renar" / "data" / ".splash_colors.json", "new")
    _write(appdata / "Your Company" / "Renar" / "data" / ".splash_colors.json", "old")
    assert platform_data.move_old_company_folder(env) == 0
    assert (appdata / "Breren" / "Renar" / "data" / ".splash_colors.json").read_text(encoding="utf-8") == "new"
    assert (appdata / "Your Company" / "Renar" / "data" / ".splash_colors.json").read_text(encoding="utf-8") == "old"


def test_another_apps_files_under_your_company_stay(roaming):
    appdata, env = roaming
    _write(appdata / "Your Company" / "Renar" / "data" / "a.json")
    _write(appdata / "Your Company" / "SomeOtherApp" / "keep.txt")
    platform_data.move_old_company_folder(env)
    assert (appdata / "Your Company" / "SomeOtherApp" / "keep.txt").is_file()
    assert not (appdata / "Your Company" / "Renar").exists()


def test_a_failing_move_warns_and_the_app_starts_with_the_new_folder(roaming, monkeypatch, caplog):
    appdata, env = roaming
    _write(appdata / "Your Company" / "Renar" / "data" / ".splash_colors.json")

    def refuse(source, target):
        raise PermissionError("in use")

    monkeypatch.setattr(os, "replace", refuse)
    with caplog.at_level(logging.WARNING, logger=platform_data.__name__):
        assert platform_data.move_old_company_folder(env) == 0
    assert "could not move the app data" in caplog.text
    assert (appdata / "Your Company" / "Renar" / "data" / ".splash_colors.json").is_file()


@pytest.mark.parametrize(
    "env",
    [
        {},  # web server, phone: no APPDATA
        {"APPDATA": "X"},  # no data folder exported
        {"APPDATA": "X", "FLET_APP_STORAGE_DATA": "D:/dev/renar-frontend/storage/data"},  # a dev run
    ],
)
def test_runs_outside_the_packaged_windows_app_move_nothing(tmp_path, env):
    env = {k: v.replace("X", str(tmp_path)) for k, v in env.items()}
    _write(tmp_path / "Your Company" / "Renar" / "data" / "a.json")
    assert platform_data.move_old_company_folder(env) == 0
    assert (tmp_path / "Your Company" / "Renar" / "data" / "a.json").is_file()


@pytest.fixture
def windows_folders(tmp_path):
    """Roaming and local folders, and the packaged app's environment with its data under the Breren folder."""
    roaming, local = tmp_path / "Roaming", tmp_path / "Local"
    env = {
        "APPDATA": str(roaming),
        "LOCALAPPDATA": str(local),
        "FLET_APP_STORAGE_DATA": str(roaming / "Breren" / "Renar" / "data"),
    }
    return roaming, local, env


def test_the_old_local_folder_moves_too(windows_folders):
    _roaming, local, env = windows_folders
    _write(local / "Your Company" / "Renar" / "posters" / "a.jpg", "img")
    _write(local / "Your Company" / "Renar" / "console.log", "log")
    assert platform_data.move_old_company_folder(env) == 2
    assert (local / "Breren" / "Renar" / "posters" / "a.jpg").read_text(encoding="utf-8") == "img"
    assert (local / "Breren" / "Renar" / "console.log").is_file()
    assert not (local / "Your Company").exists()


def test_roaming_and_local_files_move_in_one_start(windows_folders):
    roaming, local, env = windows_folders
    _write(roaming / "Your Company" / "Renar" / "data" / "a.json")
    _write(local / "Your Company" / "Renar" / "share" / "b.png")
    assert platform_data.move_old_company_folder(env) == 2
    assert (roaming / "Breren" / "Renar" / "data" / "a.json").is_file()
    assert (local / "Breren" / "Renar" / "share" / "b.png").is_file()


def test_a_local_file_the_new_folder_has_stays_and_the_old_copy_is_kept(windows_folders):
    _roaming, local, env = windows_folders
    _write(local / "Your Company" / "Renar" / "console.log", "old")
    _write(local / "Breren" / "Renar" / "console.log", "new")
    platform_data.move_old_company_folder(env)
    assert (local / "Breren" / "Renar" / "console.log").read_text(encoding="utf-8") == "new"
    assert (local / "Your Company" / "Renar" / "console.log").read_text(encoding="utf-8") == "old"


def test_the_local_move_is_gated_by_the_packaged_app_like_the_roaming_one(windows_folders):
    roaming, local, env = windows_folders
    dev_env = {**env, "FLET_APP_STORAGE_DATA": str(roaming.parent / "dev" / "data")}
    _write(local / "Your Company" / "Renar" / "console.log")
    assert platform_data.move_old_company_folder(dev_env) == 0
    assert (local / "Your Company" / "Renar" / "console.log").is_file()
