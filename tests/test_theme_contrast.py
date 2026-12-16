#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 18:38:18.513030
Revised: 2026/12/13 22:25:41.145395


Every text role of every built-in theme (both looks), of the page-background fallbacks, and of a grid of custom-theme
seeds reads at WCAG 4.5:1 on every surface it is drawn on. Fills (primary, accents, outlines) keep their hues; text
uses its own darker or lighter shade of the same hue, from `renar_frontend.branding.text_colors`.
"""

from types import SimpleNamespace

import flet as ft
import pytest
from materialyoucolor.dynamiccolor.material_dynamic_colors import MaterialDynamicColors
from materialyoucolor.hct import Hct
from materialyoucolor.scheme.scheme_tonal_spot import SchemeTonalSpot

from branding.name_contrast import contrast_ratio
from branding.text_colors import (
    SURFACE_KEYS,
    TEXT_SURFACES,
    Look,
    custom_text_shade,
    page_text_shade,
    surface_colors,
    text_colors,
)
from branding.themes import ACCENT_KEYS, SPLASH_BG_DARK, SPLASH_BG_LIGHT, THEMES, build_theme_from_palette

WCAG_TEXT = 4.5

# Custom-theme seeds: a spread of hues and lightnesses a user can pick, in both looks.
_CUSTOM_SEED_ACCENTS = (
    "#000000", "#1a1a1a", "#3366ff", "#66ccff", "#ffcc00", "#ff8800", "#ff0000", "#cc00cc",
    "#00aa00", "#7fff00", "#888888", "#cccccc", "#ffffff",
)  # fmt: skip


# Flutter's ColorScheme.fromSeed uses the default tonalSpot variant and the 2021 Material colour spec
# (materialyoucolor's default is the 2025 spec, which would not match). Checked: the 2021 spec gives #141218 surfaces
# for the Material baseline purple, as Flutter's dark baseline does.
_FLUTTER_SPEC = "2021"
_ROLE_NAMES = (
    "primary",
    "on_primary",
    "primary_container",
    "on_primary_container",
    "surface",
    "surface_dim",
    "surface_bright",
    "surface_container_lowest",
    "surface_container_low",
    "surface_container",
    "surface_container_high",
    "surface_container_highest",
    "on_surface",
    "on_surface_variant",
    "error",
    "secondary",
    "on_secondary",
)
# Flet names a colour by Flutter's Colors constant. Only the ones a built-in theme uses need a hex: the seeds
# (Colors.deepPurple) and the yellow accents of the midnight and light themes (Colors.amber400 and amber800).
_FLUTTER_SEED_HEX = {"deeppurple": "#673ab7", "amber400": "#ffca28", "amber800": "#ff8f00"}
# The accent yellow a custom theme falls back to: the default theme's (gruvbox soft) yellow.
_DEFAULT_YELLOW = "#fabd2f"


def _seed_hex(seed: str) -> str:
    """The hex of a theme seed: a Flet Colors enum maps through _FLUTTER_SEED_HEX, a hex string is itself."""
    raw = getattr(seed, "value", seed)
    return _FLUTTER_SEED_HEX.get(raw, raw)


def _flutter_roles(seed: str, light: bool) -> dict[str, str]:
    """The scheme Flutter's ColorScheme.fromSeed(seed, brightness) derives, role by role, as hex."""
    hct = Hct.from_int(0xFF000000 | int(_seed_hex(seed).lstrip("#"), 16))
    scheme = SchemeTonalSpot(hct, not light, 0.0, spec_version=_FLUTTER_SPEC)
    return {role: f"#{getattr(MaterialDynamicColors, role).get_argb(scheme) & 0xFFFFFF:06x}" for role in _ROLE_NAMES}


def _explicit_roles(scheme: ft.ColorScheme | None) -> dict[str, str]:
    """The roles a theme sets itself; every other role keeps the seed-derived value (as Flet passes it on)."""
    if scheme is None:
        return {}
    return {role: getattr(scheme, role) for role in _ROLE_NAMES if getattr(scheme, role, None)}


def _builtin_look(spec: dict) -> Look:
    """The look a built-in THEMES entry paints: the seed's Flutter scheme with its explicit roles over it, its page
    background, its accents."""
    light = spec["mode"] == ft.ThemeMode.LIGHT
    theme = spec["theme"]
    text_shades = {f"text_{role}": colour for role, colour in spec.get("text", {}).items()}
    roles = {**_flutter_roles(theme.color_scheme_seed, light), **_explicit_roles(theme.color_scheme), **text_shades}
    accents = {**spec["accents"], "yellow": _seed_hex(spec["accents"]["yellow"])}
    return Look(light=light, page_bg=spec.get("bgcolor"), roles=roles, accents=accents)


def _builtin_cases() -> list:
    """Every built-in theme in its own look (light themes and dark themes both)."""
    return [pytest.param(name, id=name) for name in THEMES]


def _custom_looks() -> list:
    """Custom themes: a user seed with no explicit page background (the splash fallback), in both looks."""
    looks = []
    for seed in _CUSTOM_SEED_ACCENTS:
        for light in (False, True):
            looks.append(pytest.param(seed, light, id=f"custom-{seed}-{'light' if light else 'dark'}"))
    return looks


def _pairs(look: Look) -> list[tuple[str, str, str, str]]:
    """(text role, text colour, surface key, surface colour) for every pair the app draws in this look."""
    text = text_colors(look)
    surfaces = surface_colors(look)
    return [
        (role, text[role], surface, surfaces[surface])
        for role, drawn_on in TEXT_SURFACES.items()
        for surface in drawn_on
    ]


@pytest.mark.parametrize("name", _builtin_cases())
def test_builtin_text_roles_reach_wcag_on_every_surface(name: str) -> None:
    look = _builtin_look(THEMES[name])
    for role, text, surface, background in _pairs(look):
        ratio = contrast_ratio(text, background)
        assert ratio >= WCAG_TEXT, f"{name}: {role} {text} on {surface} {background} is {ratio:.2f}:1"


@pytest.mark.parametrize(("seed", "light"), _custom_looks())
def test_custom_theme_text_roles_reach_wcag_on_every_surface(seed: str, light: bool) -> None:
    """A custom theme has no page background of its own, so it is drawn on the splash fallback of its look."""
    look = Look(light=light, page_bg=None, roles=_flutter_roles(seed, light), accents={"yellow": _DEFAULT_YELLOW})
    for role, text, surface, background in _pairs(look):
        ratio = contrast_ratio(text, background)
        assert ratio >= WCAG_TEXT, f"custom {seed}: {role} {text} on {surface} {background} is {ratio:.2f}:1"


@pytest.mark.parametrize("light", [False, True])
def test_splash_fallback_backgrounds_carry_every_text_role(light: bool) -> None:
    """Seed-only built-ins and custom themes paint the splash fallback; its text colours must read on it too."""
    accents = {key: "#808080" for key in ACCENT_KEYS}
    look = Look(light=light, page_bg=None, roles=_flutter_roles("#673ab7", light), accents=accents)
    expected = SPLASH_BG_LIGHT if light else SPLASH_BG_DARK
    assert surface_colors(look)["page"] == expected
    for role, text, surface, background in _pairs(look):
        assert contrast_ratio(text, background) >= WCAG_TEXT, f"splash {role} on {surface}"


def test_every_built_in_theme_covers_the_drawn_surfaces() -> None:
    """Each theme resolves every text role and every surface key the contract names, so none falls back unchecked."""
    for name, spec in THEMES.items():
        look = _builtin_look(spec)
        assert set(surface_colors(look)) >= set(SURFACE_KEYS), name
        assert set(text_colors(look)) >= set(TEXT_SURFACES), name


def test_contract_covers_page_card_tonal_and_primary_button() -> None:
    """The surfaces the owner named: page, card, tonal containers and the primary button fill."""
    drawn = {surface for surfaces in TEXT_SURFACES.values() for surface in surfaces}
    assert {"page", "surface_container_highest"} <= drawn
    assert {"surface_container", "surface_container_high", "surface_container_low"} & drawn
    assert "primary" in drawn


# Flutter draws a TextField's floating label, a TextButton's text and its error line from the scheme's own roles unless
# the theme says otherwise (item 41's follow-up). The theme objects must carry the text-only shades, at WCAG 4.5:1.
_SHADED_BUILT_INS = [name for name, spec in THEMES.items() if spec.get("text", {}).get("primary")]


@pytest.mark.parametrize("name", _SHADED_BUILT_INS)
def test_theme_level_label_and_button_text_reads_at_wcag(name: str) -> None:
    spec = THEMES[name]
    look = _builtin_look(spec)
    colour = text_colors(look)["primary"]
    theme = spec["theme"]
    assert theme.input_decoration_theme.floating_label_style.color == colour
    assert theme.text_button_theme.style.color == colour
    surfaces = surface_colors(look)
    for surface in TEXT_SURFACES["primary"]:
        assert contrast_ratio(colour, surfaces[surface]) >= WCAG_TEXT, f"{name}: theme label on {surface}"


@pytest.mark.parametrize("name", [name for name in _SHADED_BUILT_INS if THEMES[name]["text"].get("error")])
def test_theme_level_error_text_reads_at_wcag(name: str) -> None:
    spec = THEMES[name]
    look = _builtin_look(spec)
    colour = text_colors(look)["error"]
    assert spec["theme"].input_decoration_theme.error_style.color == colour
    surfaces = surface_colors(look)
    for surface in TEXT_SURFACES["error"]:
        assert contrast_ratio(colour, surfaces[surface]) >= WCAG_TEXT, f"{name}: theme error on {surface}"


# A user's own primary or error (theme_colors): pale, dark, black, white, grey and saturated colours, each of which the
# text shade must lift to 4.5:1 on every surface its role is drawn on.
_CUSTOM_ROLE_COLOURS = (
    "#fff8dc", "#ffffe0", "#ffe0b2", "#1a1a00", "#3a0000", "#000000", "#ffffff", "#808080", "#ff0000", "#ffb300",
)  # fmt: skip
_CUSTOM_ROLES = ("primary", "error")


def _custom_role_looks() -> list:
    return [
        pytest.param(seed, light, role, colour, id=f"{seed}-{'light' if light else 'dark'}-{role}-{colour}")
        for seed in _CUSTOM_SEED_ACCENTS
        for light in (False, True)
        for role in _CUSTOM_ROLES
        for colour in _CUSTOM_ROLE_COLOURS
    ]


def _custom_spec(seed: str, light: bool, theme_colors: dict[str, str]) -> dict:
    return {
        "label": "custom",
        "mode": "light" if light else "dark",
        "seed_color": seed,
        "accents": {},
        "theme_colors": theme_colors,
    }


def _custom_look(spec: dict) -> Look:
    """The look a custom spec paints: its seed's scheme, the roles build_theme_from_palette sets over it, and the text
    shades custom_text_shade gives its primary and error (the page's text is drawn in those)."""
    light = spec["mode"] == "light"
    roles = {
        **_flutter_roles(spec["seed_color"], light),
        **_explicit_roles(build_theme_from_palette(spec).color_scheme),
    }
    shades = {f"text_{role}": custom_text_shade(spec, role, roles[role]) for role in _CUSTOM_ROLES}
    return Look(light=light, page_bg=None, roles={**roles, **shades}, accents={"yellow": _DEFAULT_YELLOW})


@pytest.mark.parametrize(("seed", "light", "role", "colour"), _custom_role_looks())
def test_custom_user_text_colour_reaches_wcag_on_every_surface(seed: str, light: bool, role: str, colour: str) -> None:
    """page_text_shade, the call the views make, returns the user's colour readable on each surface of the role."""
    spec = _custom_spec(seed, light, {role: colour})
    page = SimpleNamespace(_renar_custom_theme=spec)
    token = ft.Colors.PRIMARY if role == "primary" else ft.Colors.ERROR
    shade = page_text_shade(page, role, token)
    surfaces = surface_colors(_custom_look(spec))
    for surface in TEXT_SURFACES[role]:
        ratio = contrast_ratio(shade, surfaces[surface])
        assert ratio >= WCAG_TEXT, f"custom {seed} {colour} {role} shade {shade} on {surface} is {ratio:.2f}:1"


@pytest.mark.parametrize(
    ("seed", "light", "role"), [(s, lt, r) for s in _CUSTOM_SEED_ACCENTS for lt in (False, True) for r in _CUSTOM_ROLES]
)
def test_custom_user_colours_keep_the_whole_look_readable(seed: str, light: bool, role: str) -> None:
    """With each of the user's colours set, every text role of the look still reaches 4.5:1 on every surface of it."""
    for colour in _CUSTOM_ROLE_COLOURS:
        look = _custom_look(_custom_spec(seed, light, {role: colour}))
        for text_role, text, surface, background in _pairs(look):
            assert contrast_ratio(text, background) >= WCAG_TEXT, f"custom {seed} {colour}: {text_role} on {surface}"


@pytest.mark.parametrize("role", _CUSTOM_ROLES)
def test_custom_theme_input_and_button_text_use_the_readable_shade(role: str) -> None:
    """Flutter's TextField label, error line and TextButton text take the same readable colour, not the raw fill."""
    spec = _custom_spec("#673ab7", False, {role: "#3a0000"})  # too dark to read on the dark look as it is
    decoration = build_theme_from_palette(spec).input_decoration_theme
    colour = custom_text_shade(spec, role, None)
    assert colour is not None and colour != "#3a0000"
    if role == "primary":
        assert decoration.floating_label_style.color == colour
        assert build_theme_from_palette(spec).text_button_theme.style.color == colour
    else:
        assert decoration.error_style.color == colour
