#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:49:09.240539
Revised: 2026/12/25 14:56:13.759027

The splash of each theme: one style per built-in theme, with what SplashTheme.kt looks up.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import splash


def styles(res: Path) -> dict[str, dict[str, str]]:
    root = ET.parse(res / "values" / "renar_splash_themes.xml").getroot()
    return {
        style.attrib["name"]: {item.attrib["name"]: item.text or "" for item in style} for style in root.iter("style")
    }


def test_every_theme_has_a_splash_in_its_page_colour_with_the_mark_that_reads_on_it(tmp_path: Path) -> None:
    splash.add_splash(tmp_path)
    splash.add_splash(tmp_path)  # dx doesn't always write its project again
    pages = splash.pages(splash.THEMES.read_text(encoding="utf-8"))
    made = styles(tmp_path)
    assert set(made) == {f"renar_splash_{page}" for page in pages}
    dark, light = made["renar_splash_282828"], made["renar_splash_fbf1c7"]
    assert dark["android:windowSplashScreenBackground"] == "#282828"
    assert dark["android:windowSplashScreenAnimatedIcon"] == "@drawable/renar_splash_icon_dark"
    assert light["android:windowSplashScreenAnimatedIcon"] == "@drawable/renar_splash_icon_light"
    assert light["android:windowLightStatusBar"] == "true"
    assert dark["android:windowSplashScreenBehavior"] == "icon_preferred"
    for mode in ("light", "dark"):
        assert len(list(tmp_path.glob(f"drawable-*/renar_splash_icon_{mode}.png"))) == 5


def test_a_custom_theme_s_page_has_a_splash_too() -> None:
    source = splash.THEMES.read_text(encoding="utf-8")
    pages = splash.pages(source)
    for name, light in (("PAGE_LIGHT", True), ("PAGE_DARK", False)):
        page = source.split(f'{name}: &str = "#')[1][:6]
        assert pages[page] is light


def test_a_table_of_themes_that_changed_its_shape_stops_the_build() -> None:
    with pytest.raises(SystemExit):
        splash.pages("")
    with pytest.raises(SystemExit):
        splash.pages('    BuiltIn {\n        page: "#282828",\n')
