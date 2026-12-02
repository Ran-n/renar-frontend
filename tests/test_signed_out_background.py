#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.972235
Revised: 2026/11/29 22:29:47.972235

Signed-out screens on the Gruvbox look: the surface they are painted with follows the
brightness the theme actually shows, including ThemeMode.SYSTEM (which used to raise KeyError).
"""

from types import SimpleNamespace
from unittest.mock import patch

import flet as ft
import pytest

from branding import themes
from views.profile import about_rows

LIGHT_SURFACE = "#fff8f4"
DARK_SURFACE = "#17130b"


def _page(mode, brightness=ft.Brightness.DARK):
    return SimpleNamespace(theme_mode=mode, platform_brightness=brightness)


@pytest.fixture
def gruvbox():
    with (
        patch.object(themes, "get_custom_theme", return_value=None),
        patch.object(themes, "get_theme", return_value="gruvbox"),
    ):
        yield


def test_an_explicit_light_theme_gets_the_light_surface(gruvbox):
    assert themes.signed_out_background(_page(ft.ThemeMode.LIGHT)) == LIGHT_SURFACE


def test_an_explicit_dark_theme_gets_the_dark_surface(gruvbox):
    assert themes.signed_out_background(_page(ft.ThemeMode.DARK)) == DARK_SURFACE


def test_system_on_a_light_system_gets_the_light_surface(gruvbox):
    page = _page(ft.ThemeMode.SYSTEM, ft.Brightness.LIGHT)
    assert themes.signed_out_background(page) == LIGHT_SURFACE


def test_system_on_a_dark_system_gets_the_dark_surface(gruvbox):
    page = _page(ft.ThemeMode.SYSTEM, ft.Brightness.DARK)
    assert themes.signed_out_background(page) == DARK_SURFACE


def test_the_brightness_rule_is_the_one_the_about_rows_use():
    assert about_rows.is_light_theme is themes.is_light_theme
    assert themes.is_light_theme(_page(ft.ThemeMode.SYSTEM, ft.Brightness.LIGHT)) is True
    assert themes.is_light_theme(_page(ft.ThemeMode.SYSTEM, ft.Brightness.DARK)) is False
    assert themes.is_light_theme(_page(ft.ThemeMode.LIGHT, ft.Brightness.DARK)) is True
    assert themes.is_light_theme(_page(ft.ThemeMode.DARK, ft.Brightness.LIGHT)) is False


def test_a_theme_that_is_not_a_signed_out_look_keeps_its_background(gruvbox):
    with patch.object(themes, "get_theme", return_value="nord"):
        assert themes.signed_out_background(_page(ft.ThemeMode.SYSTEM, ft.Brightness.LIGHT)) is None
