#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 16:25:48.431929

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
    @pytest.mark.parametrize("target", ["windows", "linux", "web", None])
    def test_non_store_targets_need_no_address(self, monkeypatch, target):
        monkeypatch.delenv("RENAR_BUILD_API_URL", raising=False)
        launcher_mod._check_release_api_url(target)

    @pytest.mark.parametrize("target", ["apk", "aab"])
    def test_a_store_release_with_an_https_address_passes(self, monkeypatch, target):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.renar.app")
        launcher_mod._check_release_api_url(target)

    @pytest.mark.parametrize("address", ["", "http://api.renar.app", "api.renar.app"])
    def test_a_store_release_refuses_anything_but_https(self, monkeypatch, address):
        monkeypatch.setenv("RENAR_BUILD_API_URL", address)
        with pytest.raises(SystemExit, match="need RENAR_BUILD_API_URL set to an https://"):
            launcher_mod._check_release_api_url("apk")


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
