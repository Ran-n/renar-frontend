#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.148048
Revised: 2026/11/25 09:21:24.457569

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
    '    namespace = "app.renar"\n'
    "\n"
    "    defaultConfig {\n"
    '        applicationId = "app.renar"\n'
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

    assert _patch_android_signing_config("apk") is False
    assert gradle_path.read_text(encoding="utf-8") == _GRADLE_TEMPLATE


def test_noop_when_only_some_env_vars_set(gradle_path, monkeypatch):
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RENAR_ANDROID_KEYSTORE_PATH", "/keys/upload.jks")
    monkeypatch.setenv("RENAR_ANDROID_KEYSTORE_PASSWORD", "storepass")
    gradle_path.write_text(_GRADLE_TEMPLATE, encoding="utf-8")

    assert _patch_android_signing_config("apk") is False


def test_patches_gradle_file_when_all_env_vars_set(gradle_path, monkeypatch):
    for name, value in _ENV_VARS.items():
        monkeypatch.setenv(name, value)
    gradle_path.write_text(_GRADLE_TEMPLATE, encoding="utf-8")

    assert _patch_android_signing_config("apk") is True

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

    assert _patch_android_signing_config("apk") is True
    patched_once = gradle_path.read_text(encoding="utf-8")

    assert _patch_android_signing_config("apk") is False
    assert gradle_path.read_text(encoding="utf-8") == patched_once


@pytest.fixture
def signing_env(monkeypatch):
    for name, value in _ENV_VARS.items():
        monkeypatch.setenv(name, value)


def test_some_env_vars_set_warns_that_the_build_is_debug_signed(gradle_path, monkeypatch, caplog):
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RENAR_ANDROID_KEY_ALIAS", "upload")
    assert _patch_android_signing_config("aab") is False
    assert "debug-signed: RENAR_ANDROID_KEYSTORE_PATH" in caplog.text
    assert "RENAR_ANDROID_KEY_ALIAS" not in caplog.text


def test_another_platform_has_nothing_to_sign(gradle_path, signing_env):
    assert _patch_android_signing_config("windows") is False


def test_a_missing_gradle_file_stops_an_android_build(gradle_path, signing_env):
    # after `flet build apk` it always exists; without it nothing was signed
    with pytest.raises(SystemExit, match="debug-signed"):
        _patch_android_signing_config("apk")


@pytest.mark.parametrize("lost", ["// flet: android_signing \n", 'signingConfigs.getByName("debug")'])
def test_a_template_without_the_markers_stops_the_build(gradle_path, signing_env, lost):
    # it went on and shipped a debug-signed package, which no installed app
    # accepts as an update
    gradle_path.write_text(_GRADLE_TEMPLATE.replace(lost, ""), encoding="utf-8")
    with pytest.raises(SystemExit, match="debug-signed"):
        _patch_android_signing_config("aab")
