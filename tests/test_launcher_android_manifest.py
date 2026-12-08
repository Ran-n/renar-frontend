#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/20 22:34:16.312750
Revised: 2026/12/08 19:13:41.260925

Tests for launcher.py's _patch_android_manifest(): built copies talk https
only, so the cleartext permission earlier builds added to the reused
generated manifest is removed, and never added again.
"""

from pathlib import Path

import pytest

from renar_frontend.launcher import _patch_android_manifest, _patch_install_permission

_MANIFEST_TEMPLATE = """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:label="Renar"
        android:name="${applicationName}"
        android:icon="@mipmap/ic_launcher">
        <activity android:name=".MainActivity" />
    </application>
</manifest>
"""


@pytest.fixture
def manifest_path(tmp_path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "build" / "flutter" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    path.parent.mkdir(parents=True)
    return path


_PATCHED_BY_AN_OLDER_BUILD = _MANIFEST_TEMPLATE.replace(
    "<application\n", '<application\n        android:usesCleartextTraffic="true"\n', 1
)


def test_removes_the_cleartext_permission_an_older_build_added(manifest_path):
    manifest_path.write_text(_PATCHED_BY_AN_OLDER_BUILD, encoding="utf-8")

    assert _patch_android_manifest() is True

    assert manifest_path.read_text(encoding="utf-8") == _MANIFEST_TEMPLATE


def test_a_manifest_without_it_is_left_alone(manifest_path):
    manifest_path.write_text(_MANIFEST_TEMPLATE, encoding="utf-8")

    assert _patch_android_manifest() is False
    assert manifest_path.read_text(encoding="utf-8") == _MANIFEST_TEMPLATE


def test_removing_twice_changes_nothing_the_second_time(manifest_path):
    manifest_path.write_text(_PATCHED_BY_AN_OLDER_BUILD, encoding="utf-8")
    assert _patch_android_manifest() is True
    assert _patch_android_manifest() is False


def test_noop_when_manifest_does_not_exist(manifest_path):
    # a fresh checkout before the first `flet build` has generated anything under build/flutter
    assert _patch_android_manifest() is False


# --- _patch_install_permission: REQUEST_INSTALL_PACKAGES stays off Play builds ---

_REMOVAL_LINE = 'android:name="android.permission.REQUEST_INSTALL_PACKAGES" tools:node="remove"'


def test_aab_manifest_gets_permission_removal_once(manifest_path):
    manifest_path.write_text(_MANIFEST_TEMPLATE, encoding="utf-8")
    assert _patch_install_permission("aab") is True
    text = manifest_path.read_text(encoding="utf-8")
    assert text.count(_REMOVAL_LINE) == 1
    assert text.count('xmlns:tools="http://schemas.android.com/tools"') == 1
    assert _patch_install_permission("aab") is False  # idempotent
    assert manifest_path.read_text(encoding="utf-8").count(_REMOVAL_LINE) == 1


def test_apk_manifest_never_gets_permission_removal(manifest_path):
    manifest_path.write_text(_MANIFEST_TEMPLATE, encoding="utf-8")
    assert _patch_install_permission("apk") is False
    assert _REMOVAL_LINE not in manifest_path.read_text(encoding="utf-8")


def test_apk_build_after_aab_restores_permission(manifest_path):
    manifest_path.write_text(_MANIFEST_TEMPLATE, encoding="utf-8")
    _patch_install_permission("aab")
    assert _patch_install_permission("apk") is True
    assert _REMOVAL_LINE not in manifest_path.read_text(encoding="utf-8")


def test_install_permission_noop_without_manifest(manifest_path):
    assert _patch_install_permission("aab") is False
