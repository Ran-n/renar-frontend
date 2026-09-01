#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.148048
Revised: 2026/08/24 12:40:02.148048

Tests for launcher.py's _patch_android_signing_config(): wires a release
upload-key signing config into flet's generated build.gradle.kts, read from
RENAR_ANDROID_* env vars rather than a checked-in key.properties file (see
docs/design-decisions.md's "Android release signing reads the upload
keystore from env vars" entry) — a no-op (debug-signed build) unless all
four env vars are set.
"""

from pathlib import Path

import pytest

from renar_frontend.launcher import _patch_android_signing_config

_ENV_VARS = {
    "RENAR_ANDROID_KEYSTORE_PATH": "/keys/upload.jks",
    "RENAR_ANDROID_KEYSTORE_PASSWORD": "storepass",
    "RENAR_ANDROID_KEY_ALIAS": "upload",
    "RENAR_ANDROID_KEY_PASSWORD": "keypass",
}

# Trimmed but structurally faithful copy of flet's real generated
# build.gradle.kts (captured from an actual `flet build appbundle` run) —
# the two `// flet: android_signing` marker comments are the real extension
# point flet ships, not scraped/guessed formatting.
_GRADLE_TEMPLATE = (
    "android {\n"
    '    namespace = "com.breren.renar_frontend"\n'
    "\n"
    "    defaultConfig {\n"
    '        applicationId = "com.breren.renar_frontend"\n'
    "// flet: split_per_abi \n"
    "    }\n"
    "\n"
    "// flet: android_signing \n"
    "\n"
    "    buildTypes {\n"
    "        release {\n"
    "// flet: android_signing \n"
    '            signingConfig = signingConfigs.getByName("debug")\n'
    "// flet: end of android_signing \n"
    "        }\n"
    "    }\n"
    "}\n"
)


@pytest.fixture
def gradle_path(tmp_path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "build" / "flutter" / "android" / "app" / "build.gradle.kts"
    path.parent.mkdir(parents=True)
    return path


def test_noop_when_no_env_vars_set(gradle_path, monkeypatch):
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    gradle_path.write_text(_GRADLE_TEMPLATE, encoding="utf-8")

    assert _patch_android_signing_config() is False
    assert gradle_path.read_text(encoding="utf-8") == _GRADLE_TEMPLATE


def test_noop_when_only_some_env_vars_set(gradle_path, monkeypatch):
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RENAR_ANDROID_KEYSTORE_PATH", "/keys/upload.jks")
    monkeypatch.setenv("RENAR_ANDROID_KEYSTORE_PASSWORD", "storepass")
    gradle_path.write_text(_GRADLE_TEMPLATE, encoding="utf-8")

    assert _patch_android_signing_config() is False


def test_patches_gradle_file_when_all_env_vars_set(gradle_path, monkeypatch):
    for name, value in _ENV_VARS.items():
        monkeypatch.setenv(name, value)
    gradle_path.write_text(_GRADLE_TEMPLATE, encoding="utf-8")

    assert _patch_android_signing_config() is True

    text = gradle_path.read_text(encoding="utf-8")
    assert 'signingConfigs.getByName("release")' in text
    assert 'signingConfig = signingConfigs.getByName("debug")' not in text
    assert 'System.getenv("RENAR_ANDROID_KEYSTORE_PATH")?.let { file(it) }' in text
    assert 'storePassword = System.getenv("RENAR_ANDROID_KEYSTORE_PASSWORD")' in text
    assert 'keyAlias = System.getenv("RENAR_ANDROID_KEY_ALIAS")' in text
    assert 'keyPassword = System.getenv("RENAR_ANDROID_KEY_PASSWORD")' in text
    # never a literal secret value written to disk — only the getenv() calls
    for value in _ENV_VARS.values():
        assert value not in text


def test_idempotent_on_already_patched_file(gradle_path, monkeypatch):
    for name, value in _ENV_VARS.items():
        monkeypatch.setenv(name, value)
    gradle_path.write_text(_GRADLE_TEMPLATE, encoding="utf-8")

    assert _patch_android_signing_config() is True
    patched_once = gradle_path.read_text(encoding="utf-8")

    assert _patch_android_signing_config() is False
    assert gradle_path.read_text(encoding="utf-8") == patched_once


def test_noop_when_gradle_file_does_not_exist(gradle_path, monkeypatch):
    for name, value in _ENV_VARS.items():
        monkeypatch.setenv(name, value)
    # gradle_path's parent dirs exist (the fixture creates them) but the
    # file itself was never written — matches a fresh checkout before the
    # first-ever `flet build` has generated anything under build/flutter.
    assert _patch_android_signing_config() is False


def test_noop_when_signing_marker_not_found(gradle_path, monkeypatch):
    # Defensive path: all env vars set, file exists, not already patched, but
    # neither the "// flet: android_signing \n" block marker nor the
    # getByName("debug") marker is present (e.g. a future flet template that
    # dropped those extension points). Both replace() calls are no-ops so
    # patched == text and False is returned without writing.
    for name, value in _ENV_VARS.items():
        monkeypatch.setenv(name, value)
    gradle_path.write_text(
        "android {\n    buildTypes { release { /* no signing here */ } }\n}\n",
        encoding="utf-8",
    )
    assert _patch_android_signing_config() is False
