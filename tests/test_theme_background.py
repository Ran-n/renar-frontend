#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.972235
Revised: 2026/12/20 13:13:33.127605

Every screen paints the active theme's own background (item 60): the palette's `bgcolor`, or the splash fallback of
the brightness actually shown for a theme without one, including ThemeMode.SYSTEM. Every view in the views package is
built through themed_view, so a cold start keeps one background from the boot screen to the first screen.
"""

import re
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft
import pytest

from branding import themes
from views.profile import about_rows

_VIEWS = Path(__file__).resolve().parents[1] / "src" / "renar_frontend" / "views"


def _page(mode, brightness=ft.Brightness.DARK, *, theme="gruvbox", custom=None):
    return SimpleNamespace(
        theme_mode=mode, platform_brightness=brightness, _renar_theme=theme, _renar_custom_theme=custom
    )


@pytest.mark.parametrize("name", list(themes.THEMES))
def test_every_built_in_theme_paints_its_own_background(name):
    spec = themes.THEMES[name]
    page = _page(spec["mode"], theme=name)
    fallback = themes.SPLASH_BG_LIGHT if spec["mode"] == ft.ThemeMode.LIGHT else themes.SPLASH_BG_DARK
    assert themes.theme_background(page) == (spec["bgcolor"] or fallback)


def test_gruvbox_soft_paints_its_palette_bg0_not_the_tonal_surface():
    assert themes.theme_background(_page(ft.ThemeMode.DARK)) == themes.THEMES["gruvbox"]["bgcolor"] == "#282828"


def test_a_light_custom_theme_paints_the_light_fallback():
    page = _page(ft.ThemeMode.LIGHT, theme=None, custom={"mode": "light", "seed_color": "#112233"})
    assert themes.theme_background(page) == themes.SPLASH_BG_LIGHT


def test_a_dark_custom_theme_paints_the_dark_fallback():
    page = _page(ft.ThemeMode.DARK, theme=None, custom={"mode": "dark", "seed_color": "#112233"})
    assert themes.theme_background(page) == themes.SPLASH_BG_DARK


def test_a_seed_only_theme_following_a_light_system_paints_the_light_fallback():
    page = _page(ft.ThemeMode.SYSTEM, ft.Brightness.LIGHT, theme="midnight")
    assert themes.theme_background(page) == themes.SPLASH_BG_LIGHT


def test_an_unknown_theme_name_paints_the_default_theme():
    assert themes.theme_background(_page(ft.ThemeMode.DARK, theme="gone")) == themes.THEMES["gruvbox"]["bgcolor"]


def test_the_brightness_rule_is_the_one_the_about_rows_use():
    assert about_rows.is_light_theme is themes.is_light_theme
    assert themes.is_light_theme(_page(ft.ThemeMode.SYSTEM, ft.Brightness.LIGHT)) is True
    assert themes.is_light_theme(_page(ft.ThemeMode.SYSTEM, ft.Brightness.DARK)) is False
    assert themes.is_light_theme(_page(ft.ThemeMode.LIGHT, ft.Brightness.DARK)) is True
    assert themes.is_light_theme(_page(ft.ThemeMode.DARK, ft.Brightness.LIGHT)) is False


def test_a_themed_view_follows_a_switch_to_a_custom_theme():
    page = _page(ft.ThemeMode.DARK)
    with patch("branding.follow_theme") as follow:
        view = themes.themed_view(page, route="/home")
    assert view.bgcolor == "#282828"
    pick = follow.call_args.args[2]
    page._renar_custom_theme = {"mode": "light", "seed_color": "#00ff00"}
    page.theme_mode = ft.ThemeMode.LIGHT
    assert pick(page) == themes.SPLASH_BG_LIGHT


def test_no_view_is_built_without_the_theme_background():
    bare = [
        f"{path.relative_to(_VIEWS)}:{number}"
        for path in _VIEWS.rglob("*.py")
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"\bft\.View\(", line)
    ]
    assert bare == [], "build these through branding.themes.themed_view: " + ", ".join(bare)


@pytest.mark.parametrize("name", list(themes.THEMES))
def test_every_built_in_theme_routes_paint_the_background_of_its_screens(name):
    # Flet's page transitions paint the theme's canvas; a theme without one falls back to Material's #121212.
    spec = themes.THEMES[name]
    background = themes.theme_background(_page(spec["mode"], theme=name))
    assert spec["theme"].canvas_color == background
    assert spec["theme"].scaffold_bgcolor == background


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_a_custom_theme_routes_paint_the_splash_fallback_of_its_brightness(mode):
    spec = {"mode": mode, "seed_color": "#112233"}
    built = themes.build_theme_from_palette(spec)
    expected = themes.SPLASH_BG_LIGHT if mode == "light" else themes.SPLASH_BG_DARK
    assert built.canvas_color == built.scaffold_bgcolor == expected


def test_a_custom_palette_theme_routes_paint_the_fallback_too():
    spec = {"mode": "dark", "seed_color": "#112233", "theme_colors": {"primary": "#445566"}}
    built = themes.build_theme_from_palette(spec)
    assert built.canvas_color == built.scaffold_bgcolor == themes.SPLASH_BG_DARK


def test_the_provisional_theme_is_the_built_in_theme_of_the_cached_background():
    page = SimpleNamespace(theme=None, theme_mode=ft.ThemeMode.DARK)
    themes.paint_provisional_theme(page, {"bg": "#282828"})
    assert page.theme is themes.THEMES["gruvbox"]["theme"]


def test_a_cached_light_background_gets_the_light_built_in_theme():
    page = SimpleNamespace(theme=None, theme_mode=ft.ThemeMode.LIGHT)
    themes.paint_provisional_theme(page, {"bg": themes.THEMES["gruvbox_light"]["bgcolor"]})
    assert page.theme is themes.THEMES["gruvbox_light"]["theme"]


def _provisional_page(mode: ft.ThemeMode) -> SimpleNamespace:
    return SimpleNamespace(theme=None, dark_theme=None, bgcolor=None, theme_mode=mode)


@pytest.mark.parametrize(
    ("mode", "name"),
    [(ft.ThemeMode.DARK, "gruvbox"), (ft.ThemeMode.LIGHT, "gruvbox_light")],
)
def test_without_a_cache_the_signed_out_look_is_provisional(mode, name):
    # A first launch's boot screen shows the signed-out look of the brightness (boot_look); the first frames match it.
    page = _provisional_page(mode)
    themes.paint_provisional_theme(page, None)
    assert page.theme is themes.THEMES[name]["theme"]
    assert page.bgcolor == themes.THEMES[name]["bgcolor"]


def test_a_cached_background_of_no_built_in_theme_paints_a_neutral_theme_with_it():
    page = _provisional_page(ft.ThemeMode.LIGHT)
    themes.paint_provisional_theme(page, {"bg": "#fefefe"})
    assert page.theme is not None
    assert page.theme not in [spec["theme"] for spec in themes.THEMES.values()]
    assert page.theme.canvas_color == page.theme.scaffold_bgcolor == page.bgcolor == "#fefefe"


PROVISIONAL_CASES = [
    pytest.param("gruvbox", ft.ThemeMode.DARK, id="default-gruvbox"),
    pytest.param("gruvbox_hard", ft.ThemeMode.DARK, id="gruvbox-hard"),
    pytest.param("gruvbox_light", ft.ThemeMode.LIGHT, id="gruvbox-light"),
    pytest.param(None, ft.ThemeMode.LIGHT, id="light-custom"),
    pytest.param(None, ft.ThemeMode.DARK, id="seed-only-dark"),
]


@pytest.mark.parametrize(("name", "mode"), PROVISIONAL_CASES)
def test_every_slot_carries_the_provisional_theme_before_the_first_view(name, mode):
    if name is not None:
        bg = themes.THEMES[name]["bgcolor"] or _expected_fallback(mode)
    elif mode == ft.ThemeMode.LIGHT:
        bg = "#fefefe"  # a custom light theme's cached background: no built-in paints it
    else:
        bg = themes.SPLASH_BG_DARK  # a seed-only dark built-in paints the dark fallback
    page = _provisional_page(mode)
    themes.paint_provisional_theme(page, {"bg": bg})
    assert page.theme is not None
    assert page.dark_theme is page.theme, "dark slot must carry the same theme as the light slot"
    assert page.bgcolor == bg
    assert page.theme.canvas_color == bg
    assert page.theme.scaffold_bgcolor == bg


def _expected_fallback(mode: ft.ThemeMode) -> str:
    return themes.SPLASH_BG_LIGHT if mode == ft.ThemeMode.LIGHT else themes.SPLASH_BG_DARK


def _shown_page(mode: ft.ThemeMode) -> SimpleNamespace:
    return SimpleNamespace(
        theme=None,
        dark_theme=None,
        bgcolor=None,
        theme_mode=mode,
        platform_brightness=ft.Brightness.DARK,
        web=True,
        window=SimpleNamespace(parent=None, icon=None),
        _renar_theme=None,
        _renar_custom_theme=None,
    )


@contextmanager
def _no_side_effects():
    """show_theme and show_custom_theme touch the logo, the window and the text shades; none is under test here."""
    with (
        patch("branding.sync_logo_theme"),
        patch("branding.text_follow.snapshot_text", return_value={}),
        patch("branding.text_follow.follow_text_shades"),
    ):
        yield


def test_show_theme_sets_the_same_theme_in_both_slots_and_its_background():
    page = _shown_page(ft.ThemeMode.DARK)
    with _no_side_effects():
        themes.show_theme(page, "nord")
    assert page.theme is themes.THEMES["nord"]["theme"]
    assert page.dark_theme is page.theme
    assert page.bgcolor == themes.THEMES["nord"]["bgcolor"]


def test_show_theme_replaces_a_provisional_theme_in_the_dark_slot_too():
    page = _provisional_page(ft.ThemeMode.DARK)
    themes.paint_provisional_theme(page, {"bg": "#282828"})
    page._renar_theme = None
    page._renar_custom_theme = None
    page.platform_brightness = ft.Brightness.DARK
    page.web = True
    page.window = SimpleNamespace(parent=None, icon=None)
    with _no_side_effects():
        themes.show_theme(page, "dracula")
    assert page.dark_theme is themes.THEMES["dracula"]["theme"]


def test_show_custom_theme_sets_both_slots_and_the_light_fallback():
    page = _shown_page(ft.ThemeMode.DARK)
    with _no_side_effects():
        themes.show_custom_theme(page, {"mode": "light", "seed_color": "#112233"})
    assert page.theme is not None and page.dark_theme is page.theme
    assert page.theme.canvas_color == themes.SPLASH_BG_LIGHT
    assert page.bgcolor == themes.SPLASH_BG_LIGHT


def _bars(page) -> tuple:
    style = page.theme.system_overlay_style
    return (
        style.system_navigation_bar_color,
        style.status_bar_icon_brightness,
        style.system_navigation_bar_icon_brightness,
    )


@pytest.mark.parametrize("name", sorted(themes.THEMES))
def test_every_theme_paints_androids_own_bars_to_match_its_page(name):
    """Without this the navigation bar is black under a light theme, and the status icons are the app bar's guess."""
    page = _shown_page(ft.ThemeMode.DARK)
    with _no_side_effects():
        themes.show_theme(page, name)
    icons = ft.Brightness.DARK if themes.THEMES[name]["mode"] == ft.ThemeMode.LIGHT else ft.Brightness.LIGHT
    assert _bars(page) == (page.bgcolor, icons, icons)


@pytest.mark.parametrize(("mode", "icons"), [("light", ft.Brightness.DARK), ("dark", ft.Brightness.LIGHT)])
def test_a_custom_theme_paints_androids_own_bars_too(mode, icons):
    page = _shown_page(ft.ThemeMode.DARK)
    with _no_side_effects():
        themes.show_custom_theme(page, {"mode": mode, "seed_color": "#112233"})
    assert _bars(page) == (page.bgcolor, icons, icons)


def test_the_first_frames_paint_androids_own_bars_too():
    page = _provisional_page(ft.ThemeMode.LIGHT)
    themes.paint_provisional_theme(page, None)
    assert _bars(page) == (page.bgcolor, ft.Brightness.DARK, ft.Brightness.DARK)


def test_the_provisional_theme_never_replaces_a_theme_already_set():
    chosen = themes.THEMES["nord"]["theme"]
    page = SimpleNamespace(theme=chosen, theme_mode=ft.ThemeMode.DARK)
    themes.paint_provisional_theme(page, {"bg": "#282828"})
    assert page.theme is chosen


def _launching_page(brightness: ft.Brightness) -> SimpleNamespace:
    """A native client's page as Flet's registration sees it: platform brightness known, no theme sent yet."""
    return SimpleNamespace(
        theme=None,
        dark_theme=None,
        bgcolor=None,
        theme_mode=ft.ThemeMode.SYSTEM,
        platform_brightness=brightness,
        web=False,
    )


def test_before_main_paints_the_cached_theme_into_the_first_state():
    # TODO 60: the hook runs before the first page state is sent, so the first route paints the cached theme, not
    # Flutter's default one, whatever the OS brightness is.
    page = _launching_page(ft.Brightness.LIGHT)
    themes.paint_before_first_state(page, {"bg": "#141218", "accent": "#bdbdbd", "light": False})
    assert page.theme_mode == ft.ThemeMode.DARK
    assert page.theme is not None and page.dark_theme is page.theme
    assert page.bgcolor == "#141218"
    assert page.theme.canvas_color == "#141218"


def test_before_main_without_a_cache_follows_the_os_brightness():
    page = _launching_page(ft.Brightness.LIGHT)
    themes.paint_before_first_state(page, None)
    assert page.theme_mode == ft.ThemeMode.LIGHT
    assert page.bgcolor == themes.THEMES[themes.SIGNED_OUT_LIGHT_THEME]["bgcolor"]


def test_main_hands_the_hook_to_flet_before_the_first_state():
    text = (Path(__file__).resolve().parents[1] / "src" / "renar_frontend" / "main.py").read_text(encoding="utf-8")
    assert "before_main=_paint_before_first_state," in text
