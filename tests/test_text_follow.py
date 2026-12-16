#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 18:40:00.000000
Revised: 2026/12/11 19:35:56.458068

Text on an open screen takes the new theme's text shade when the theme switches (branding/text_follow.py). Each test
opens real flet controls on a fake page, switches the theme through the real show_theme / show_custom_theme, and checks
the Text controls in place: the same objects, their typed input intact, and the new shade.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from branding.text_colors import page_text_shade, text_accent
from branding.themes import THEMES, show_custom_theme, show_theme


class Page(SimpleNamespace):
    """Hashable SimpleNamespace so branding's WeakKeyDictionary can hold it."""

    __hash__ = object.__hash__
    web = False
    platform = None


def _page(theme: str) -> Page:
    page = Page(views=[], overlay=[], window=MagicMock())
    page.window.parent = None
    _show(page, theme)
    return page


def _show(page: Page, theme: str) -> None:
    with patch("branding.sync_logo_theme"), patch("branding.themes.cache_splash_colors"):
        show_theme(page, theme)


def _open(page: Page, *controls: ft.Control) -> None:
    page.views = [ft.View(route="/test", controls=list(controls))]


def test_text_on_the_open_screen_takes_the_new_built_in_shade():
    page = _page("gruvbox")  # dark: no text-only primary shade, so the Material token stands
    accent = ft.Text("Episode", color=text_accent(page, "yellow"))
    amber = ft.Text("Amber", color=ft.Colors.PRIMARY)
    _open(page, accent, amber)
    old_accent = accent.color

    _show(page, "gruvbox_light")

    assert accent.color == text_accent(page, "yellow")
    assert accent.color != old_accent
    assert amber.color == THEMES["gruvbox_light"]["text"]["primary"]
    assert page.views[0].controls == [accent, amber]


def test_a_custom_theme_switch_moves_the_text_too():
    page = _page("gruvbox")
    accent = ft.Text("Episode", color=text_accent(page, "yellow"))
    _open(page, accent)
    old_accent = accent.color

    with patch("branding.sync_logo_theme"), patch("branding.themes.cache_splash_colors"):
        show_custom_theme(page, {"seed_color": "#ff0000", "mode": "light", "accents": {}})

    assert accent.color == text_accent(page, "yellow")
    assert accent.color != old_accent


def test_typed_input_and_the_control_objects_survive_the_switch():
    page = _page("gruvbox_light")
    field = ft.TextField(value="half-typed title")
    error = ft.Text("Could not save", color=page_text_shade(page, "error", ft.Colors.ERROR))
    _open(page, ft.Column([field, error], scroll=ft.ScrollMode.AUTO))
    column = page.views[0].controls[0]

    _show(page, "gruvbox")

    assert page.views[0].controls[0] is column
    assert column.controls[0] is field
    assert field.value == "half-typed title"
    assert error.color == page_text_shade(page, "error", ft.Colors.ERROR)


def test_text_in_an_overlay_is_recoloured_too():
    page = _page("gruvbox")
    dialog_text = ft.Text("Sure?", color=text_accent(page, "yellow"))
    page.overlay = [ft.AlertDialog(content=dialog_text)]

    _show(page, "gruvbox_light")

    assert dialog_text.color == text_accent(page, "yellow")


def test_fills_icons_and_unrelated_colours_are_left_alone():
    page = _page("gruvbox")
    icon = ft.Icon(ft.Icons.STAR, color=ft.Colors.PRIMARY)
    fill_text = ft.Text("Plain", color="#123456")
    _open(page, icon, fill_text)

    _show(page, "gruvbox_light")

    assert icon.color == ft.Colors.PRIMARY
    assert fill_text.color == "#123456"


def test_a_switch_between_themes_with_the_same_shades_changes_nothing():
    page = _page("gruvbox_light")
    accent = ft.Text("Episode", color=text_accent(page, "yellow"))
    _open(page, accent)
    old_accent = accent.color

    _show(page, "gruvbox_light")

    assert accent.color == old_accent
