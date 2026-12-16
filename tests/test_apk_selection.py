#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:35:38.384038
Revised: 2026/12/14 02:10:37.582240

The APK a build sends is this version's own file, never an older build's left in build/apk.

--publish uploads each ABI's APK and --tg sends the arm64 one. Both take the exact name the build writes
(app_update.apk_filename), so a stale APK of the same ABI can't stand in for it.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import renar_frontend.launcher as launcher_mod

ABIS = ("arm64-v8a", "armeabi-v7a", "x86_64")
OLD_BUILD = [f"renar-0.9.0-{abi}.apk" for abi in ABIS]


def _apk_dir(tmp_path, monkeypatch, names):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.0.0"\n', encoding="utf-8")
    apk_dir = tmp_path / "build" / "apk"
    apk_dir.mkdir(parents=True)
    for name in names:
        (apk_dir / name).write_bytes(b"apk " + name.encode())
    return apk_dir


class TestPublishSelection:
    def test_an_older_builds_apks_are_never_uploaded(self, tmp_path, monkeypatch):
        _apk_dir(tmp_path, monkeypatch, OLD_BUILD)
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.example.com")
        monkeypatch.setattr(launcher_mod, "decrypt_signing_key", lambda: b"unused")
        client = MagicMock()

        with pytest.raises(SystemExit, match="no arm64-v8a APK named renar-1.0.0-arm64-v8a.apk"):
            launcher_mod._publish_apks(None, launcher_mod.PublishTarget("/admin", "tok"), client=client)
        client.post.assert_not_called()


class TestTelegramSelection:
    def test_the_current_arm64_apk_is_the_one_picked(self, tmp_path, monkeypatch):
        _apk_dir(tmp_path, monkeypatch, [*OLD_BUILD, "renar-1.0.0-arm64-v8a.apk"])
        assert launcher_mod._telegram_apk() == Path("build") / "apk" / "renar-1.0.0-arm64-v8a.apk"

    def test_an_older_builds_arm64_apk_is_never_sent(self, tmp_path, monkeypatch):
        _apk_dir(tmp_path, monkeypatch, OLD_BUILD)
        keyring = MagicMock()
        keyring.get_password.return_value = "token"
        httpx = MagicMock()

        with (
            patch.dict("sys.modules", {"keyring": keyring, "httpx": httpx}),
            pytest.raises(SystemExit, match="renar-1.0.0-arm64-v8a.apk"),
        ):
            launcher_mod._send_apk_to_telegram(None)
        httpx.post.assert_not_called()


class TestTelegramNeedsASplitBuild:
    def test_tg_without_split_is_refused(self):
        with pytest.raises(SystemExit, match="--tg needs --split"):
            launcher_mod._refuse_tg_combination(True, "apk", ["--tg", "hello"])

    def test_tg_on_a_split_apk_build_is_allowed(self):
        launcher_mod._refuse_tg_combination(True, "apk", ["--split-per-abi"])

    @pytest.mark.parametrize("target", ["appbundle", "windows", None])
    def test_tg_on_another_target_is_refused(self, target):
        with pytest.raises(SystemExit, match="only supported"):
            launcher_mod._refuse_tg_combination(True, target, ["--split-per-abi"])

    def test_tg_with_an_arch_list_that_leaves_out_arm64_is_refused(self):
        with pytest.raises(SystemExit, match="leaves out"):
            launcher_mod._refuse_tg_combination(True, "apk", ["--split-per-abi", "--arch", "armeabi-v7a", "x86_64"])

    def test_tg_with_an_arch_list_that_has_arm64_is_allowed(self):
        launcher_mod._refuse_tg_combination(True, "apk", ["--split-per-abi", "--arch", "x86_64", "arm64-v8a"])

    def test_without_tg_nothing_is_refused(self):
        launcher_mod._refuse_tg_combination(False, "appbundle", [])
        launcher_mod._refuse_tg_combination(False, "apk", ["--arch", "x86_64"])


class TestTelegramClearsTheOldApk:
    def test_an_older_arm64_apk_under_either_name_is_removed_before_the_build(self, tmp_path, monkeypatch):
        apk_dir = _apk_dir(tmp_path, monkeypatch, [*OLD_BUILD, "renar-1.0.0-arm64-v8a.apk"])
        raw = "renar-frontend-arm64-v8a.apk"
        for name in ("renar-1.0.0-arm64-v8a.apk", raw):
            (apk_dir / f"{name}.sha1").write_text("sum")
        (apk_dir / raw).write_bytes(b"raw")

        launcher_mod._clear_telegram_apk(True)

        assert sorted(p.name for p in apk_dir.iterdir()) == sorted(OLD_BUILD)

    def test_without_tg_nothing_is_removed(self, tmp_path, monkeypatch):
        apk_dir = _apk_dir(tmp_path, monkeypatch, ["renar-1.0.0-arm64-v8a.apk"])
        launcher_mod._clear_telegram_apk(False)
        assert (apk_dir / "renar-1.0.0-arm64-v8a.apk").is_file()

    def test_a_file_that_cannot_be_removed_stops_the_build(self, tmp_path, monkeypatch):
        apk_dir = _apk_dir(tmp_path, monkeypatch, ["renar-1.0.0-arm64-v8a.apk"])

        def refuse(self, missing_ok=False):
            raise PermissionError("held open")

        monkeypatch.setattr(Path, "unlink", refuse)
        with pytest.raises(SystemExit, match="could not remove the old"):
            launcher_mod._clear_telegram_apk(True)
        assert (apk_dir / "renar-1.0.0-arm64-v8a.apk").is_file()
