#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/30 17:58:03.050976
Revised: 2026/07/31 19:30:22.525579

Tests for branding/themes.py's color helpers: _shift's hex blending and
surface_colors' theme-driven (bgcolor, text_color) pair, used by the
confirm-email banner and generic notifier (see views/ui.py) since SnackBar
doesn't reliably inherit this app's custom ColorScheme roles.
"""

from types import SimpleNamespace

from branding.themes import _shift, surface_colors


def fake_page(theme: str | None) -> SimpleNamespace:
    page = SimpleNamespace()
    if theme is not None:
        page._renar_theme = theme
    return page


# ---------- _shift ----------


def test_shift_zero_amount_is_a_noop():
    assert _shift("#112233", "#ffffff", 0) == "#112233"


def test_shift_full_amount_reaches_target():
    assert _shift("#112233", "#ffffff", 1) == "#ffffff"


def test_shift_partial_amount_blends_each_channel():
    assert _shift("#000000", "#ffffff", 0.2) == "#333333"


# ---------- surface_colors ----------


def test_surface_colors_uses_theme_color_scheme_when_available():
    # gruvbox (the default theme) defines an explicit ColorScheme with
    # primary_container/on_primary_container set.
    bg, fg = surface_colors(fake_page("gruvbox"))
    assert bg and fg
    assert bg != fg


def test_surface_colors_falls_back_to_computed_shift_without_a_color_scheme():
    # nord only sets color_scheme_seed, no explicit ColorScheme — must fall
    # back to _shift()-ing the theme's own bgcolor instead of crashing.
    bg, fg = surface_colors(fake_page("nord"))
    assert bg.startswith("#") and len(bg) == 7
    assert fg in ("#000000", "#ffffff")


def test_surface_colors_light_theme_shifts_toward_black():
    bg, fg = surface_colors(fake_page("solarized_light"))
    assert fg == "#000000"


def test_surface_colors_unknown_theme_falls_back_to_default():
    bg, fg = surface_colors(fake_page("does-not-exist"))
    default_bg, default_fg = surface_colors(fake_page("gruvbox"))
    assert (bg, fg) == (default_bg, default_fg)
