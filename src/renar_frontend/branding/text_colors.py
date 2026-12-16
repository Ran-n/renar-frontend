#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 18:38:18.355192
Revised: 2026/12/14 00:12:37.251805


Text colours: the colour each text role is drawn with, and the surfaces it is drawn on. Every text role reaches WCAG
4.5:1 on each of them in every built-in theme (tests/test_theme_contrast.py checks that).

A text role takes its colour from a Material role, so a fill role (primary, error) that is also used as text gets a
text-only shade from the theme's "text" entry instead, and the fill keeps its colour. Views draw amber or error text
with `text_primary()` and `text_error()`; both return the Material token when the theme has no shade of its own.
"""

from dataclasses import dataclass

import flet as ft

from .name_contrast import app_backdrop, named_hex, readable_name_color
from .themes import (
    DEFAULT_THEME,
    SPLASH_BG_DARK,
    SPLASH_BG_LIGHT,
    THEMES,
    accents,
    get_custom_theme,
    get_theme,
    is_light_theme,
)

# The surfaces a text role is drawn on: the page, the tonal containers (cards are surface_container_highest), and the
# fill a button label sits on.
_TONAL = ("page", "surface_container_low", "surface_container", "surface_container_high", "surface_container_highest")
TEXT_SURFACES = {
    "text": _TONAL,
    "text_dim": _TONAL,
    "primary": _TONAL,
    "error": _TONAL,
    "accent_yellow": _TONAL,
    "on_primary": ("primary",),
    "on_primary_container": ("primary_container",),
    "on_secondary": ("secondary",),
}
SURFACE_KEYS = ("page", *_TONAL[1:], "primary", "primary_container", "secondary")


@dataclass(frozen=True)
class Look:
    """What one theme paints: its brightness, its page background (None for the splash fallback), every Material role
    (seed-derived, with the theme's explicit roles over them; a text-only shade as "text_<role>") and its accents."""

    light: bool
    page_bg: str | None
    roles: dict[str, str]
    accents: dict[str, str]


def surface_colors(look: Look) -> dict[str, str]:
    """Each surface key of SURFACE_KEYS to its hex colour in `look`."""
    page = look.page_bg or (SPLASH_BG_LIGHT if look.light else SPLASH_BG_DARK)
    return {"page": page, **{key: look.roles[key] for key in SURFACE_KEYS[1:]}}


def text_colors(look: Look) -> dict[str, str]:
    """Each text role of TEXT_SURFACES to its hex colour in `look`: the Material role, or its text-only shade."""
    roles = look.roles
    return {
        "text": roles["on_surface"],
        "text_dim": roles["on_surface_variant"],
        "primary": roles.get("text_primary", roles["primary"]),
        "error": roles.get("text_error", roles["error"]),
        "accent_yellow": roles.get("text_yellow")
        or readable_name_color(look.accents["yellow"], app_backdrop(look.light)),
        "on_primary": roles["on_primary"],
        "on_primary_container": roles["on_primary_container"],
        "on_secondary": roles["on_secondary"],
    }


def custom_text_shade(spec: dict, role: str, token: ft.Colors | None) -> str | ft.Colors | None:
    """The text colour of a custom theme's `role` (primary or error): the user's own theme_colors entry lifted in
    lightness until it reads 4.5:1 on the app's surfaces, as text_accent does for accents. `token` when the user set
    no colour for the role."""
    colour = (spec.get("theme_colors") or {}).get(role)
    if not colour:
        return token
    return readable_name_color(colour, app_backdrop(spec["mode"] == "light"))


def page_text_shade(page: ft.Page, role: str, token: ft.Colors) -> str | ft.Colors:
    """The text-only shade of `role` on `page`: the custom theme's readable colour, the built-in theme's own shade, or
    else the Material `token`."""
    custom = get_custom_theme(page)
    if custom is not None:
        return custom_text_shade(custom, role, token)
    spec = THEMES.get(get_theme(page)) or THEMES[DEFAULT_THEME]
    return spec.get("text", {}).get(role, token)


def _text_shade(role: str, token: ft.Colors) -> str | ft.Colors:
    """The text-only shade of `role` on the page's current built-in theme, else the Material `token`. Outside a Flet
    callback there is no page, so the token stands (unit tests and any code run before the app is up)."""
    try:
        page = ft.context.page
    except RuntimeError:
        return token
    return page_text_shade(page, role, token)


def text_primary() -> str | ft.Colors:
    """The colour for text drawn in the primary (amber, accent) hue: a shade readable on the surfaces, not the fill."""
    return _text_shade("primary", ft.Colors.PRIMARY)


def text_error() -> str | ft.Colors:
    """The colour for error text: a shade readable on the surfaces, not the error fill."""
    return _text_shade("error", ft.Colors.ERROR)


def text_user_colour(colour: str | None) -> str | None:
    """A user's own colour (a premium home colour) as text: readable on the app's surfaces the way names are, lifted in
    lightness only when it does not reach 4.5:1. The colour itself when no page is up (unit tests, code run early)."""
    try:
        page = ft.context.page
    except RuntimeError:
        return colour
    return readable_name_color(colour, app_backdrop(is_light_theme(page)))


def text_accent(page: ft.Page, key: str) -> str:
    """An accent (`key` of the page's palette) as text, readable on the app's surfaces: the theme's own text shade when
    it sets one, else the accent; either is moved in lightness only when it does not reach 4.5:1 on the app backdrop
    (the rule readable_name_color applies to user names). A named Material accent is measured as its hex. Custom
    themes always take the accent, as they have no shade of their own."""
    spec = THEMES.get(get_theme(page)) if get_custom_theme(page) is None else None
    colour = (spec or {}).get("text", {}).get(key) or named_hex(accents(page)[key])
    return readable_name_color(colour, app_backdrop(is_light_theme(page)))
