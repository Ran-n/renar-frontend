#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:13:26.698198
Revised: 2026/11/25 09:23:43.055632

Tests for launcher.py build-tooling helpers not covered by the existing
test_launcher_android_manifest.py and test_launcher_android_signing.py files.

Covers: _clear_stale_build_output, _clear_stale_flutter_template,
_clear_package_hash, _stage_flutter_extensions, _clear_app_pycache,
_stamp_app_version, _stamp_api_url, _patch_startup_screen,
_resolve_flet_package_dir, _dart_color, _project_version,
_verify_android_dependencies_bundled, _kill_stale_dev_processes,
_patch_loading_page, main (entry point), web, _send_apk_to_telegram,
and build.
"""

import io
import json
import logging
import subprocess
import sys
import zipfile
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import MagicMock, patch

import pytest

import renar_frontend.launcher as launcher_mod
from renar_frontend.launcher import (
    DEFAULT_PORT,
    _branded_loading_page_dart,
    _clear_app_pycache,
    _clear_package_hash,
    _clear_stale_build_output,
    _clear_stale_flutter_template,
    _dart_color,
    _kill_stale_dev_processes,
    _patch_loading_page,
    _patch_startup_screen,
    _project_version,
    _resolve_flet_package_dir,
    _run_flet_build,
    _send_apk_to_telegram,
    _stage_flutter_extensions,
    _stamp_api_url,
    _stamp_app_version,
    _theme_splash_table,
    _verify_android_dependencies_bundled,
)


def _completed(stdout="", returncode=0) -> CompletedProcess:
    return CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr="")


class TestClearStaleBuildOutput:
    def test_known_platform_calls_rmtree(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        platform_dir = tmp_path / "build" / "windows"
        platform_dir.mkdir(parents=True)

        with (
            patch.object(launcher_mod, "platform") as mock_platform,
            patch.object(launcher_mod.shutil, "rmtree") as mock_rmtree,
        ):
            mock_platform.system.return_value = "Windows"
            _clear_stale_build_output()

        mock_rmtree.assert_called_once()
        args, kwargs = mock_rmtree.call_args
        assert args[0].name == "windows"
        assert kwargs.get("ignore_errors") is True

    def test_unknown_platform_does_nothing(self, monkeypatch):
        with (
            patch.object(launcher_mod, "platform") as mock_platform,
            patch.object(launcher_mod.shutil, "rmtree") as mock_rmtree,
        ):
            mock_platform.system.return_value = "TempleOS"
            _clear_stale_build_output()

        mock_rmtree.assert_not_called()


class TestClearStaleFlutterTemplate:
    def test_no_stamp_wipes_and_writes(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "build").mkdir()

        with patch.object(launcher_mod.shutil, "rmtree") as mock_rmtree, patch("flet.version.flet_version", "0.85.3"):
            _clear_stale_flutter_template()

        assert mock_rmtree.call_count == 2
        stamp = tmp_path / "build" / ".flet_build_version"
        assert stamp.exists()
        assert stamp.read_text().strip() == "0.85.3"

    def test_matching_stamp_is_noop(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "build").mkdir()
        stamp = tmp_path / "build" / ".flet_build_version"
        stamp.write_text("0.85.3")

        with patch.object(launcher_mod.shutil, "rmtree") as mock_rmtree, patch("flet.version.flet_version", "0.85.3"):
            _clear_stale_flutter_template()

        mock_rmtree.assert_not_called()

    def test_stale_stamp_triggers_wipe(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "build").mkdir()
        stamp = tmp_path / "build" / ".flet_build_version"
        stamp.write_text("0.28.0")

        with patch.object(launcher_mod.shutil, "rmtree") as mock_rmtree, patch("flet.version.flet_version", "0.85.3"):
            _clear_stale_flutter_template()

        assert mock_rmtree.call_count == 2
        assert stamp.read_text().strip() == "0.85.3"


class TestClearPackageHash:
    def test_removes_file_when_present(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        hash_dir = tmp_path / "build" / ".hash"
        hash_dir.mkdir(parents=True)
        pkg_file = hash_dir / "package"
        pkg_file.write_text("abc123")

        _clear_package_hash()

        assert not pkg_file.exists()

    def test_noop_when_file_absent(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "build" / ".hash").mkdir(parents=True)
        _clear_package_hash()


class TestStageFlutterExtensions:
    def test_copies_extension_with_pubspec(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        flutter_dir = tmp_path / "fake_site" / "flutter"
        ext = flutter_dir / "flet_webview"
        ext.mkdir(parents=True)
        (ext / "pubspec.yaml").write_text("name: flet_webview")
        (ext / "lib.dart").write_text("void main() {}")

        monkeypatch.setattr(sys, "path", [str(tmp_path / "fake_site")])
        monkeypatch.setattr(sys, "prefix", str(tmp_path / "nonexistent_prefix"))

        _stage_flutter_extensions()

        dest = tmp_path / "build" / "flutter-packages" / "flet_webview"
        assert dest.is_dir()
        assert (dest / "pubspec.yaml").exists()

    def test_ignores_dir_without_pubspec(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        flutter_dir = tmp_path / "fake_site" / "flutter"
        no_pubspec = flutter_dir / "not_a_package"
        no_pubspec.mkdir(parents=True)
        (no_pubspec / "something.dart").write_text("void main() {}")

        monkeypatch.setattr(sys, "path", [str(tmp_path / "fake_site")])
        monkeypatch.setattr(sys, "prefix", str(tmp_path / "nonexistent_prefix"))

        _stage_flutter_extensions()

        dest = tmp_path / "build" / "flutter-packages"
        assert not dest.exists()

    def test_noop_when_no_flutter_dir_on_path(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(sys, "path", [str(tmp_path / "no_flutter_here")])
        monkeypatch.setattr(sys, "prefix", str(tmp_path / "nonexistent_prefix"))

        _stage_flutter_extensions()

        assert not (tmp_path / "build" / "flutter-packages").exists()


class TestClearAppPycache:
    def test_removes_pycache_dirs(self, tmp_path, monkeypatch):
        src = tmp_path / "src"
        (src / "__pycache__").mkdir(parents=True)
        (src / "sub" / "__pycache__").mkdir(parents=True)
        (src / "sub" / "mod.py").write_text("x = 1")

        monkeypatch.setattr(launcher_mod, "__file__", str(src / "launcher.py"))

        _clear_app_pycache()

        assert not (src / "__pycache__").exists()
        assert not (src / "sub" / "__pycache__").exists()
        assert (src / "sub" / "mod.py").exists()

    def test_noop_when_no_pycache(self, tmp_path, monkeypatch):
        src = tmp_path / "src"
        src.mkdir()
        monkeypatch.setattr(launcher_mod, "__file__", str(src / "launcher.py"))
        _clear_app_pycache()


class TestStampAppVersion:
    def test_writes_version_string(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").write_bytes(b'[project]\nversion = "3.7.1"\n')
        monkeypatch.chdir(tmp_path)

        written = {}

        def capture(self, content, encoding="utf-8"):
            written[str(self)] = content

        with patch.object(Path, "write_text", capture):
            _stamp_app_version()

        version_writes = {k: v for k, v in written.items() if "_version.py" in k}
        assert version_writes, f"write_text not called for _version.py; got: {list(written)}"
        assert list(version_writes.values())[0] == 'version = "3.7.1"\n'

    def test_version_format(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").write_bytes(b'[project]\nversion = "1.0.0"\n')
        monkeypatch.chdir(tmp_path)

        written = {}

        def capture(self, content, encoding="utf-8"):
            written[str(self)] = content

        with patch.object(Path, "write_text", capture):
            _stamp_app_version()

        content = next(v for k, v in written.items() if "_version.py" in k)
        assert content.startswith('version = "')
        assert content.endswith('"\n')


class TestStampApiUrl:
    def test_writes_default_url_when_env_not_set(self, monkeypatch):
        monkeypatch.delenv("RENAR_BUILD_API_URL", raising=False)

        written = {}

        def capture(self, content, encoding="utf-8"):
            written[str(self)] = content

        with patch.object(Path, "write_text", capture):
            _stamp_api_url()

        api_writes = {k: v for k, v in written.items() if "_api_url.py" in k}
        assert api_writes
        assert list(api_writes.values())[0] == 'api_url = "http://127.0.0.1:8000"\n'

    def test_writes_custom_url_from_env(self, monkeypatch):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.example.com")

        written = {}

        def capture(self, content, encoding="utf-8"):
            written[str(self)] = content

        with patch.object(Path, "write_text", capture):
            _stamp_api_url()

        api_writes = {k: v for k, v in written.items() if "_api_url.py" in k}
        assert list(api_writes.values())[0] == 'api_url = "https://api.example.com"\n'


class TestPatchStartupScreen:
    def _unpatched_dart(self) -> str:
        return (
            'final showAppBootScreen = bool.tryParse("False".toLowerCase()) ?? false;\n'
            "const appBootScreenMessage = 'Preparing the app for its first launch…';\n"
            'final showAppStartupScreen = bool.tryParse("False".toLowerCase()) ?? false;\n'
            "const appStartupScreenMessage = 'Getting things ready…';\n"
        )

    def test_noop_when_main_dart_missing(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert _patch_startup_screen() is False

    def test_patches_unpatched_main_dart(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        dart = tmp_path / "build" / "flutter" / "lib" / "main.dart"
        dart.parent.mkdir(parents=True)
        dart.write_text(self._unpatched_dart(), encoding="utf-8")

        assert _patch_startup_screen() is True

        result = dart.read_text(encoding="utf-8")
        assert '"True"' in result
        assert "Preparing Renar" in result
        assert "Starting Renar" in result

    def test_idempotent_on_already_patched(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        dart = tmp_path / "build" / "flutter" / "lib" / "main.dart"
        dart.parent.mkdir(parents=True)
        dart.write_text(self._unpatched_dart(), encoding="utf-8")

        assert _patch_startup_screen() is True
        patched = dart.read_text(encoding="utf-8")

        assert _patch_startup_screen() is False
        assert dart.read_text(encoding="utf-8") == patched

    def test_noop_when_no_patch_markers_match(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        dart = tmp_path / "build" / "flutter" / "lib" / "main.dart"
        dart.parent.mkdir(parents=True)
        dart.write_text("void main() {}\n", encoding="utf-8")

        assert _patch_startup_screen() is False


class TestResolveFletPackageDir:
    def test_returns_none_when_config_missing(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert _resolve_flet_package_dir() is None

    def test_returns_none_when_flet_not_listed(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        config_path = tmp_path / "build" / "flutter" / ".dart_tool" / "package_config.json"
        config_path.parent.mkdir(parents=True)
        config_path.write_text(
            json.dumps({"packages": [{"name": "other", "rootUri": "file:///some/path"}]}),
            encoding="utf-8",
        )

        assert _resolve_flet_package_dir() is None

    def test_returns_path_for_flet_package(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        flet_root = tmp_path / "pub-cache" / "flet"
        flet_root.mkdir(parents=True)
        config_path = tmp_path / "build" / "flutter" / ".dart_tool" / "package_config.json"
        config_path.parent.mkdir(parents=True)
        config_path.write_text(
            json.dumps({"packages": [{"name": "flet", "rootUri": flet_root.as_uri()}]}),
            encoding="utf-8",
        )

        result = _resolve_flet_package_dir()
        assert result is not None
        assert result.name == "flet"


class TestDartColor:
    def test_strips_hash_and_uppercases(self):
        assert _dart_color("#282828") == "0xFF282828"

    def test_handles_no_leading_hash(self):
        assert _dart_color("ff0000") == "0xFFFF0000"

    def test_lowercase_hex_uppercased(self):
        assert _dart_color("#aabbcc") == "0xFFAABBCC"


class TestProjectVersion:
    def test_reads_version(self, tmp_path):
        (tmp_path / "pyproject.toml").write_bytes(b'[project]\nversion = "5.0.1"\n')
        assert _project_version(tmp_path / "pyproject.toml") == "5.0.1"

    def test_returns_unknown_on_missing_file(self, tmp_path):
        assert _project_version(tmp_path / "nonexistent.toml") == "unknown"

    def test_returns_unknown_on_missing_version_key(self, tmp_path):
        (tmp_path / "pyproject.toml").write_bytes(b"[project]\nname = 'renar'\n")
        assert _project_version(tmp_path / "pyproject.toml") == "unknown"


def _make_apk(
    path: Path,
    abi: str,
    has_site_packages: bool = True,
    has_certifi: bool = True,
    flet_1_layout: bool = False,
) -> None:
    with zipfile.ZipFile(path, "w") as apk:
        if has_site_packages:
            inner_buf = io.BytesIO()
            with zipfile.ZipFile(inner_buf, "w") as inner:
                if has_certifi:
                    inner.writestr("certifi/__init__.py", "")
                inner.writestr("httpx/__init__.py", "")
            entry = "assets/sitepackages.zip" if flet_1_layout else f"lib/{abi}/libpythonsitepackages.so"
            apk.writestr(entry, inner_buf.getvalue())
        apk.writestr("classes.dex", b"dex")


class TestVerifyAndroidDependenciesBundled:
    def test_noop_for_non_apk_target(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        _verify_android_dependencies_bundled("appbundle", [])

    def test_passes_when_site_packages_present_with_certifi(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        _make_apk(apk_dir / "app-arm64-v8a-release.apk", "arm64-v8a")

        _verify_android_dependencies_bundled("apk", [])

    def test_raises_when_site_packages_missing(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        _make_apk(apk_dir / "app-arm64-v8a-release.apk", "arm64-v8a", has_site_packages=False)

        with pytest.raises(SystemExit, match="sitepackages.zip"):
            _verify_android_dependencies_bundled("apk", [])

    def test_passes_with_flet_1_site_packages_asset(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        _make_apk(apk_dir / "renar-frontend-arm64-v8a.apk", "arm64-v8a", flet_1_layout=True)

        _verify_android_dependencies_bundled("apk", [])

    def test_raises_when_certifi_missing_from_flet_1_asset(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        _make_apk(apk_dir / "renar-frontend-arm64-v8a.apk", "arm64-v8a", has_certifi=False, flet_1_layout=True)

        with pytest.raises(SystemExit, match="certifi"):
            _verify_android_dependencies_bundled("apk", [])

    def test_ignores_unrelated_zip_assets(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        apk_path = apk_dir / "renar-frontend-arm64-v8a.apk"
        _make_apk(apk_path, "arm64-v8a", has_site_packages=False)
        with zipfile.ZipFile(apk_path, "a") as apk:
            apk.writestr("assets/app.zip", b"")
            apk.writestr("assets/stdlib.zip", b"")

        with pytest.raises(SystemExit, match="sitepackages.zip"):
            _verify_android_dependencies_bundled("apk", [])

    def test_raises_when_certifi_missing(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        _make_apk(apk_dir / "app-arm64-v8a-release.apk", "arm64-v8a", has_certifi=False)

        with pytest.raises(SystemExit, match="certifi"):
            _verify_android_dependencies_bundled("apk", [])

    def test_skips_apk_for_wrong_arch_when_arch_restricted(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        _make_apk(apk_dir / "app-armeabi-v7a-release.apk", "armeabi-v7a", has_site_packages=False)

        _verify_android_dependencies_bundled("apk", ["arm64-v8a"])


class TestKillStaleDevProcesses:
    def test_noop_on_non_windows(self, monkeypatch):
        with (
            patch.object(launcher_mod.platform, "system", return_value="Linux"),
            patch.object(launcher_mod.subprocess, "run") as mock_run,
        ):
            _kill_stale_dev_processes()

        mock_run.assert_not_called()

    def test_noop_when_flet_window_is_open(self, monkeypatch):
        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run") as mock_run,
        ):
            mock_run.return_value = _completed("flet.exe  1234  Console")
            _kill_stale_dev_processes()

        assert mock_run.call_count == 1

    def test_noop_when_subprocess_raises(self, monkeypatch):
        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=OSError("tasklist not found")),
        ):
            _kill_stale_dev_processes()

    def test_kills_orphaned_processes(self, monkeypatch):
        own_pid = 9999
        app_exe = str(Path(sys.executable).resolve().parent / "app.exe").lower()
        wmic_output = f"{app_exe}  100  5000\n{app_exe}  {own_pid}  200\n"

        call_count = {"n": 0}

        def fake_run(args, **kwargs):
            call_count["n"] += 1
            if "tasklist" in args:
                return _completed("INFO: No tasks running.")
            if "wmic" in args:
                return _completed(wmic_output)
            return _completed()

        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=fake_run),
            patch.object(launcher_mod.os, "getpid", return_value=own_pid),
        ):
            _kill_stale_dev_processes()

        assert call_count["n"] >= 2

    def test_wmic_oserror_returns_cleanly(self, monkeypatch):
        call_count = {"n": 0}

        def fake_run(args, **kwargs):
            call_count["n"] += 1
            if "tasklist" in args:
                return _completed("INFO: No tasks running.")
            raise OSError("wmic unavailable")

        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=fake_run),
        ):
            _kill_stale_dev_processes()


class TestPatchLoadingPage:
    def test_noop_when_package_dir_not_found(self, monkeypatch):
        with patch.object(launcher_mod, "_resolve_flet_package_dir", return_value=None):
            assert _patch_loading_page() is False

    def test_noop_when_target_file_missing(self, tmp_path):
        pkg_dir = tmp_path / "flet"
        pkg_dir.mkdir()

        with patch.object(launcher_mod, "_resolve_flet_package_dir", return_value=pkg_dir):
            assert _patch_loading_page() is False

    def test_noop_when_already_patched(self, tmp_path):
        pkg_dir = tmp_path / "flet"
        target = pkg_dir / "lib" / "src" / "widgets" / "loading_page.dart"
        target.parent.mkdir(parents=True)
        desired = "branded_content"
        target.write_text(desired, encoding="utf-8")

        with (
            patch.object(launcher_mod, "_resolve_flet_package_dir", return_value=pkg_dir),
            patch.object(launcher_mod, "_branded_loading_page_dart", return_value=desired),
        ):
            assert _patch_loading_page() is False

    def test_writes_and_returns_true_when_different(self, tmp_path):
        pkg_dir = tmp_path / "flet"
        target = pkg_dir / "lib" / "src" / "widgets" / "loading_page.dart"
        target.parent.mkdir(parents=True)
        target.write_text("old_content", encoding="utf-8")

        with (
            patch.object(launcher_mod, "_resolve_flet_package_dir", return_value=pkg_dir),
            patch.object(launcher_mod, "_branded_loading_page_dart", return_value="new_content"),
        ):
            assert _patch_loading_page() is True

        assert target.read_text(encoding="utf-8") == "new_content"


class TestLauncherMainEntryPoint:
    def test_injects_port_and_calls_flet(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["app"])
        monkeypatch.delenv("RENAR_FRONTEND_PORT", raising=False)

        with (
            patch.object(launcher_mod, "load_dotenv"),
            patch.object(launcher_mod, "_clear_stale_build_output"),
            patch.object(launcher_mod, "_kill_stale_dev_processes"),
            patch("flet.cli.main") as mock_flet,
        ):
            from renar_frontend.launcher import main as launcher_main

            launcher_main()

        assert sys.argv == ["flet", "run", "--port", DEFAULT_PORT]
        mock_flet.assert_called_once()

    def test_preserves_explicit_port_arg(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["app", "--port", "9000"])

        with (
            patch.object(launcher_mod, "load_dotenv"),
            patch.object(launcher_mod, "_clear_stale_build_output"),
            patch.object(launcher_mod, "_kill_stale_dev_processes"),
            patch("flet.cli.main"),
        ):
            from renar_frontend.launcher import main as launcher_main

            launcher_main()

        assert "--port" in sys.argv
        assert sys.argv[sys.argv.index("--port") + 1] == "9000"

    def test_preserves_p_short_flag(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["app", "-p", "7777"])

        with (
            patch.object(launcher_mod, "load_dotenv"),
            patch.object(launcher_mod, "_clear_stale_build_output"),
            patch.object(launcher_mod, "_kill_stale_dev_processes"),
            patch("flet.cli.main"),
        ):
            from renar_frontend.launcher import main as launcher_main

            launcher_main()

        assert "-p" in sys.argv
        assert sys.argv[sys.argv.index("-p") + 1] == "7777"


class TestWebEntryPoint:
    def test_calls_serve_web_run(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["web"])

        with patch("renar_frontend.serve_web.run") as mock_run:
            from renar_frontend.launcher import web as launcher_web

            launcher_web()

        mock_run.assert_called_once()

    def test_extracts_port_from_port_flag(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["web", "--port", "9500"])
        monkeypatch.delenv("RENAR_FRONTEND_PORT", raising=False)

        with patch("renar_frontend.serve_web.run"):
            from renar_frontend.launcher import web as launcher_web

            launcher_web()

        import os

        assert os.environ.get("RENAR_FRONTEND_PORT") == "9500"

    def test_extracts_port_from_p_flag(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["web", "-p", "8100"])
        monkeypatch.delenv("RENAR_FRONTEND_PORT", raising=False)

        with patch("renar_frontend.serve_web.run"):
            from renar_frontend.launcher import web as launcher_web

            launcher_web()

        import os

        assert os.environ.get("RENAR_FRONTEND_PORT") == "8100"


class TestSendApkToTelegram:
    def test_raises_when_no_credentials(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "build" / "apk").mkdir(parents=True)

        with (
            patch.dict("sys.modules", {"keyring": MagicMock(get_password=MagicMock(return_value=None))}),
            pytest.raises(SystemExit, match="bot_token"),
        ):
            _send_apk_to_telegram(None)

    def test_raises_when_no_apk_found(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "build" / "apk").mkdir(parents=True)

        fake_keyring = MagicMock()
        fake_keyring.get_password = MagicMock(return_value="dummy")

        with (
            patch.dict("sys.modules", {"keyring": fake_keyring}),
            pytest.raises(SystemExit, match="no .apk"),
        ):
            _send_apk_to_telegram(None)

    def test_raises_when_apk_too_large(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        apk = apk_dir / "app-arm64-v8a.apk"
        apk.write_bytes(b"x")

        fake_keyring = MagicMock()
        fake_keyring.get_password = MagicMock(return_value="token")

        from renar_frontend import launcher as lm

        with (
            patch.dict("sys.modules", {"keyring": fake_keyring}),
            patch.object(lm, "_TELEGRAM_MAX_UPLOAD_BYTES", 0),
            pytest.raises(SystemExit, match="50 MB"),
        ):
            _send_apk_to_telegram(None)

    def test_raises_on_http_error(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        apk = apk_dir / "app-arm64-v8a.apk"
        apk.write_bytes(b"fake apk data")
        (tmp_path / "pyproject.toml").write_bytes(b'[project]\nversion = "1.0.0"\n')

        fake_keyring = MagicMock()
        fake_keyring.get_password = MagicMock(return_value="token")
        fake_response = MagicMock(status_code=400, text="Bad Request")
        fake_httpx = MagicMock()
        fake_httpx.post = MagicMock(return_value=fake_response)

        with (
            patch.dict("sys.modules", {"keyring": fake_keyring, "httpx": fake_httpx}),
            pytest.raises(SystemExit, match="400"),
        ):
            _send_apk_to_telegram(None)

    def test_success_path_logs_and_returns(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk_dir = tmp_path / "build" / "apk"
        apk_dir.mkdir(parents=True)
        apk = apk_dir / "app-arm64-v8a.apk"
        apk.write_bytes(b"fake apk data")
        (tmp_path / "pyproject.toml").write_bytes(b'[project]\nversion = "1.0.0"\n')

        fake_keyring = MagicMock()
        fake_keyring.get_password = MagicMock(return_value="token")
        fake_response = MagicMock(status_code=200)
        fake_httpx = MagicMock()
        fake_httpx.post = MagicMock(return_value=fake_response)

        with patch.dict("sys.modules", {"keyring": fake_keyring, "httpx": fake_httpx}):
            _send_apk_to_telegram("test message")

        fake_httpx.post.assert_called_once()
        call_kwargs = fake_httpx.post.call_args
        assert "sendDocument" in call_kwargs[0][0]


class TestBuild:
    def test_re_exec_on_windows_without_pythonutf8(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["build", "apk"])
        monkeypatch.delenv("PYTHONUTF8", raising=False)

        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run") as mock_run,
            pytest.raises(SystemExit) as exc_info,
        ):
            mock_run.return_value = _completed(returncode=0)
            from renar_frontend.launcher import build

            build()

        mock_run.assert_called_once()
        assert exc_info.value.code == 0

    def _run_build_mocked(self, monkeypatch, argv=None, env_extras=None):
        if argv is not None:
            monkeypatch.setattr(sys, "argv", argv)
        monkeypatch.setenv("PYTHONUTF8", "1")
        if env_extras:
            for k, v in env_extras.items():
                monkeypatch.setenv(k, v)

        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": MagicMock(),
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "_send_apk_to_telegram": MagicMock(),
            "load_dotenv": MagicMock(),
        }

        applied = {}
        for name, mock in patches.items():
            p = patch.object(launcher_mod, name, mock)
            p.start()
            applied[name] = (p, mock)

        try:
            from renar_frontend.launcher import build

            build()
        finally:
            for p, _ in applied.values():
                p.stop()

        return {name: mock for name, (_, mock) in applied.items()}

    def test_main_build_flow_calls_expected_functions(self, monkeypatch):
        mocks = self._run_build_mocked(monkeypatch, argv=["build", "apk"])
        mocks["_run_flet_build"].assert_called_once()
        mocks["_stamp_app_version"].assert_called_once()
        mocks["_stamp_api_url"].assert_called_once()
        mocks["_verify_android_dependencies_bundled"].assert_called_once()

    def test_rebuild_triggered_when_patch_applied(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["build", "apk"])
        monkeypatch.setenv("PYTHONUTF8", "1")

        run_build_mock = MagicMock()
        patch_manifest_mock = MagicMock(return_value=True)

        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": run_build_mock,
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": patch_manifest_mock,
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "load_dotenv": MagicMock(),
        }

        applied = [patch.object(launcher_mod, name, mock) for name, mock in patches.items()]
        for p in applied:
            p.start()
        try:
            from renar_frontend.launcher import build

            build()
        finally:
            for p in applied:
                p.stop()

        assert run_build_mock.call_count == 2

    def test_tg_flag_raises_for_non_apk_target(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["build", "appbundle", "--tg"])
        monkeypatch.setenv("PYTHONUTF8", "1")

        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": MagicMock(),
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "load_dotenv": MagicMock(),
        }

        applied = [patch.object(launcher_mod, name, mock) for name, mock in patches.items()]
        for p in applied:
            p.start()
        try:
            from renar_frontend.launcher import build

            with pytest.raises(SystemExit, match="--tg"):
                build()
        finally:
            for p in applied:
                p.stop()

    def test_tg_flag_calls_send_apk(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["build", "apk", "--tg", "look ma a message"])
        monkeypatch.setenv("PYTHONUTF8", "1")

        send_mock = MagicMock()
        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": MagicMock(),
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "_send_apk_to_telegram": send_mock,
            "load_dotenv": MagicMock(),
        }

        applied = [patch.object(launcher_mod, name, mock) for name, mock in patches.items()]
        for p in applied:
            p.start()
        try:
            from renar_frontend.launcher import build

            build()
        finally:
            for p in applied:
                p.stop()

        send_mock.assert_called_once_with("look ma a message")

    def test_split_arg_aliased(self, monkeypatch):
        captured_argv = []

        def capture_run_flet_build():
            captured_argv[:] = sys.argv[:]

        monkeypatch.setattr(sys, "argv", ["build", "apk", "--split"])
        monkeypatch.setenv("PYTHONUTF8", "1")

        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": capture_run_flet_build,
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "load_dotenv": MagicMock(),
        }

        applied = [patch.object(launcher_mod, name, mock) for name, mock in patches.items()]
        for p in applied:
            p.start()
        try:
            from renar_frontend.launcher import build

            build()
        finally:
            for p in applied:
                p.stop()

        assert "--split-per-abi" in captured_argv
        assert "--split" not in captured_argv

    def test_explicit_adaptive_icon_bg_not_overridden(self, monkeypatch):
        captured_argv = []

        def capture_run_flet_build():
            captured_argv[:] = sys.argv[:]

        monkeypatch.setattr(sys, "argv", ["build", "apk", "--android-adaptive-icon-background", "#ff0000"])
        monkeypatch.setenv("PYTHONUTF8", "1")

        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": capture_run_flet_build,
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "load_dotenv": MagicMock(),
        }

        applied = [patch.object(launcher_mod, name, mock) for name, mock in patches.items()]
        for p in applied:
            p.start()
        try:
            from renar_frontend.launcher import build

            build()
        finally:
            for p in applied:
                p.stop()

        bg_idx = captured_argv.index("--android-adaptive-icon-background")
        assert captured_argv[bg_idx + 1] == "#ff0000"

    def test_arch_arg_collected(self, monkeypatch):
        captured_archs = []
        original_verify = MagicMock(side_effect=lambda platform, archs: captured_archs.extend(archs))

        monkeypatch.setattr(sys, "argv", ["build", "apk", "--arch", "arm64-v8a"])
        monkeypatch.setenv("PYTHONUTF8", "1")

        patches = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": MagicMock(),
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": original_verify,
            "load_dotenv": MagicMock(),
        }

        applied = [patch.object(launcher_mod, name, mock) for name, mock in patches.items()]
        for p in applied:
            p.start()
        try:
            from renar_frontend.launcher import build

            build()
        finally:
            for p in applied:
                p.stop()

        assert "arm64-v8a" in captured_archs


class TestThemeSplashTable:
    def test_returns_list_of_tuples(self):
        table = _theme_splash_table()
        assert isinstance(table, list)
        assert len(table) > 0

    def test_tuple_structure(self):
        table = _theme_splash_table()
        for name, is_light, bg, accent in table:
            assert isinstance(name, str) and name
            assert isinstance(is_light, bool)
            assert isinstance(bg, str) and bg.startswith("#")
            assert accent is None or (isinstance(accent, str) and accent.startswith("#"))


class TestBrandedLoadingPageDart:
    def test_returns_dart_source_string(self):
        result = _branded_loading_page_dart()
        assert isinstance(result, str)
        assert "LoadingPage" in result
        assert "SharedPreferences" in result

    def test_contains_marker_comment(self):
        result = _branded_loading_page_dart()
        from renar_frontend.launcher import _LOADING_PAGE_MARKER

        assert _LOADING_PAGE_MARKER in result

    def test_contains_theme_entries(self):
        result = _branded_loading_page_dart()
        assert "_kThemeSplash" in result


def _flet_cli_modules():
    """Stub sys.modules entries for flet_cli which is only available at build
    time and not installed in the test environment."""
    fake_cmd = MagicMock()
    fake_cmd.BaseBuildCommand._renar_extension_staging = True
    fake_cmd.BaseBuildCommand.run = MagicMock()
    return {
        "flet_cli": MagicMock(),
        "flet_cli.commands": MagicMock(),
        "flet_cli.commands.build_base": fake_cmd,
    }


class TestRunFletBuild:
    def test_swallows_clean_system_exit(self):
        with (
            patch.dict("sys.modules", _flet_cli_modules()),
            patch("flet.cli.main", side_effect=SystemExit(0)),
        ):
            _run_flet_build()

    def test_propagates_nonzero_system_exit(self):
        with (
            patch.dict("sys.modules", _flet_cli_modules()),
            patch("flet.cli.main", side_effect=SystemExit(2)),
            pytest.raises(SystemExit) as exc,
        ):
            _run_flet_build()
        assert exc.value.code == 2

    def test_completes_without_error_on_clean_return(self):
        with (
            patch.dict("sys.modules", _flet_cli_modules()),
            patch("flet.cli.main"),
        ):
            _run_flet_build()

    def test_patches_base_build_command_run_when_not_yet_staged(self):
        mods = _flet_cli_modules()
        mods["flet_cli.commands.build_base"].BaseBuildCommand._renar_extension_staging = False
        staged_calls = []

        def recording_stage():
            staged_calls.append(True)

        with (
            patch.dict("sys.modules", mods),
            patch("flet.cli.main"),
            patch.object(
                __import__("renar_frontend.launcher", fromlist=["_stage_flutter_extensions"]),
                "_stage_flutter_extensions",
                side_effect=recording_stage,
            ),
        ):
            _run_flet_build()
            bbc = mods["flet_cli.commands.build_base"].BaseBuildCommand
            assert getattr(bbc, "_renar_extension_staging", False) is True
            patched_run = bbc.run
            fake_self = MagicMock()
            patched_run(fake_self, ["dart", "run", "serious_python:main", "pkg"], "/cwd")
            assert staged_calls == [True]
            # false branch: args without serious_python:main must not call staging
            staged_calls.clear()
            patched_run(fake_self, ["dart", "compile", "exe", "lib/main.dart"], "/cwd")
            assert staged_calls == []


class TestKillStaleDevProcessesExtended:
    def test_blank_and_malformed_wmic_lines_skipped(self, monkeypatch):
        own_pid = 8888
        app_exe = str(Path(sys.executable).resolve().parent / "app.exe").lower()
        wmic_output = f"\n  \nCommandLine ParentProcessId ProcessId\n{app_exe}  100  5000\n"

        killed = []

        def fake_run(args, **kwargs):
            if "tasklist" in args:
                return _completed("INFO: No tasks running.")
            if "wmic" in args:
                return _completed(wmic_output)
            if "taskkill" in args:
                killed.append(args)
                return _completed()
            return _completed()

        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=fake_run),
            patch.object(launcher_mod.os, "getpid", return_value=own_pid),
        ):
            _kill_stale_dev_processes()

        assert any("5000" in str(k) for k in killed)

    def test_non_matching_command_not_added_as_candidate(self, monkeypatch):
        own_pid = 7777
        wmic_output = "some_other_process.exe  100  1234\n"

        killed = []

        def fake_run(args, **kwargs):
            if "tasklist" in args:
                return _completed("INFO: No tasks running.")
            if "wmic" in args:
                return _completed(wmic_output)
            if "taskkill" in args:
                killed.append(args)
                return _completed()
            return _completed()

        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=fake_run),
            patch.object(launcher_mod.os, "getpid", return_value=own_pid),
        ):
            _kill_stale_dev_processes()

        assert killed == []

    def test_ancestor_chain_walk_protects_parent(self, monkeypatch):
        own_pid = 6000
        parent_pid = 5000
        grandparent_pid = 4000
        app_exe = str(Path(sys.executable).resolve().parent / "app.exe").lower()
        wmic_output = f"{app_exe}  {grandparent_pid}  {parent_pid}\n{app_exe}  {parent_pid}  {own_pid}\n"

        killed = []

        def fake_run(args, **kwargs):
            if "tasklist" in args:
                return _completed("INFO: No tasks running.")
            if "wmic" in args:
                return _completed(wmic_output)
            if "taskkill" in args:
                killed.append(args)
                return _completed()
            return _completed()

        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=fake_run),
            patch.object(launcher_mod.os, "getpid", return_value=own_pid),
        ):
            _kill_stale_dev_processes()

        killed_pids = [str(p) for k in killed for p in k if str(p).isdigit()]
        assert str(parent_pid) not in killed_pids
        assert str(own_pid) not in killed_pids


_SIGNING_ENV = {
    "RENAR_ANDROID_KEYSTORE_PATH": "k.jks",
    "RENAR_ANDROID_KEYSTORE_PASSWORD": "pw",
    "RENAR_ANDROID_KEY_ALIAS": "upload",
    "RENAR_ANDROID_KEY_PASSWORD": "pw",
}


_HOST = "127.0.0.1:8000"  # _build_api_url()'s default
_TARGET = launcher_mod.PublishTarget(admin_path="/panel-x", api_token="tok")


def _keyring(values: dict | None):
    if values is None:
        values = {f"{_HOST}:api_token": "tok", f"{_HOST}:admin_path": "panel-x/"}
    return MagicMock(
        get_password=MagicMock(
            side_effect=lambda service, key: values.get(key) if service == "renar-backend-admin" else None
        )
    )


class TestPublish:
    """`uv run build apk --split --publish [notes]` (TODO item 30)."""

    def _run_build(self, monkeypatch, argv, *, signing=True, keyring_values=None, flet_build=None):
        monkeypatch.setattr(sys, "argv", argv)
        monkeypatch.delenv("RENAR_BUILD_API_URL", raising=False)
        monkeypatch.setenv("PYTHONUTF8", "1")
        for name, value in _SIGNING_ENV.items():
            if signing:
                monkeypatch.setenv(name, value)
            else:
                monkeypatch.delenv(name, raising=False)

        def must_not_build():
            raise AssertionError("refusal must happen before the slow flet build")

        mocks = {
            "_clear_app_pycache": MagicMock(),
            "_stamp_app_version": MagicMock(),
            "_stamp_api_url": MagicMock(),
            "_stamp_build_channel": MagicMock(),
            "_clear_stale_flutter_template": MagicMock(),
            "_clear_package_hash": MagicMock(),
            "_stage_flutter_extensions": MagicMock(),
            "_run_flet_build": flet_build or MagicMock(side_effect=must_not_build),
            "_patch_startup_screen": MagicMock(return_value=False),
            "_patch_loading_page": MagicMock(return_value=False),
            "_patch_android_manifest": MagicMock(return_value=False),
            "_patch_install_permission": MagicMock(return_value=False),
            "_patch_android_signing_config": MagicMock(return_value=False),
            "_verify_android_dependencies_bundled": MagicMock(),
            "_send_apk_to_telegram": MagicMock(),
            "_publish_apks": MagicMock(),
            "load_dotenv": MagicMock(),
        }
        applied = [patch.object(launcher_mod, name, mock) for name, mock in mocks.items()]
        applied.append(patch.dict("sys.modules", {"keyring": _keyring(keyring_values)}))
        for p in applied:
            p.start()
        try:
            launcher_mod.build()
        finally:
            for p in applied:
                p.stop()
        return mocks

    def test_publish_rejects_non_apk_target(self, monkeypatch):
        with pytest.raises(SystemExit, match="only supported for `uv run build apk`"):
            self._run_build(monkeypatch, ["build", "aab", "--publish"])

    def test_publish_requires_split(self, monkeypatch):
        with pytest.raises(SystemExit, match="needs --split"):
            self._run_build(monkeypatch, ["build", "apk", "--publish"])

    def test_publish_requires_release_signing(self, monkeypatch):
        with pytest.raises(SystemExit, match="needs release signing"):
            self._run_build(monkeypatch, ["build", "apk", "--split", "--publish"], signing=False)

    def test_publish_requires_keyring_credentials(self, monkeypatch):
        with pytest.raises(SystemExit, match="renar-backend-admin") as exc:
            self._run_build(monkeypatch, ["build", "apk", "--split", "--publish"], keyring_values={})
        message = str(exc.value)
        assert f"keyring.set_password('renar-backend-admin', '{_HOST}:api_token'" in message
        assert f"keyring.set_password('renar-backend-admin', '{_HOST}:admin_path'" in message

    def test_publish_requires_admin_path_too(self, monkeypatch):
        """A token alone isn't enough: posting to the default /admin of a
        server that renamed it is a honeypot hit and a permaban."""
        with pytest.raises(SystemExit, match="admin_path"):
            self._run_build(
                monkeypatch, ["build", "apk", "--split", "--publish"], keyring_values={f"{_HOST}:api_token": "tok"}
            )

    def test_publish_rejects_blank_admin_path(self, monkeypatch):
        values = {f"{_HOST}:api_token": "tok", f"{_HOST}:admin_path": " / "}
        with pytest.raises(SystemExit, match="is empty"):
            self._run_build(monkeypatch, ["build", "apk", "--split", "--publish"], keyring_values=values)

    def test_publish_credentials_keyed_by_target_host(self, monkeypatch):
        """Dev and prod have different tokens and admin paths."""
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.renar.app")
        values = {"api.renar.app:api_token": "prod-tok", "api.renar.app:admin_path": "/prod-panel"}
        with patch.dict("sys.modules", {"keyring": _keyring(values)}):
            for name, value in _SIGNING_ENV.items():
                monkeypatch.setenv(name, value)
            target = launcher_mod._publish_credentials("apk", ["--split-per-abi"])
        assert target == launcher_mod.PublishTarget(admin_path="/prod-panel", api_token="prod-tok")

    def _credentials(self, monkeypatch, extra: dict):
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.renar.app")
        values = {"api.renar.app:api_token": "prod-tok", "api.renar.app:admin_path": "/prod-panel", **extra}
        for name, value in _SIGNING_ENV.items():
            monkeypatch.setenv(name, value)
        with patch.dict("sys.modules", {"keyring": _keyring(values)}):
            return launcher_mod._publish_credentials("apk", ["--split-per-abi"])

    def test_publish_credentials_reads_cf_access_pair(self, monkeypatch):
        """A host behind Cloudflare Access carries its service token."""
        target = self._credentials(
            monkeypatch,
            {"api.renar.app:cf_access_client_id": " id.access ", "api.renar.app:cf_access_client_secret": "s3cret\n"},
        )
        assert target == launcher_mod.PublishTarget(
            admin_path="/prod-panel",
            api_token="prod-tok",
            cf_access_client_id="id.access",
            cf_access_client_secret="s3cret",
        )

    def test_publish_credentials_without_cf_access_pair(self, monkeypatch):
        target = self._credentials(monkeypatch, {})
        assert (target.cf_access_client_id, target.cf_access_client_secret) == (None, None)

    @pytest.mark.parametrize("only", ["cf_access_client_id", "cf_access_client_secret"])
    @pytest.mark.parametrize("other", [None, "", "   "])
    def test_publish_credentials_rejects_half_cf_access_pair(self, monkeypatch, only, other):
        names = {"cf_access_client_id", "cf_access_client_secret"}
        extra = {f"api.renar.app:{only}": "value"}
        if other is not None:
            extra[f"api.renar.app:{(names - {only}).pop()}"] = other
        message = "--publish: set both cf_access_client_id and cf_access_client_secret for api.renar.app, or neither"
        with pytest.raises(SystemExit, match=message):
            self._credentials(monkeypatch, extra)

    def test_publish_notes_parsing(self, monkeypatch):
        mocks = self._run_build(
            monkeypatch, ["build", "apk", "--split", "--publish", "fixed", "the", "crash"], flet_build=MagicMock()
        )
        mocks["_publish_apks"].assert_called_once_with("fixed the crash", _TARGET)
        assert sys.argv[:3] == ["flet", "build", "apk"]
        assert "fixed" not in sys.argv and "--publish" not in sys.argv
        assert "--split-per-abi" in sys.argv

    def test_publish_without_notes_passes_none(self, monkeypatch):
        mocks = self._run_build(monkeypatch, ["build", "apk", "--split", "--publish"], flet_build=MagicMock())
        mocks["_publish_apks"].assert_called_once_with(None, _TARGET)

    def test_publish_and_tg_together(self, monkeypatch):
        mocks = self._run_build(
            monkeypatch,
            ["build", "apk", "--publish", "new", "build", "--split", "--tg", "hello"],
            flet_build=MagicMock(),
        )
        mocks["_publish_apks"].assert_called_once_with("new build", _TARGET)
        mocks["_send_apk_to_telegram"].assert_called_once_with("hello")

    def test_no_publish_flag_never_uploads(self, monkeypatch):
        mocks = self._run_build(monkeypatch, ["build", "apk", "--split"], flet_build=MagicMock())
        mocks["_publish_apks"].assert_not_called()

    def test_build_stamps_channel_from_target(self, monkeypatch):
        mocks = self._run_build(monkeypatch, ["build", "aab"], flet_build=MagicMock())
        mocks["_stamp_build_channel"].assert_called_once_with("aab")


def _fake_apks(tmp_path) -> Path:
    apk_dir = tmp_path / "build" / "apk"
    apk_dir.mkdir(parents=True)
    for abi in ("arm64-v8a", "armeabi-v7a", "x86_64"):
        (apk_dir / f"renar-frontend-{abi}.apk").write_bytes(b"PK\x03\x04" + abi.encode())
    (apk_dir / "renar-frontend.apk").write_bytes(b"PK\x03\x04universal")
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.23.0"\n', encoding="utf-8")
    return apk_dir


class TestPublishApks:
    def _client(self, handler):
        import httpx

        return httpx.Client(transport=httpx.MockTransport(handler))

    def test_publish_maps_files_to_platforms_and_skips_universal(self, tmp_path, monkeypatch, caplog):
        import logging

        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.dev.example/")
        _fake_apks(tmp_path)
        seen = []

        def handler(request):
            body = request.read()
            seen.append((str(request.url), request.headers["authorization"], body))
            return __import__("httpx").Response(201, json={})

        with caplog.at_level(logging.INFO, logger="renar_frontend.launcher"):
            launcher_mod._publish_apks("fixed it", _TARGET, client=self._client(handler))

        assert [url for url, _, _ in seen] == ["https://api.dev.example/panel-x/app-releases"] * 3
        assert all(auth == "Bearer tok" for _, auth, _ in seen)
        bodies = [body for _, _, body in seen]
        for abi, body in zip(("arm64-v8a", "armeabi-v7a", "x86_64"), bodies, strict=True):
            assert f"android-{abi}".encode() in body
            assert f"renar-frontend-{abi}.apk".encode() in body
            assert b"0.23.0" in body and b"fixed it" in body
        assert not any(b"universal" in body for body in bodies)
        assert "published android-arm64-v8a 0.23.0" in caplog.text

    def test_publish_200_reports_already_published(self, tmp_path, monkeypatch, caplog):
        import logging

        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        with caplog.at_level(logging.INFO, logger="renar_frontend.launcher"):
            launcher_mod._publish_apks(None, _TARGET, client=self._client(lambda r: httpx.Response(200, json={})))
        assert "already published android-x86_64 0.23.0 (same file)" in caplog.text

    def test_publish_401_reports_rejected_credentials(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        with pytest.raises(SystemExit, match="admin API token rejected"):
            launcher_mod._publish_apks(None, _TARGET, client=self._client(lambda r: httpx.Response(401)))

    def test_publish_409_reports_bump_version(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        with pytest.raises(SystemExit, match="0.23.0 is already published for android-arm64-v8a .*bump the version"):
            launcher_mod._publish_apks(None, _TARGET, client=self._client(lambda r: httpx.Response(409)))

    def test_publish_sends_cf_access_headers(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        seen = []

        def handler(request):
            seen.append(request.headers)
            return httpx.Response(201, json={})

        target = _TARGET._replace(cf_access_client_id="id.access", cf_access_client_secret="s3cret")
        launcher_mod._publish_apks(None, target, client=self._client(handler))

        assert len(seen) == 3
        for headers in seen:
            assert headers["cf-access-client-id"] == "id.access"
            assert headers["cf-access-client-secret"] == "s3cret"
            assert headers["authorization"] == "Bearer tok"

    def test_publish_without_cf_access_pair_sends_no_access_headers(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        seen = []

        def handler(request):
            seen.append(request.headers)
            return httpx.Response(201, json={})

        launcher_mod._publish_apks(None, _TARGET, client=self._client(handler))

        assert len(seen) == 3
        assert not any("cf-access-client-id" in h or "cf-access-client-secret" in h for h in seen)

    def test_publish_never_logs_the_access_secret(self, tmp_path, monkeypatch, caplog):
        import logging

        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        target = _TARGET._replace(cf_access_client_id="id.access", cf_access_client_secret="s3cret-value")
        with caplog.at_level(logging.DEBUG), pytest.raises(SystemExit) as exc:
            launcher_mod._publish_apks(None, target, client=self._client(lambda r: httpx.Response(403)))
        assert "s3cret-value" not in caplog.text and "s3cret-value" not in str(exc.value)

    @pytest.mark.parametrize("status", [302, 403])
    def test_publish_access_block_message(self, tmp_path, monkeypatch, status):
        import httpx

        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("RENAR_BUILD_API_URL", "https://api.renar.app/")
        _fake_apks(tmp_path)
        blocked = httpx.Response(status, text="<html>Cloudflare Access login page</html>")
        calls = iter([httpx.Response(201), blocked])
        with pytest.raises(SystemExit) as exc:
            launcher_mod._publish_apks(None, _TARGET, client=self._client(lambda r: next(calls)))
        message = str(exc.value)
        assert (
            f"--publish: Cloudflare Access blocked the upload to api.renar.app (HTTP {status}); "
            "store the service token in the keyring (see README Build)"
        ) in message
        assert "<html>" not in message
        assert "Already published: android-arm64-v8a." in message

    def test_publish_partial_failure_lists_published(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)
        calls = iter([httpx.Response(201), httpx.Response(500, text="boom")])
        with pytest.raises(SystemExit) as exc:
            launcher_mod._publish_apks(None, _TARGET, client=self._client(lambda r: next(calls)))
        message = str(exc.value)
        assert "HTTP 500 for android-armeabi-v7a: boom" in message
        assert "Already published: android-arm64-v8a." in message

    def test_publish_network_error_names_the_exception(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        _fake_apks(tmp_path)

        def handler(request):
            raise httpx.ConnectError("connection refused")

        with pytest.raises(SystemExit, match="connection refused"):
            launcher_mod._publish_apks(None, _TARGET, client=self._client(handler))

    def test_publish_missing_abi_file_stops(self, tmp_path, monkeypatch):
        import httpx

        monkeypatch.chdir(tmp_path)
        apk_dir = _fake_apks(tmp_path)
        (apk_dir / "renar-frontend-x86_64.apk").unlink()
        with pytest.raises(SystemExit, match="no x86_64 APK"):
            launcher_mod._publish_apks(None, _TARGET, client=self._client(lambda r: httpx.Response(201)))


class TestBuildChannel:
    def test_stamp_build_channel_writes_target(self, tmp_path, monkeypatch):
        src = tmp_path / "renar_frontend"
        src.mkdir()
        monkeypatch.setattr(launcher_mod, "__file__", str(src / "launcher.py"))
        launcher_mod._stamp_build_channel("apk")
        assert (src / "_build_channel.py").read_text(encoding="utf-8") == 'channel = "apk"\n'
        launcher_mod._stamp_build_channel("aab")
        assert (src / "_build_channel.py").read_text(encoding="utf-8") == 'channel = "aab"\n'

    def test_build_channel_defaults_to_source(self, monkeypatch):
        from renar_frontend import api_client

        monkeypatch.delitem(sys.modules, "_build_channel", raising=False)
        monkeypatch.setattr(sys, "path", [p for p in sys.path if not Path(p, "_build_channel.py").exists()])
        assert api_client.build_channel() == "source"

    def test_build_channel_reads_stamp(self, tmp_path, monkeypatch):
        from renar_frontend import api_client

        (tmp_path / "_build_channel.py").write_text('channel = "apk"\n', encoding="utf-8")
        monkeypatch.delitem(sys.modules, "_build_channel", raising=False)
        monkeypatch.syspath_prepend(str(tmp_path))
        assert api_client.build_channel() == "apk"
        sys.modules.pop("_build_channel", None)


class TestNothingFailsSilently:
    def test_the_bot_token_never_reaches_the_console(self, monkeypatch):
        # httpx logged the whole request URL, which carries it
        httpx_log = logging.getLogger("httpx")
        monkeypatch.setattr(httpx_log, "level", logging.INFO)
        TestBuild()._run_build_mocked(monkeypatch, argv=["build", "apk"])
        assert httpx_log.level == logging.WARNING

    def test_the_telegram_note_is_text_not_markup(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        apk = tmp_path / "build" / "apk" / "app-arm64-v8a-release.apk"
        apk.parent.mkdir(parents=True)
        apk.write_bytes(b"apk")
        keyring = MagicMock()
        keyring.get_password.return_value = "x"
        with (
            patch.dict("sys.modules", {"keyring": keyring}),
            patch("httpx.post", return_value=MagicMock(status_code=200)) as post,
        ):
            launcher_mod._send_apk_to_telegram("a < b & c")
        assert "a &lt; b &amp; c" in post.call_args.kwargs["data"]["caption"]

    @pytest.mark.parametrize("error", [OSError("gone"), subprocess.TimeoutExpired("tasklist", 10)])
    def test_a_process_listing_that_fails_never_stops_the_app(self, caplog, error):
        with (
            patch.object(launcher_mod.platform, "system", return_value="Windows"),
            patch.object(launcher_mod.subprocess, "run", side_effect=error),
        ):
            launcher_mod._kill_stale_dev_processes()
        assert "leftover dev processes" in caplog.text

    def test_a_generated_file_that_cannot_be_read_stops_the_build(self, tmp_path):
        with pytest.raises(SystemExit, match="can't be patched"):
            launcher_mod._read_generated(tmp_path)  # a folder

    def test_a_changed_startup_template_is_logged(self, tmp_path, monkeypatch, caplog):
        monkeypatch.chdir(tmp_path)
        main_dart = tmp_path / "build" / "flutter" / "lib" / "main.dart"
        main_dart.parent.mkdir(parents=True)
        main_dart.write_text("void main() {}", encoding="utf-8")
        assert launcher_mod._patch_startup_screen() is False
        assert "Flet's template changed" in caplog.text

    def test_a_manifest_without_the_application_line_is_logged(self, tmp_path, monkeypatch, caplog):
        monkeypatch.chdir(tmp_path)
        manifest = tmp_path / "build/flutter/android/app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("<manifest/>", encoding="utf-8")
        assert launcher_mod._patch_android_manifest() is False
        assert "no <application> line" in caplog.text

    def test_an_unpatched_loading_screen_is_logged(self, tmp_path, caplog):
        for package in (None, tmp_path):
            caplog.clear()
            with patch.object(launcher_mod, "_resolve_flet_package_dir", return_value=package):
                assert launcher_mod._patch_loading_page() is False
            assert "Flet's own loading screen" in caplog.text


class TestPublishWhatWasBuilt:
    def _credentials(self, monkeypatch, *args):
        for name, value in _SIGNING_ENV.items():
            monkeypatch.setenv(name, value)
        return launcher_mod._publish_credentials("apk", ["apk", "--split-per-abi", *args])

    def test_some_architectures_only_are_refused(self, monkeypatch):
        # the others' APKs, left by an earlier build, went up as this version
        with pytest.raises(SystemExit, match="leave out --arch"):
            self._credentials(monkeypatch, "--arch", "arm64-v8a")

    def test_an_unknown_version_is_refused(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit, match="no readable version"):
            self._credentials(monkeypatch)
