#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:59:00.000000
Revised: 2026/12/02 22:47:35.851202

Renar's boot screen is wired from the Python side to the Dart extension: the
pyproject names the `renar` screen, the extension answers that name, and the
screen reads the keys and tables the launcher stamps. The Dart is not compiled
by these tests (no Flutter SDK here); they check the wiring as text.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "flutter_packages" / "flet_apk_installer" / "src" / "flutter" / "flet_apk_installer"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_pyproject_names_the_renar_boot_screen():
    flet = tomllib.loads(_text(ROOT / "pyproject.toml"))["tool"]["flet"]
    assert flet["boot_screen"]["name"] == "renar"


def test_the_extension_answers_the_renar_screen_name():
    text = _text(EXTENSION / "lib" / "src" / "extension.dart")
    assert (
        "Widget? createBootScreen(String name, Map<String, dynamic> options, ValueListenable<BootStatus> status)"
        in text
    )
    assert 'if (name == "renar") return RenarBootScreen(status: status);' in text


def test_the_boot_screen_reads_the_keys_and_tables_the_launcher_stamps():
    text = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    names = ("kThemeKey", "kCustomThemeKey", "kDefaultThemeName", "kBootThemes", "kLogoDarkBg", "kLogoLightBg")
    for name in (*names, "kBootFollowsOsKey", "kSignedOutLight", "kSignedOutDark"):
        assert name in text, name
    assert "import 'boot_themes.dart';" in text


def test_the_extension_declares_shared_preferences_for_the_boot_screen():
    assert "shared_preferences: any" in _text(EXTENSION / "pubspec.yaml")


def test_with_no_saved_theme_the_boot_screen_follows_the_first_screens_look():
    # A first launch has no record and is signed out, so a missing key counts as "follows the OS".
    text = _text(EXTENSION / "lib" / "src" / "boot_screen.dart")
    assert "prefs.getBool(kBootFollowsOsKey) ?? true" in text
    assert "platformDispatcher.platformBrightness" in text
