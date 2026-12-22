#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 07:47:06.724913
Revised: 2026/12/22 15:14:04.718911

Tests for the native side of the Android system splash (TODO 60): the generated resources (styles, icons and the
shrinker's keep list) kept in step with THEMES, and the agreement between the Python, Dart and Kotlin sides of the
flet_splash_theme extension and the fixed colours of pyproject.toml. The mapping and the call sites are in
test_system_splash.py.
"""

import fnmatch
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from branding.system_splash import (
    FOLLOW_OS_STYLE,
    android_keep_xml,
    android_night_styles_xml,
    android_styles_xml,
    builtin_palette,
    builtin_style_name,
)
from branding.themes import GRUVBOX, GRUVBOX_LIGHT

ROOT = Path(__file__).resolve().parent.parent
EXTENSION = ROOT / "flutter_packages" / "flet_splash_theme"
EXTENSION_SRC = EXTENSION / "src" / "flutter" / "flet_splash_theme"
RES = EXTENSION_SRC / "android" / "src" / "main" / "res"
STYLES_XML = RES / "values" / "renar_splash_themes.xml"
NIGHT_STYLES_XML = RES / "values-night" / "renar_splash_themes.xml"
KOTLIN = EXTENSION_SRC / "android" / "src" / "main" / "kotlin" / "com" / "breren" / "flet_splash_theme"
DART = EXTENSION_SRC / "lib" / "src"
DENSITIES = ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
TOOLS_NS = "http://schemas.android.com/tools"


# ---------- the resources ----------


class TestGeneratedResources:
    def test_the_checked_in_styles_are_generated_from_themes(self):
        assert STYLES_XML.read_text(encoding="utf-8") == android_styles_xml(), (
            "renar_splash_themes.xml is out of date: run `uv run python branding-tools/gen_splash_theme_android.py`"
        )

    def test_the_checked_in_night_styles_are_generated_from_themes(self):
        assert NIGHT_STYLES_XML.read_text(encoding="utf-8") == android_night_styles_xml(), (
            "values-night/renar_splash_themes.xml is out of date: run `uv run python branding-tools/"
            "gen_splash_theme_android.py`"
        )

    @pytest.mark.parametrize(
        ("path", "background", "icon"),
        [
            (STYLES_XML, "#fbf1c7", "renar_splash_icon_light"),
            (NIGHT_STYLES_XML, "#282828", "renar_splash_icon_dark"),
        ],
    )
    def test_the_follow_os_style_is_gruvbox_light_by_day_and_gruvbox_by_night(self, path, background, icon):
        """Android picks values-night/ itself while the OS is dark, so the splash never shows the last run's look."""
        styles = {s.get("name"): s for s in ET.parse(path).getroot().iter("style")}
        items = {item.get("name"): item.text for item in styles[FOLLOW_OS_STYLE].iter("item")}
        assert items["android:windowSplashScreenBackground"] == background
        assert items["android:windowBackground"] == background
        assert items["android:windowSplashScreenAnimatedIcon"] == f"@drawable/{icon}"

    def test_the_night_file_holds_only_the_follow_os_style(self):
        """A built-in theme's splash is by the theme's brightness, not the OS's: none may have a night version."""
        assert [s.get("name") for s in ET.parse(NIGHT_STYLES_XML).getroot().iter("style")] == [FOLLOW_OS_STYLE]

    def test_each_builtin_style_paints_its_background_with_its_icon(self):
        styles = {s.get("name"): s for s in ET.parse(STYLES_XML).getroot().iter("style")}
        palette = builtin_palette()
        assert set(styles) == {builtin_style_name(key) for key in palette} | {FOLLOW_OS_STYLE}
        for key, (background, light) in palette.items():
            style = styles[builtin_style_name(key)]
            items = {item.get("name"): item.text for item in style.iter("item")}
            assert items["android:windowSplashScreenBackground"] == background
            want_icon = "renar_splash_icon_light" if light else "renar_splash_icon_dark"
            assert items["android:windowSplashScreenAnimatedIcon"] == f"@drawable/{want_icon}"
            assert style.get("parent").endswith("Light.NoTitleBar" if light else "Black.NoTitleBar")

    def test_each_builtin_style_paints_the_window_and_status_bar_with_its_theme(self):
        # TODO 60 (b): the window and the status bar take the theme's page colour, with the icons dark on a light theme
        # and pale on a dark one, and the contrast check off so the bar keeps the page's colour.
        styles = {s.get("name"): s for s in ET.parse(STYLES_XML).getroot().iter("style")}
        for key, (background, light) in builtin_palette().items():
            items = {item.get("name"): item.text for item in styles[builtin_style_name(key)].iter("item")}
            assert items["android:windowBackground"] == background, key
            assert items["android:statusBarColor"] == background, key
            assert items["android:windowLightStatusBar"] == ("true" if light else "false"), key
            assert items["android:enforceStatusBarContrast"] == "false", key

    @pytest.mark.parametrize("density", DENSITIES)
    @pytest.mark.parametrize("kind", ["light", "dark"])
    def test_the_icon_of_each_kind_exists_in_every_density(self, density, kind):
        icon = RES / f"drawable-{density}" / f"renar_splash_icon_{kind}.png"
        assert icon.read_bytes()[:8] == PNG_SIGNATURE

    def test_the_checked_in_keep_file_is_generated_and_keeps_every_splash_resource(self):
        keep = RES / "raw" / "keep.xml"
        assert keep.read_text(encoding="utf-8") == android_keep_xml(), (
            "raw/keep.xml is out of date: run `uv run python branding-tools/gen_splash_theme_android.py`"
        )
        patterns = ET.parse(keep).getroot().get(f"{{{TOOLS_NS}}}keep").split(",")
        names = [f"@style/{builtin_style_name(key)}" for key in builtin_palette()]
        names += ["@drawable/renar_splash_icon_light", "@drawable/renar_splash_icon_dark"]
        for name in names:
            assert any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns), f"{name} would be shrunk away"


# ---------- the extension and its fixed colours ----------


class TestExtensionWiring:
    def test_the_native_channel_and_method_names_agree(self):
        kotlin = (KOTLIN / "FletSplashThemePlugin.kt").read_text(encoding="utf-8")
        dart = (DART / "splash_theme.dart").read_text(encoding="utf-8")
        assert 'CHANNEL = "com.breren.flet_splash_theme"' in kotlin
        assert 'MethodChannel("com.breren.flet_splash_theme")' in dart
        assert '"setSplashStyle"' in kotlin and '"setSplashStyle"' in dart
        assert "Build.VERSION_CODES.TIRAMISU" in kotlin

    def test_the_python_method_is_the_one_dart_serves(self):
        dart = (DART / "splash_theme.dart").read_text(encoding="utf-8")
        python = (EXTENSION / "src" / "flet_splash_theme" / "splash_theme.py").read_text(encoding="utf-8")
        extension = (DART / "extension.dart").read_text(encoding="utf-8")
        assert '@control("SplashTheme")' in python and 'case "SplashTheme":' in extension
        assert '_invoke_method("set_style"' in python and 'case "set_style":' in dart

    def test_the_extension_is_registered_like_the_others(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        assert "flet-splash-theme" in pyproject["project"]["dependencies"]
        assert pyproject["tool"]["flet"]["dev_packages"]["flet-splash-theme"] == "flutter_packages/flet_splash_theme"
        assert pyproject["tool"]["uv"]["sources"]["flet-splash-theme"]["editable"] is False

    def test_the_fixed_splash_colours_are_the_gruvbox_pages(self):
        splash = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["flet"]["splash"]
        assert splash["color"] == GRUVBOX_LIGHT["bg0"] == "#fbf1c7"
        assert splash["dark_color"] == GRUVBOX["bg0"] == "#282828"


def test_the_plugin_paints_the_window_from_the_style_it_names():
    # TODO 60 (b): the window background and the status bar come from the style the splash names, so the bar matches
    # the theme (paintWindow in FletSplashThemePlugin.kt).
    text = (KOTLIN / "FletSplashThemePlugin.kt").read_text(encoding="utf-8")
    assert "paintWindow(current, styleId)" in text
    for attr in ("windowBackground", "statusBarColor", "windowLightStatusBar", "enforceStatusBarContrast"):
        assert f"android.R.attr.{attr}" in text, attr


def test_the_plugin_sets_the_status_icons_the_way_flutter_does():
    """The platform's own setSystemBarsAppearance outranks Flutter's helper for good: with it, the barcode camera kept
    dark icons over a dark picture in a light theme."""
    text = (KOTLIN / "FletSplashThemePlugin.kt").read_text(encoding="utf-8")
    assert "WindowInsetsControllerCompat(current.window, current.window.decorView).isAppearanceLightStatusBars" in text
    assert ".setSystemBarsAppearance(" not in text
