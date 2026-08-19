#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/30 17:58:03.050976
Revised: 2026/08/19 12:15:43.354957

Tests for branding/themes.py's color helpers: _shift's hex blending and
surface_colors' theme-driven (bgcolor, text_color) pair, used by the
confirm-email banner and generic notifier (see views/ui.py) since SnackBar
doesn't reliably inherit this app's custom ColorScheme roles.
"""

from types import SimpleNamespace

from branding.themes import _contrast_on, _shift, format_episode_label, surface_colors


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


# ---------- _contrast_on ----------


def test_contrast_on_white_background_returns_black_text():
    assert _contrast_on("#ffffff") == "#000000"


def test_contrast_on_black_background_returns_white_text():
    assert _contrast_on("#000000") == "#ffffff"


def test_contrast_on_just_under_the_cutoff_stays_white():
    # 0.55 is the ">" cutoff for switching to black text — a grey just
    # below it must still get white, confirming the cutoff is exclusive.
    grey = round(0.549 * 255)
    hex_color = f"#{grey:02x}{grey:02x}{grey:02x}"
    assert _contrast_on(hex_color) == "#ffffff"

    grey_over = round(0.551 * 255)
    hex_color_over = f"#{grey_over:02x}{grey_over:02x}{grey_over:02x}"
    assert _contrast_on(hex_color_over) == "#000000"


# ---------- format_episode_label ----------
# "literal" and the unrecognized-style fallback don't touch page/i18n at
# all, so they're testable without a real ft.Page — see next_episode_label
# below (views/home/home_view.py) for the "standard"/"verbose" styles,
# which do need one.


def test_format_episode_label_literal_style():
    assert format_episode_label("literal", 2, 5, page=None) == "S02E05"


def test_format_episode_label_pads_single_digits():
    assert format_episode_label("literal", 1, 1, page=None) == "S01E01"


def test_format_episode_label_unrecognized_style_falls_back_to_times_notation():
    assert format_episode_label("nonsense", 3, 7, page=None) == "3×07"
