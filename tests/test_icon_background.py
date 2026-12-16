#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:35:39.191703
Revised: 2026/12/14 01:35:39.191703

The default launcher icon's adaptive background is one value: the dark splash colour, which is the dark theme's
background (Gruvbox bg0). The comment in pyproject.toml says so; this keeps it true."""

import tomllib
from pathlib import Path

from renar_frontend.branding.themes import GRUVBOX

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_the_adaptive_icon_background_is_the_dark_splash_colour_and_the_dark_theme_background():
    flet = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["flet"]
    icon_background = flet["flutter"]["pubspec"]["flutter_launcher_icons"]["adaptive_icon_background"]
    dark_splash = flet["splash"]["dark_color"]
    assert icon_background == dark_splash == GRUVBOX["bg0"]
