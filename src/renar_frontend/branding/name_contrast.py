#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 17:53:09.651687
Revised: 2026/12/13 22:25:41.017530

Readable username colours: a user's chosen name colour, kept at WCAG 4.5:1 on the backdrop it is drawn on.

A name is drawn on one of three backdrops: the app's own surfaces (cards, the page, dialogs, tonal containers), the
scrimmed background image of a profile header, or the fixed dark sheet of a share card. `readable_name_color` keeps the
hue and saturation of the chosen colour and moves only its lightness, toward black or white, until it reads.
"""

import colorsys
from functools import cache

import flet as ft

from .themes import THEMES, hex_channels, relative_luminance

NAME_CONTRAST = 4.5
# Relative luminance where black and white text give the same contrast; above it black reads better.
_EVEN_LUMINANCE = 0.179
_LIGHTNESS_STEPS = 255
# The hex of the Material colours a built-in theme names as an accent (Flet's Colors, keyed by their value: "amber400"),
# for the accents that are drawn as text. Material 2 palette values, as Flutter's Colors constants.
_NAMED_HEX = {
    "blue300": "#64b5f6",
    "blue700": "#1976d2",
    "amber400": "#ffca28",
    "amber800": "#ff8f00",
    "bluegrey300": "#90a4ae",
    "bluegrey600": "#546e7a",
    "green400": "#66bb6a",
    "green700": "#388e3c",
    "red300": "#e57373",
    "red700": "#d32f2f",
    "orange400": "#ffa726",
    "orange800": "#ef6c00",
    "purple300": "#ba68c8",
    "purple600": "#8e24aa",
    "teal300": "#4db6ac",
    "teal700": "#00796b",
}
# A profile header with a background image is a 60% black scrim over the image. The lightest backdrop that can result
# is a white image under the scrim: 255 * (1 - 0.6) = 102, #666666.
SCRIM_BACKDROP = "#666666"
# Material 3 surface tones: dark surfaces run from surface (6) to surface_bright (24), light ones from surface_dim (87)
# to surface_container_lowest (100). The tone is the CIE lightness of the surface, so its relative luminance is fixed
# by the tone whatever the seed hue. The hardest backdrop of each brightness is the tone nearest the text's pole.
_DARK_TONE_MAX = 24
_LIGHT_TONE_MIN = 87
_SURFACE_ROLES = (
    "surface",
    "surface_dim",
    "surface_bright",
    "surface_container_lowest",
    "surface_container_low",
    "surface_container",
    "surface_container_high",
    "surface_container_highest",
)


def named_hex(color: str) -> str:
    """The hex of a named Material accent of a built-in theme; any other colour comes back unchanged."""
    return _NAMED_HEX.get(getattr(color, "value", color), color)


def _rgb(color: str) -> tuple[float, float, float] | None:
    """(r, g, b) in 0..1 of a #rgb or #rrggbb colour, None for anything else."""
    try:
        return tuple(channel / 255 for channel in hex_channels(color))
    except ValueError:
        return None


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)


def _valid_hex(color: str) -> str:
    """The canonical #rrggbb of a hex colour; ValueError for anything else (a backdrop must be known)."""
    rgb = _rgb(color)
    if rgb is None:
        raise ValueError(f"not a hex colour: {color!r}")
    return _hex(rgb)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio (1 to 21) of two hex colours."""
    lighter, darker = sorted(
        (relative_luminance(_valid_hex(foreground)), relative_luminance(_valid_hex(background))), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


def readable_name_color(color: str | None, background: str) -> str | None:
    """`color` with its lightness moved, hue and saturation kept, until its contrast on `background` is at least 4.5:1.

    A colour already that readable comes back unchanged, as do None and anything that is not a hex colour (a name
    colour the server did not validate is shown as sent, not guessed at). `background` must be a hex colour.
    """
    rgb = _rgb(color) if color else None
    if rgb is None:
        return color
    background = _valid_hex(background)
    if contrast_ratio(_hex(rgb), background) >= NAME_CONTRAST:
        return color
    hue, lightness, saturation = colorsys.rgb_to_hls(*rgb)
    target = 1.0 if relative_luminance(background) < _EVEN_LUMINANCE else 0.0
    for step in range(1, _LIGHTNESS_STEPS + 1):
        candidate = _hex(
            colorsys.hls_to_rgb(hue, lightness + (target - lightness) * step / _LIGHTNESS_STEPS, saturation)
        )
        if contrast_ratio(candidate, background) >= NAME_CONTRAST:
            return candidate
    # Pure white or black is always at least 4.58:1 against a backdrop on its own side of _EVEN_LUMINANCE.
    return _hex(colorsys.hls_to_rgb(hue, target, saturation))


def _tone_hex(tone: float) -> str:
    """The neutral surface whose CIE lightness is `tone` (0-100), in sRGB."""
    luminance = ((tone + 16) / 116) ** 3 if tone > 8 else tone / 903.3
    channel = 1.055 * luminance ** (1 / 2.4) - 0.055 if luminance > 0.0031308 else 12.92 * luminance
    return _hex((channel, channel, channel))


def _theme_surfaces(light: bool) -> list[str]:
    """Every explicit surface colour of the built-in themes of one brightness (their page and their card roles)."""
    found = []
    for spec in THEMES.values():
        if (spec["mode"] == ft.ThemeMode.LIGHT) != light:
            continue
        values = [spec.get("bgcolor")]
        scheme = spec["theme"].color_scheme
        if scheme is not None:
            values += [getattr(scheme, role, None) for role in _SURFACE_ROLES]
        found += [_valid_hex(v) for v in values if v and _rgb(v) is not None]
    return found


@cache
def app_backdrop(light: bool) -> str:
    """The backdrop a name on the app's own surfaces must read on, for one brightness: the hardest surface of every
    built-in theme and every tonal surface Material derives. Light text reads hardest on the darkest light surface,
    dark text on the lightest dark one; a colour that reads on that surface reads on every surface of its brightness."""
    if light:
        return min([_tone_hex(_LIGHT_TONE_MIN), *_theme_surfaces(True)], key=relative_luminance)
    return max([_tone_hex(_DARK_TONE_MAX), *_theme_surfaces(False)], key=relative_luminance)
