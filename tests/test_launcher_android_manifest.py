#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/20 22:34:16.312750
Revised: 2026/11/09 23:36:48.327583

Tests for launcher.py's _patch_android_manifest(): the automated fix for a
gap that used to be a manual, silently-lost edit (see the function's own
docstring and docs/design-decisions.md's "Android APK manifest is
hand-patched..." entry) — the register screen's Turnstile widget needs
android:usesCleartextTraffic="true" to load its http:// page at all, since
Android blocks cleartext WebView traffic by default since API 28.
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


def test_patches_unpatched_manifest(manifest_path):
    manifest_path.write_text(_MANIFEST_TEMPLATE, encoding="utf-8")

    assert _patch_android_manifest() is True

    text = manifest_path.read_text(encoding="utf-8")
    assert 'android:usesCleartextTraffic="true"' in text
    # inserted as the first attribute of <application>, not appended after
    # the closing >, which would be invalid XML
    assert '<application\n        android:usesCleartextTraffic="true"\n        android:label="Renar"' in text


def test_idempotent_on_already_patched_manifest(manifest_path):
    manifest_path.write_text(_MANIFEST_TEMPLATE, encoding="utf-8")
    assert _patch_android_manifest() is True

    patched_once = manifest_path.read_text(encoding="utf-8")
    assert _patch_android_manifest() is False
    assert manifest_path.read_text(encoding="utf-8") == patched_once


def test_noop_when_manifest_does_not_exist(manifest_path):
    # manifest_path's parent dirs exist (the fixture creates them) but the
    # file itself was never written — matches a fresh checkout before the
    # first-ever `flet build` has generated anything under build/flutter.
    assert _patch_android_manifest() is False


def test_noop_when_application_tag_lacks_trailing_newline(manifest_path):
    # Defensive path: file exists, no usesCleartextTraffic yet, but the
    # literal "<application\n" pattern is absent (e.g. a single-line tag
    # "<application android:label=...>"). The replace call leaves `patched`
    # equal to `text`, so False is returned without writing.
    manifest_path.write_text(
        '<manifest><application android:label="Renar"></application></manifest>',
        encoding="utf-8",
    )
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
