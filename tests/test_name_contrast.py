#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 17:55:39.630085
Revised: 2026/12/13 22:25:41.280152

Readable username colours (branding.name_contrast): the helper's contrast and hue rules, the backdrops it reads on,
and every place a name colour is drawn."""

import ast
import colorsys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

import share_comment
import share_comment_layout
from branding import name_contrast
from branding.name_contrast import (
    NAME_CONTRAST,
    SCRIM_BACKDROP,
    app_backdrop,
    contrast_ratio,
    named_hex,
    readable_name_color,
)
from branding.text_colors import text_accent
from branding.themes import ACCENT_KEYS, THEMES, relative_luminance

SRC = Path(__file__).resolve().parents[1] / "src" / "renar_frontend"

# premium.PALETTE of renar-backend (src/renar_backend/users/premium.py), pinned here: the swatches a user can pick.
PALETTE = (
    "#E5484D",
    "#E93D82",
    "#D6409F",
    "#AB4ABA",
    "#6E56CF",
    "#3E63DD",
    "#0090FF",
    "#00A2C7",
    "#12A594",
    "#46A758",
    "#F76B15",
    "#FFB224",
    "#000000",
    "#FFFFFF",
    "#8B8D98",
)
INDIGO = "#3F51B5"  # the colour the bug report measured at 1.7:1 on the dark card
NEUTRALS = ("#000000", "#FFFFFF", "#808080")
# Material 3 surface tones a seed-derived theme can land on (dark: surface .. surface_bright; light: surface_dim ..
# surface_container_lowest), plus the explicit surfaces of every built-in theme.
DARK_TONES = (6, 12, 17, 22, 24)
LIGHT_TONES = (87, 90, 92, 94, 96, 98, 100)


def _surface_backdrops() -> list[str]:
    """Every page and card background the app paints a name on: each built-in theme's own surfaces, and the tonal
    surfaces of both brightnesses."""
    found = {name_contrast._tone_hex(tone) for tone in (*DARK_TONES, *LIGHT_TONES)}
    for spec in THEMES.values():
        values = [spec.get("bgcolor")]
        scheme = spec["theme"].color_scheme
        if scheme is not None:
            values += [getattr(scheme, role, None) for role in name_contrast._SURFACE_ROLES]
        found |= {value for value in values if value}
    return sorted(found)


BACKDROPS = _surface_backdrops()


def _hue(color: str) -> float:
    rgb = [int(color.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return colorsys.rgb_to_hls(*rgb)[0]


class TestContrastRatio:
    def test_black_on_white_is_21(self):
        assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)

    def test_order_does_not_matter(self):
        assert contrast_ratio(INDIGO, "#393939") == pytest.approx(contrast_ratio("#393939", INDIGO))

    def test_indigo_on_the_dark_card_measures_the_reported_1_7(self):
        assert contrast_ratio(INDIGO, "#3c3836") == pytest.approx(1.7, abs=0.05)


class TestReadableNameColour:
    @pytest.mark.parametrize("color", [INDIGO, *NEUTRALS, *PALETTE])
    @pytest.mark.parametrize("backdrop", BACKDROPS)
    def test_every_colour_reaches_4_5_on_every_backdrop(self, color, backdrop):
        readable = readable_name_color(color, backdrop)
        assert contrast_ratio(readable, backdrop) >= NAME_CONTRAST, (color, backdrop, readable)

    @pytest.mark.parametrize("backdrop", [app_backdrop(False), app_backdrop(True)])
    def test_the_app_backdrops_are_reached_for_every_palette_colour(self, backdrop):
        for color in (*PALETTE, INDIGO):
            assert contrast_ratio(readable_name_color(color, backdrop), backdrop) >= NAME_CONTRAST

    def test_indigo_on_the_dark_card_is_lightened_to_4_5(self):
        readable = readable_name_color(INDIGO, "#3c3836")
        assert readable != INDIGO
        assert contrast_ratio(readable, "#3c3836") >= NAME_CONTRAST

    def test_black_becomes_a_light_grey_on_a_dark_backdrop(self):
        readable = readable_name_color("#000000", app_backdrop(False))
        assert readable[1:3] == readable[3:5] == readable[5:7]
        assert int(readable[1:3], 16) > 128

    def test_white_becomes_a_dark_grey_on_a_light_backdrop(self):
        readable = readable_name_color("#ffffff", app_backdrop(True))
        assert int(readable[1:3], 16) < 128

    def test_hue_is_kept_when_lightness_moves(self):
        readable = readable_name_color(INDIGO, app_backdrop(False))
        assert readable != INDIGO
        assert abs(_hue(readable) - _hue(INDIGO)) < 0.01

    def test_an_already_readable_colour_is_returned_unchanged(self):
        assert readable_name_color("#ffffff", app_backdrop(False)) == "#ffffff"
        assert readable_name_color(INDIGO, app_backdrop(True)) == INDIGO
        assert readable_name_color("#FFB224", "#000000") == "#FFB224"

    def test_none_passes_through(self):
        assert readable_name_color(None, app_backdrop(False)) is None

    def test_a_malformed_colour_is_returned_as_sent(self):
        assert readable_name_color("invalid", app_backdrop(False)) == "invalid"

    def test_a_three_digit_colour_is_read_and_made_readable(self):
        readable = readable_name_color("#0f0", app_backdrop(False))
        assert contrast_ratio(readable, app_backdrop(False)) >= NAME_CONTRAST

    def test_a_backdrop_that_is_not_a_hex_colour_is_an_error(self):
        with pytest.raises(ValueError):
            readable_name_color(INDIGO, "not-a-colour")


class TestBackdrops:
    def test_the_scrim_backdrop_is_a_white_image_under_a_60_percent_black_scrim(self):
        assert SCRIM_BACKDROP == "#666666"
        assert int(SCRIM_BACKDROP[1:3], 16) == round(255 * 0.4)

    def test_the_dark_backdrop_is_at_least_every_dark_surface(self):
        dark = app_backdrop(False)
        for backdrop in BACKDROPS:
            if relative_luminance(backdrop) < 0.179:
                assert relative_luminance(backdrop) <= relative_luminance(dark) + 1e-9

    def test_the_light_backdrop_is_at_most_every_light_surface(self):
        light = app_backdrop(True)
        for backdrop in BACKDROPS:
            if relative_luminance(backdrop) >= 0.179:
                assert relative_luminance(light) <= relative_luminance(backdrop) + 1e-9

    def test_every_theme_brightness_has_a_backdrop(self):
        assert {spec["mode"] for spec in THEMES.values()} == {ft.ThemeMode.DARK, ft.ThemeMode.LIGHT}


class TestEveryRenderSite:
    """Each place a name colour is drawn goes through the helper: username_controls (with the page it follows the
    theme on), and the share card's name."""

    def test_every_username_control_names_its_page(self):
        sites = []
        for path in sorted(SRC.rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "username_controls":
                    keywords = {kw.arg for kw in node.keywords}
                    sites.append((path.name, "page" in keywords))
        assert len(sites) == 8
        assert all(named for _, named in sites), sites

    def test_the_profile_headers_say_when_the_name_sits_on_the_image(self):
        for name in ("profile_view.py", "user_profile_view.py"):
            source = next(SRC.rglob(name)).read_text(encoding="utf-8")
            assert "on_image=bool(header_backdrop(" in source, name

    def test_the_share_card_name_is_drawn_in_the_readable_colour_on_its_sheet(self):
        card = share_comment_layout.CommentCard(
            title="Film", poster_url=None, comment_text="Text", author_name="eve", author_name_color=INDIGO
        )
        with patch.object(share_comment, "_halo_text") as halo:
            share_comment._paint_author_name(MagicMock(), card, MagicMock(), anchor_xy=(0, 0))
        fill = halo.call_args.kwargs["look"].fill
        assert fill == share_comment._hex_to_rgb(readable_name_color(INDIGO, "#282828"))
        assert contrast_ratio(f"#{fill[0]:02x}{fill[1]:02x}{fill[2]:02x}", "#282828") >= NAME_CONTRAST


class TestNamedAccentsAsText:
    """A built-in theme may name its accent with a Material colour (Midnight's yellow is amber400). As text it must be
    measured like any hex colour, so every accent a built-in theme names resolves to hex first."""

    def test_every_named_built_in_accent_resolves_to_hex(self):
        for name, spec in THEMES.items():
            for key, colour in spec["accents"].items():
                assert named_hex(colour).startswith("#"), (name, key, colour)

    def test_an_unknown_name_is_returned_unchanged(self):
        assert named_hex("notacolour") == "notacolour"
        assert named_hex("#112233") == "#112233"

    def test_midnight_yellow_as_text_is_the_measured_hex(self):
        page = SimpleNamespace(_renar_theme="midnight", _renar_custom_theme=None, theme_mode=ft.ThemeMode.DARK)
        colour = text_accent(page, "yellow")
        assert colour.startswith("#")
        assert contrast_ratio(colour, app_backdrop(False)) >= NAME_CONTRAST

    @pytest.mark.parametrize("name", list(THEMES))
    def test_every_built_in_accent_as_text_reaches_4_5_on_the_app_surfaces(self, name):
        spec = THEMES[name]
        light = spec["mode"] == ft.ThemeMode.LIGHT
        page = SimpleNamespace(_renar_theme=name, _renar_custom_theme=None, theme_mode=spec["mode"])
        for key in ACCENT_KEYS:
            colour = text_accent(page, key)
            assert colour.startswith("#"), (name, key, colour)
            assert contrast_ratio(colour, app_backdrop(light)) >= NAME_CONTRAST, (name, key, colour)
