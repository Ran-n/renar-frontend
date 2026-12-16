#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:23:49.861733
Revised: 2026/12/09 23:24:21.647588

launcher.py's license stamping, for real: the build writes the notices and the app license to the stamps the packaged
app reads, a build with a pubspec.lock stamps the Flutter list too, and a package without license text stops the build.
The Flutter tools are replaced; the Python notices are read from this environment, as a build reads them.
"""

from unittest.mock import patch

import pytest

import licenses
import renar_frontend.launcher as launcher_mod
from license_data import MissingLicenseError, Notice, licenses_from_json


@pytest.fixture
def stamps(tmp_path, monkeypatch):
    """Point both stamps at the test's own folder, so nothing in the checkout is written."""
    full = tmp_path / "_licenses.json"
    app = tmp_path / "_app_license.json"
    monkeypatch.setattr(launcher_mod, "_LICENSES_STAMP", full)
    monkeypatch.setattr(launcher_mod, "_APP_LICENSE_STAMP", app)
    return full, app


def test_a_clean_build_writes_the_notices_and_the_app_license(tmp_path, stamps):
    full, app = stamps
    relicensed = launcher_mod._stamp_licenses(tmp_path / "build" / "flutter")  # no pubspec.lock yet
    assert relicensed is False
    parsed = licenses_from_json(full.read_text(encoding="utf-8"))
    assert parsed.app.name == "PayBack License (PBL)"
    assert parsed.flutter == []
    assert {notice.name for notice in parsed.python} >= {"httpx"}
    assert all(notice.text.strip() for notice in parsed.python)


def test_the_app_license_is_stamped_on_its_own_and_read_without_the_notices(tmp_path, stamps):
    full, app = stamps
    launcher_mod._stamp_licenses(tmp_path / "build" / "flutter")
    parsed = licenses_from_json(full.read_text(encoding="utf-8"))
    full.unlink()  # the app's own stamp is enough for the About title
    assert app.is_file()
    assert licenses.load_app_license(app) == parsed.app


def test_a_pubspec_lock_adds_the_flutter_list_to_the_stamp(tmp_path, stamps):
    full, _app = stamps
    build_dir = tmp_path / "build" / "flutter"
    build_dir.mkdir(parents=True)
    (build_dir / "pubspec.lock").write_text("packages: {}\n", encoding="utf-8")
    flutter_notice = Notice("bee", "1.0.0", "MIT", "MIT text of the bee package")
    with (
        patch.object(licenses, "flutter_licenses", return_value=[flutter_notice]) as read_lock,
        patch.object(licenses, "default_pub_cache", return_value=tmp_path / "cache"),
        patch.object(licenses, "flutter_sdk_root", return_value=tmp_path / "sdk"),
    ):
        relicensed = launcher_mod._stamp_licenses(build_dir)
    assert relicensed is True
    read_lock.assert_called_once()
    assert read_lock.call_args.args[0] == build_dir / "pubspec.lock"
    assert licenses_from_json(full.read_text(encoding="utf-8")).flutter == [flutter_notice]


def test_a_package_without_license_text_stops_the_build_before_it_starts(tmp_path, stamps):
    full, app = stamps
    with (
        patch.object(licenses, "collect_licenses", side_effect=MissingLicenseError("odd-package has no license text")),
        pytest.raises(SystemExit, match="release build stopped: odd-package has no license text"),
    ):
        launcher_mod._stamp_licenses(tmp_path / "build" / "flutter")
    assert not full.exists()
    assert not app.exists()


def test_no_lock_is_never_stale(tmp_path):
    assert launcher_mod._stale_flutter_lock(tmp_path / "build" / "flutter") is False


def test_a_lock_naming_packages_the_cache_lacks_is_stale_and_says_so(tmp_path, caplog):
    build_dir = tmp_path / "build" / "flutter"
    build_dir.mkdir(parents=True)
    lock = (
        "packages:\n  picker:\n    description:\n      url: https://pub.dev\n    source: hosted\n    version: 2.1.6\n"
    )
    (build_dir / "pubspec.lock").write_text(lock, encoding="utf-8")
    with patch.object(licenses, "default_pub_cache", return_value=tmp_path / "cache"), caplog.at_level("INFO"):
        assert launcher_mod._stale_flutter_lock(build_dir) is True
    assert "picker 2.1.6" in caplog.text
