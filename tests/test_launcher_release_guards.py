#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/08 21:44:16.515854

Launcher guards: a store release refuses to build without an https backend
address (it is frozen into the app), a build folder that cannot be removed is
logged rather than ignored, and `web --port` without a number is refused.
"""

import logging
import sys
from unittest.mock import patch

import pytest

import renar_frontend.launcher as launcher_mod


class TestReleaseApiUrl:
    @pytest.mark.parametrize("target", ["apk", "aab", "ipa", "ios-simulator", "web", "windows", "macos", "linux", None])
    def test_every_build_target_with_an_https_address_passes(self, monkeypatch, target):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.renar.app")
        launcher_mod._check_release_api_url(target)

    @pytest.mark.parametrize("target", ["apk", "windows", "linux", "web", None])
    def test_an_unset_address_is_refused(self, monkeypatch, target):
        monkeypatch.delenv("RENAR_BUILD_API_URL", raising=False)
        with pytest.raises(SystemExit, match="need RENAR_BUILD_API_URL set to an https://"):
            launcher_mod._check_release_api_url(target)

    @pytest.mark.parametrize("target", ["windows", "linux", "macos", "web", "apk", None])
    @pytest.mark.parametrize("address", ["http://api.renar.app", "http://127.0.0.1:8000", "api.renar.app", ""])
    def test_a_build_refuses_anything_but_https(self, monkeypatch, target, address):
        monkeypatch.setenv("RENAR_BUILD_API_URL", address)
        with pytest.raises(SystemExit, match="need RENAR_BUILD_API_URL set to an https://"):
            launcher_mod._check_release_api_url(target)

    def test_the_refusal_names_the_channel_and_the_address(self, monkeypatch):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "http://192.168.0.50:8000")
        with pytest.raises(SystemExit, match=r"`windows` builds.*'http://192\.168\.0\.50:8000'"):
            launcher_mod._check_release_api_url("windows")

    def test_a_refused_build_stamps_nothing_and_stops_before_the_build(self, monkeypatch):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "http://127.0.0.1:8000")
        monkeypatch.setattr(sys, "argv", ["build", "windows"])
        with (
            patch.object(launcher_mod.platform, "system", return_value="Linux"),
            patch.object(launcher_mod, "_stamp_api_url") as stamp,
            patch.object(launcher_mod, "_stamp_app_version") as version,
            pytest.raises(SystemExit, match="need RENAR_BUILD_API_URL"),
        ):
            launcher_mod.build()
        stamp.assert_not_called()
        version.assert_not_called()


class _Stopped(Exception):
    """Stops _build() right after the build check, before anything is stamped."""


class TestBuildCheckOrder:
    def test_the_check_reads_the_address_from_the_env_file(self, monkeypatch):
        """A .env that holds the https address must count: the check runs after it is loaded."""
        monkeypatch.delenv("RENAR_BUILD_API_URL", raising=False)
        monkeypatch.setattr(sys, "argv", ["build", "windows"])

        def load_env(*args, **kwargs):
            monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.renar.app")

        with (
            patch.object(launcher_mod, "load_dotenv", side_effect=load_env),
            patch.object(launcher_mod, "_stamp_build_inputs", side_effect=_Stopped) as stamp,
            pytest.raises(_Stopped),
        ):
            launcher_mod._build()
        stamp.assert_called_once()

    def test_a_refused_address_is_refused_even_when_the_env_file_is_read(self, monkeypatch):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "http://127.0.0.1:8000")
        monkeypatch.setattr(sys, "argv", ["build", "windows"])
        with (
            patch.object(launcher_mod, "load_dotenv"),
            patch.object(launcher_mod, "_stamp_build_inputs") as stamp,
            pytest.raises(SystemExit, match="need RENAR_BUILD_API_URL"),
        ):
            launcher_mod._build()
        stamp.assert_not_called()


class TestRemoveTree:
    def test_a_missing_folder_is_left_alone(self, tmp_path):
        launcher_mod._remove_tree(tmp_path / "never-built")

    def test_an_existing_folder_is_removed(self, tmp_path):
        tree = tmp_path / "build"
        (tree / "nested").mkdir(parents=True)
        (tree / "nested" / "file.txt").write_text("stale")
        launcher_mod._remove_tree(tree)
        assert not tree.exists()

    def test_a_folder_that_cannot_be_removed_is_logged_not_ignored(self, tmp_path, caplog):
        tree = tmp_path / "build"
        tree.mkdir()
        with (
            patch.object(launcher_mod.shutil, "rmtree", side_effect=OSError("locked")),
            caplog.at_level(logging.WARNING),
        ):
            launcher_mod._remove_tree(tree)
        assert "could not remove" in caplog.text
        assert "a stale copy may be used" in caplog.text


class TestWebPort:
    def test_a_port_flag_without_a_number_is_refused(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["web", "--port"])
        with pytest.raises(SystemExit, match="needs a port number"):
            launcher_mod.web()

    def test_a_short_port_flag_without_a_number_is_refused(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["web", "-p"])
        with pytest.raises(SystemExit, match="needs a port number"):
            launcher_mod.web()

    def test_the_port_is_handed_to_the_server(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["web", "-p", "8080"])
        monkeypatch.setenv("RENAR_FRONTEND_PORT", "0")  # registers the restore for teardown
        with patch("renar_frontend.serve_web.run") as run:
            launcher_mod.web()
        assert launcher_mod.os.environ["RENAR_FRONTEND_PORT"] == "8080"
        run.assert_called_once()
