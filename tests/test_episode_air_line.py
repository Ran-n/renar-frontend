#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>

The unaired line's yellow (episode_air_line.py). Over a still it sits on the scrimmed image, so it must reach 4.5:1 on
the scrim whatever the theme is; with no still it keeps the app-surface colour the theme gives text.
"""

from types import SimpleNamespace

import flet as ft

from branding import name_color_on
from branding.name_contrast import NAME_CONTRAST, SCRIM_BACKDROP, contrast_ratio, named_hex
from branding.text_colors import text_accent
from branding.themes import accents
from views.title.episode_air_line import air_date_banner, unaired_colour

FUTURE = "2999-01-01"


class _Page:
    """A real class: the branding helpers keep per-page state in a WeakKeyDictionary."""

    def __init__(self, mode: ft.ThemeMode):
        self.theme_mode = mode
        self.platform_brightness = ft.Brightness.LIGHT
        self._renar_lang = "en"


def _light() -> _Page:
    return _Page(ft.ThemeMode.LIGHT)


def test_on_a_still_the_yellow_is_read_against_the_scrim_on_a_light_theme():
    page = _light()
    colour = unaired_colour(page, on_still=True)
    assert colour == name_color_on(page, named_hex(accents(page)["yellow"]), on_image=True)
    assert contrast_ratio(colour, SCRIM_BACKDROP) >= NAME_CONTRAST


def test_without_a_still_the_yellow_is_the_app_surface_text_colour():
    page = _light()
    assert unaired_colour(page, on_still=False) == text_accent(page, "yellow")


def test_the_still_colour_is_not_the_surface_colour_on_a_light_theme():
    page = _light()
    assert unaired_colour(page, on_still=True) != text_accent(page, "yellow")


def test_the_banner_takes_the_on_image_colour_when_a_still_is_shown():
    page = _light()
    screen = SimpleNamespace(page=page)
    text, _ = air_date_banner(screen, {"air_date": FUTURE}, "https://example.invalid/still.jpg")
    assert isinstance(text, ft.Text)
    assert text.color == unaired_colour(page, on_still=True)


def test_the_banner_without_a_still_keeps_the_surface_colour():
    page = _light()
    text, _ = air_date_banner(SimpleNamespace(page=page), {"air_date": FUTURE}, None)
    assert text.color == unaired_colour(page, on_still=False)
