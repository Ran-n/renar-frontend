#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:47:20.713891
Revised: 2026/12/14 02:10:38.326314

Two release guards in `uv run build`: Android builds carry a build number
(versionCode) worked out from the version, and the build output must not
carry the build machine's user folder name.
"""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import test_launcher_build_tooling as tooling

import renar_frontend.launcher as launcher_mod


class TestAndroidBuildNumber:
    @pytest.mark.parametrize(
        ("version", "number"), [("0.25.2", 2502), ("1.0.0", 10000), ("0.0.1", 1), ("2.99.99", 29999)]
    )
    def test_number_from_version(self, version, number):
        assert launcher_mod._android_build_number(version) == number

    def test_numbers_rise_across_versions(self):
        numbers = [launcher_mod._android_build_number(v) for v in ("0.25.2", "0.25.3", "0.26.0", "1.0.0")]
        assert numbers == sorted(numbers)
        assert len(set(numbers)) == len(numbers)
        assert numbers[0] > 1  # above the build 1 every release had before

    @pytest.mark.parametrize("version", ["0.100.0", "1.2.100"])
    def test_a_part_of_100_or_more_is_refused(self, version):
        with pytest.raises(SystemExit, match="under 100"):
            launcher_mod._android_build_number(version)

    def test_an_unreadable_version_is_refused(self):
        with pytest.raises(SystemExit, match="build number"):
            launcher_mod._android_build_number("unknown")

    @pytest.mark.parametrize("target", ["apk", "aab"])
    def test_android_targets_get_the_number(self, target, monkeypatch):
        monkeypatch.setattr(launcher_mod, "_project_version", lambda _p: "0.25.2")
        assert launcher_mod._with_android_build_number(target, [target]) == [target, "--build-number", "2502"]

    @pytest.mark.parametrize("target", ["windows", "web", None])
    def test_other_targets_are_unchanged(self, target):
        assert launcher_mod._with_android_build_number(target, ["x"]) == ["x"]

    def test_a_given_build_number_wins(self):
        args = ["apk", "--build-number", "7"]
        assert launcher_mod._with_android_build_number("apk", args) == args

    def test_build_hands_the_number_to_flet(self, monkeypatch):
        monkeypatch.setattr(launcher_mod, "_project_version", lambda _p: "0.25.2")
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.example.com")
        tooling.TestBuild()._run_build_mocked(monkeypatch, argv=["build", "apk"])
        assert sys.argv[-2:] == ["--build-number", "2502"]

    def test_a_windows_build_gets_no_number(self, monkeypatch):
        # A desktop copy is a release that updates itself, so its build needs an https backend like the APK's.
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.example.com")
        tooling.TestBuild()._run_build_mocked(monkeypatch, argv=["build", "windows"])
        assert "--build-number" not in sys.argv


class TestUserNameCheck:
    def test_neutral_temp_reaches_the_build_environment(self, monkeypatch, tmp_path):
        monkeypatch.setenv("TMP", "before")
        monkeypatch.setenv("TEMP", "before")
        monkeypatch.setenv("RENAR_BUILD_TMP", str(tmp_path / "t"))
        launcher_mod._use_neutral_temp()
        assert os.environ["TMP"] == str(tmp_path / "t")
        assert os.environ["TEMP"] == str(tmp_path / "t")

    def test_unset_leaves_the_temp_folder_alone(self, monkeypatch):
        monkeypatch.setenv("TMP", "before")
        monkeypatch.setenv("TEMP", "before")
        monkeypatch.delenv("RENAR_BUILD_TMP", raising=False)
        launcher_mod._use_neutral_temp()
        assert os.environ["TMP"] == "before"
        assert os.environ["TEMP"] == "before"

    def test_a_hit_stops_the_build(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        out = tmp_path / "build" / "apk"
        out.mkdir(parents=True)
        (out / "x.so").write_bytes(f"C:/Users/{Path.home().name}/x".encode())
        with pytest.raises(SystemExit, match="user folder name"):
            launcher_mod._refuse_output_with_user_name("apk")

    def test_clean_or_missing_output_passes(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        launcher_mod._refuse_output_with_user_name("apk")  # no build/apk yet
        launcher_mod._refuse_output_with_user_name(None)
        (tmp_path / "build" / "web").mkdir(parents=True)
        (tmp_path / "build" / "web" / "index.html").write_bytes(b"clean")
        launcher_mod._refuse_output_with_user_name("web")

    def test_a_hit_stops_before_telegram(self, monkeypatch):
        """The real build flow, with the check finding the name: nothing is sent."""
        telegram = MagicMock()
        monkeypatch.setattr(launcher_mod, "_send_apk_to_telegram", telegram)

        def refuse(_target):
            raise SystemExit("leak")

        with pytest.raises(SystemExit, match="leak"):
            _run_with_refusing_check(monkeypatch, refuse)
        telegram.assert_not_called()


def _run_with_refusing_check(monkeypatch, refuse) -> None:
    """build() for `apk --tg` with every slow step mocked and the user-name check refusing."""
    monkeypatch.setattr(sys, "argv", ["build", "apk", "--split", "--tg"])
    monkeypatch.setenv("PYTHONUTF8", "1")
    steps = [
        "_clear_app_pycache",
        "_stamp_app_version",
        "_stamp_api_url",
        "_stamp_build_channel",
        "_clear_stale_flutter_template",
        "_clear_package_hash",
        "_stage_flutter_extensions",
        "_run_flet_build",
        "_verify_android_dependencies_bundled",
        "_use_neutral_temp",
        "_check_release_api_url",
        "_clear_telegram_apk",
        "load_dotenv",
    ]
    for name in steps:
        monkeypatch.setattr(launcher_mod, name, MagicMock())
    for name in (
        "_stamp_licenses",
        "_stale_flutter_lock",
        "_stamp_boot_screen",
        "_patch_android_manifest",
        "_patch_install_permission",
        "_patch_android_signing_config",
    ):
        monkeypatch.setattr(launcher_mod, name, MagicMock(return_value=False))
    monkeypatch.setattr(launcher_mod, "_refuse_output_with_user_name", refuse)
    launcher_mod.build()
