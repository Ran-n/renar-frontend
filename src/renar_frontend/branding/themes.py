#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.814564
Revised: 2026/12/22 15:14:04.541604

App themes. Gruvbox dark is the default.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B45, lands.

import json
import logging
import os
import re
from concurrent.futures import Future, ThreadPoolExecutor
from enum import Enum

import flet as ft

from .system_bars import system_bar_style

_log = logging.getLogger(__name__)

THEME_KEY = "renar.theme"
# JSON-encoded custom theme spec (label/mode/seed_color/accents/id), applied
# instead of a THEME_KEY lookup when present — see apply_custom_theme.
CUSTOM_THEME_KEY = "renar.custom_theme"
# JSON-encoded list of every custom theme the user has saved (not just the
# currently-applied one). Custom themes are frontend-only: there is no
# backend counterpart, no cross-device sync, and no id collision risk across
# devices to worry about — ids are assigned locally, newest first, mirroring
# the ordering the old server-side list used (created_at desc).
CUSTOM_THEMES_LIST_KEY = "renar.custom_themes_list"
DEFAULT_THEME = "gruvbox"

_ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")
_ICON_DARK = os.path.join(_ASSETS, "icon.ico")
_ICON_LIGHT = os.path.join(_ASSETS, "icon-light.ico")

GRUVBOX = {
    "bg0": "#282828",
    "bg1": "#3c3836",
    "bg2": "#504945",
    "bg3": "#665c54",
    "fg": "#ebdbb2",
    "fg_dim": "#a89984",
    "cream": "#fbf1c7",
    "yellow": "#fabd2f",
    "orange": "#fe8019",
    "red": "#fb4934",
    "green": "#b8bb26",
    "aqua": "#8ec07c",
    "blue": "#83a598",
    "purple": "#d3869b",
    "gray": "#928374",
}

# Accent roles views may use for status dots, stat cards, medals, etc.
# Every theme must define all of these, tuned to its own brightness — a
# pale Gruvbox yellow is unreadable on the light theme's white surfaces.
ACCENT_KEYS = ("blue", "yellow", "gray", "green", "red", "orange", "purple", "aqua")

# Material ColorScheme roles a custom theme may override directly (as
# opposed to ACCENT_KEYS, which are app-specific status/stats badges, not
# Material roles) — mirrors the backend's THEME_COLOR_KEYS in
# users/premium.py.
THEME_COLOR_KEYS = ("primary", "secondary", "tertiary", "error")

NORD = {
    "bg0": "#2e3440",
    "bg1": "#3b4252",
    "fg": "#eceff4",
    "fg_dim": "#d8dee9",
    "gray": "#4c566a",
    "aqua": "#88c0d0",
    "blue": "#81a1c1",
    "red": "#bf616a",
    "orange": "#d08770",
    "yellow": "#ebcb8b",
    "green": "#a3be8c",
    "purple": "#b48ead",
}

DRACULA = {
    "bg": "#282a36",
    "gray": "#44475a",
    "fg": "#f8f8f2",
    "blue": "#6272a4",
    "aqua": "#8be9fd",
    "green": "#50fa7b",
    "orange": "#ffb86c",
    "purple": "#bd93f9",
    "red": "#ff5555",
    "yellow": "#f1fa8c",
}

SOLARIZED = {
    "bg": "#fdf6e3",
    "gray": "#93a1a1",
    "blue": "#268bd2",
    "yellow": "#b58900",
    "orange": "#cb4b16",
    "red": "#dc322f",
    "purple": "#6c71c4",
    "aqua": "#2aa198",
    "green": "#859900",
}

# Solarized's defining trait: the same 16 accent hues are specified to work
# unchanged on both the light and dark base — only the base/background tones
# swap. So the dark variant reuses SOLARIZED's accent values as-is (only
# "gray" swaps to a base tone with better contrast against the near-black bg).
SOLARIZED_DARK = {
    "bg": "#002b36",
    "gray": "#586e75",
    "blue": SOLARIZED["blue"],
    "yellow": SOLARIZED["yellow"],
    "orange": SOLARIZED["orange"],
    "red": SOLARIZED["red"],
    "purple": SOLARIZED["purple"],
    "aqua": SOLARIZED["aqua"],
    "green": SOLARIZED["green"],
}

CATPPUCCIN = {
    "bg": "#1e1e2e",
    "gray": "#a6adc8",
    "blue": "#89b4fa",
    "yellow": "#f9e2af",
    "green": "#a6e3a1",
    "red": "#f38ba8",
    "orange": "#fab387",
    "purple": "#cba6f7",
    "aqua": "#94e2d5",
}

MONOKAI = {
    "bg": "#272822",
    "gray": "#75715e",
    "blue": "#66d9ef",
    "yellow": "#e6db74",
    "green": "#a6e22e",
    "red": "#f92672",
    "orange": "#fd971f",
    "purple": "#ae81ff",
    "aqua": "#a1efe4",
}

ONE_DARK = {
    "bg": "#282c34",
    "gray": "#5c6370",
    "blue": "#61afef",
    "yellow": "#e5c07b",
    "green": "#98c379",
    "red": "#e06c75",
    "orange": "#d19a66",
    "purple": "#c678dd",
    "aqua": "#56b6c2",
}

EVERFOREST = {
    "bg": "#2d353b",
    "gray": "#7a8478",
    "blue": "#7fbbb3",
    "yellow": "#dbbc7f",
    "green": "#a7c080",
    "red": "#e67e80",
    "orange": "#e69875",
    "purple": "#d699b6",
    "aqua": "#83c092",
}

EVERFOREST_LIGHT = {
    "bg": "#f3ead3",
    "gray": "#939f91",
    "blue": "#3a94c5",
    "yellow": "#dfa000",
    "green": "#8da101",
    "red": "#f85552",
    "orange": "#f57d26",
    "purple": "#df69ba",
    "aqua": "#35a77c",
}

CATPPUCCIN_LATTE = {
    "bg": "#eff1f5",
    "gray": "#9ca0b0",
    "blue": "#1e66f5",
    "yellow": "#df8e1d",
    "green": "#40a02b",
    "red": "#d20f39",
    "orange": "#fe640b",
    "purple": "#8839ef",
    "aqua": "#179299",
}

AYU_DARK = {
    "bg": "#1f2430",
    "gray": "#707a8c",
    "blue": "#73d0ff",
    "yellow": "#ffd173",
    "green": "#87d96c",
    "red": "#f27983",
    "orange": "#ffa759",
    "purple": "#d4bfff",
    "aqua": "#95e6cb",
}

AYU_LIGHT = {
    "bg": "#fafafa",
    "gray": "#828c99",
    "blue": "#399ee6",
    "yellow": "#f2ae49",
    "green": "#86b300",
    "red": "#f51818",
    "orange": "#fa8d3e",
    "purple": "#a37acc",
    "aqua": "#4cbf99",
}

# Official Gruvbox contrast variants only swap bg0, which reads as near-
# identical in practice (only a few points of lightness apart). Instead we
# spread the whole surface ladder (bg0/bg1/bg2/outline) per variant so cards,
# containers, and borders visibly shift, not just the base background.
GRUVBOX_HARD = {
    "bg0": "#1d2021",
    "bg1": "#282828",
    "bg2": "#3c3836",
    "outline": "#504945",
}
GRUVBOX_MEDIUM = {
    "bg0": GRUVBOX["bg0"],
    "bg1": GRUVBOX["bg1"],
    "bg2": GRUVBOX["bg2"],
    "outline": GRUVBOX["bg2"],
}


# Text-only shades, each at WCAG 4.5:1 on every surface its text sits on. Each keeps its base colour's hue; only the
# lightness moves. on_surface_variant and on_primary are text-only ColorScheme roles; primary and error are fills too,
# so their text shade lives in the theme's "text" entry (read by branding.text_colors) and the fill keeps the base.
GRUVBOX_DARK_TEXT = {"fg_dim": "#aea08c", "error": "#fc7b6c"}
GRUVBOX_HARD_TEXT = {"error": "#fb5845"}
GRUVBOX_LIGHT_TEXT = {"fg_dim": "#6a5f56", "on_primary": "#211b02", "primary": "#86570f", "yellow": "#86570f"}


def _gruvbox_dark_theme(surfaces: dict[str, str]) -> ft.Theme:
    bg0 = surfaces["bg0"]
    return ft.Theme(
        color_scheme_seed=GRUVBOX["yellow"],
        color_scheme=ft.ColorScheme(
            primary=GRUVBOX["yellow"],
            on_primary=bg0,
            primary_container=surfaces["bg2"],
            on_primary_container=GRUVBOX["cream"],
            secondary=GRUVBOX["orange"],
            on_secondary=bg0,
            tertiary=GRUVBOX["aqua"],
            surface=bg0,
            on_surface=GRUVBOX["fg"],
            surface_container_highest=surfaces["bg1"],
            on_surface_variant=GRUVBOX_DARK_TEXT["fg_dim"],
            error=GRUVBOX["red"],
            outline=surfaces["outline"],
        ),
    )


GRUVBOX_LIGHT = {
    "bg0": "#fbf1c7",
    "bg1": "#ebdbb2",
    "bg2": "#d5c4a1",
    "fg": "#3c3836",
    "fg_dim": "#7c6f64",
    "dark": "#282828",
    "yellow": "#b57614",
    "orange": "#af3a03",
    "red": "#9d0006",
    "green": "#79740e",
    "aqua": "#427b58",
    "blue": "#076678",
    "purple": "#8f3f71",
    "gray": "#928374",
}

# Themes flagged premium=True require an active subscription to select —
# only the default (gruvbox) is free. See auth.require_premium on the
# backend for the equivalent gate on server-enforced premium features.
THEMES: dict[str, dict] = {
    "gruvbox": {
        "label": "Gruvbox soft",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": GRUVBOX_MEDIUM["bg0"],
        "premium": False,
        "accents": {k: GRUVBOX[k] for k in ACCENT_KEYS},
        "text": {"error": GRUVBOX_DARK_TEXT["error"]},
        "theme": _gruvbox_dark_theme(GRUVBOX_MEDIUM),
    },
    "gruvbox_hard": {
        "label": "Gruvbox hard",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": GRUVBOX_HARD["bg0"],
        "premium": True,
        "accents": {k: GRUVBOX[k] for k in ACCENT_KEYS},
        "text": {"error": GRUVBOX_HARD_TEXT["error"]},
        "theme": _gruvbox_dark_theme(GRUVBOX_HARD),
    },
    "gruvbox_light": {
        "label": "Gruvbox light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": GRUVBOX_LIGHT["bg0"],
        "premium": True,
        "accents": {k: GRUVBOX_LIGHT[k] for k in ACCENT_KEYS},
        "text": {"primary": GRUVBOX_LIGHT_TEXT["primary"], "yellow": GRUVBOX_LIGHT_TEXT["yellow"]},
        "theme": ft.Theme(
            color_scheme_seed=GRUVBOX_LIGHT["yellow"],
            color_scheme=ft.ColorScheme(
                primary=GRUVBOX_LIGHT["yellow"],
                on_primary=GRUVBOX_LIGHT_TEXT["on_primary"],
                primary_container=GRUVBOX_LIGHT["bg2"],
                on_primary_container=GRUVBOX_LIGHT["dark"],
                secondary=GRUVBOX_LIGHT["orange"],
                on_secondary=GRUVBOX_LIGHT["bg0"],
                tertiary=GRUVBOX_LIGHT["aqua"],
                surface=GRUVBOX_LIGHT["bg0"],
                on_surface=GRUVBOX_LIGHT["fg"],
                surface_container_highest=GRUVBOX_LIGHT["bg1"],
                on_surface_variant=GRUVBOX_LIGHT_TEXT["fg_dim"],
                error=GRUVBOX_LIGHT["red"],
                outline=GRUVBOX_LIGHT["bg2"],
            ),
        ),
    },
    "midnight": {
        "label": "Midnight violet",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": None,
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=ft.Colors.DEEP_PURPLE),
        "accents": {
            "blue": ft.Colors.BLUE_300,
            "yellow": ft.Colors.AMBER_400,
            "gray": ft.Colors.BLUE_GREY_300,
            "green": ft.Colors.GREEN_400,
            "red": ft.Colors.RED_300,
            "orange": ft.Colors.ORANGE_400,
            "purple": ft.Colors.PURPLE_300,
            "aqua": ft.Colors.TEAL_300,
        },
    },
    "light": {
        "label": "Light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": None,
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=ft.Colors.DEEP_PURPLE),
        "accents": {
            "blue": ft.Colors.BLUE_700,
            "yellow": ft.Colors.AMBER_800,
            "gray": ft.Colors.BLUE_GREY_600,
            "green": ft.Colors.GREEN_700,
            "red": ft.Colors.RED_700,
            "orange": ft.Colors.ORANGE_800,
            "purple": ft.Colors.PURPLE_600,
            "aqua": ft.Colors.TEAL_700,
        },
        "text": {"yellow": "#965400"},
    },
    "nord": {
        "label": "Nord",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": NORD["bg0"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=NORD["blue"]),
        "accents": {k: NORD[k] for k in ACCENT_KEYS},
    },
    "dracula": {
        "label": "Dracula",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": DRACULA["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=DRACULA["purple"]),
        "accents": {k: DRACULA[k] for k in ACCENT_KEYS},
    },
    "solarized_light": {
        "label": "Solarized light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": SOLARIZED["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=SOLARIZED["blue"]),
        "accents": {k: SOLARIZED[k] for k in ACCENT_KEYS},
        "text": {"yellow": "#7f6000"},
    },
    "solarized_dark": {
        "label": "Solarized dark",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": SOLARIZED_DARK["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=SOLARIZED_DARK["blue"]),
        "accents": {k: SOLARIZED_DARK[k] for k in ACCENT_KEYS},
        "text": {"yellow": "#c69600"},
    },
    "catppuccin": {
        "label": "Catppuccin mocha",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": CATPPUCCIN["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=CATPPUCCIN["purple"]),
        "accents": {k: CATPPUCCIN[k] for k in ACCENT_KEYS},
    },
    "monokai": {
        "label": "Monokai",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": MONOKAI["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=MONOKAI["green"]),
        "accents": {k: MONOKAI[k] for k in ACCENT_KEYS},
    },
    "one_dark": {
        "label": "One Dark",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": ONE_DARK["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=ONE_DARK["blue"]),
        "accents": {k: ONE_DARK[k] for k in ACCENT_KEYS},
    },
    "everforest": {
        "label": "Everforest",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": EVERFOREST["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=EVERFOREST["green"]),
        "accents": {k: EVERFOREST[k] for k in ACCENT_KEYS},
    },
    "everforest_light": {
        "label": "Everforest light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": EVERFOREST_LIGHT["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=EVERFOREST_LIGHT["green"]),
        "accents": {k: EVERFOREST_LIGHT[k] for k in ACCENT_KEYS},
        "text": {"yellow": "#835e00"},
    },
    "catppuccin_latte": {
        "label": "Catppuccin latte",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": CATPPUCCIN_LATTE["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=CATPPUCCIN_LATTE["blue"]),
        "accents": {k: CATPPUCCIN_LATTE[k] for k in ACCENT_KEYS},
        "text": {"yellow": "#8e5a12"},
    },
    "ayu_dark": {
        "label": "Ayu dark",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": AYU_DARK["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=AYU_DARK["blue"]),
        "accents": {k: AYU_DARK[k] for k in ACCENT_KEYS},
    },
    "ayu_light": {
        "label": "Ayu light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": AYU_LIGHT["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=AYU_LIGHT["blue"]),
        "accents": {k: AYU_LIGHT[k] for k in ACCENT_KEYS},
        "text": {"yellow": "#8e590a"},
    },
}

# Surfaces (cards, bars, the page behind them) take a tint of the theme's
# seed color. That was Flet's only behaviour before 1.0; since 1.0 the
# default is neutral grey surfaces, which flattened every theme into the
# same grey. Every Theme this module builds asks for the tinted ones.
SEED_SURFACES = ft.ThemeSurfaces.TONAL
for _spec in THEMES.values():
    _spec["theme"].surfaces = SEED_SURFACES


# Home screen "continue watching" progress indicator styles. Mirrors the
# backend's premium.PROGRESS_STYLES — "rings" is the only free style.
DEFAULT_PROGRESS_STYLE = "rings"
PROGRESS_STYLES = {
    "rings": {"label": "Rings", "premium": False},
    "capsule": {"label": "Capsule bar", "premium": True},
    "chips": {"label": "Percent chips", "premium": True},
}


# Season/episode label format shown next to episode titles (Upcoming, Title,
# Episode). Mirrors the backend's premium.EPISODE_LABEL_STYLES — "cross" is
# the only free style.
DEFAULT_EPISODE_LABEL_STYLE = "cross"
EPISODE_LABEL_STYLES = {
    "cross": {"label": "Compact", "premium": False},
    "standard": {"label": "Abbreviated", "premium": True},
    "literal": {"label": "Always S01E05", "premium": True},
    "verbose": {"label": "Full text", "premium": True},
}

# First letter of the localized "season"/"episode" words, used by the
# "standard" style ("S01E05" in English, "T01E05" where the local word for
# season starts with T, etc.) — mirrors i18n/translations.py's "Season"/
# "Episode" entries; keep in sync if those change. "literal" ignores this
# and always renders the English S/E, for anyone who just wants the familiar
# SxxExx form regardless of language.
_SEASON_EPISODE_LETTERS = {
    "en": ("S", "E"),
    "gl": ("T", "E"),
    "pt": ("T", "E"),
    "es": ("T", "E"),
    "eo": ("S", "E"),
}


# Size reason: over the limits until BACKLOG B45 splits it.
def format_episode_label(style: str, season: int, episode: int, page: ft.Page) -> str:
    if style == "literal":
        return f"S{season:02d}E{episode:02d}"
    if style == "standard":
        from i18n import get_lang

        s_letter, e_letter = _SEASON_EPISODE_LETTERS.get(get_lang(page), ("S", "E"))
        return f"{s_letter}{season:02d}{e_letter}{episode:02d}"
    if style == "verbose":
        from i18n import tr

        _ = tr(page)
        return f"{_('Season {n}').format(n=season)} · {_('Episode {n}').format(n=episode)}"
    return f"{season}×{episode:02d}"


_HEX_COLOUR = re.compile(r"#?(?:[0-9a-fA-F]{3}){1,2}")


def hex_channels(hex_color: str) -> tuple[int, int, int]:
    """(r, g, b) in 0..255 of a #rgb or #rrggbb colour (the # optional). The one hex parser the theme code shares:
    ValueError for anything else (a colour name, #rrggbbaa, an empty string, a non-string), so no caller reads a bad
    colour as a number."""
    if not isinstance(hex_color, str) or not _HEX_COLOUR.fullmatch(hex_color):
        raise ValueError(f"not a hex colour: {hex_color!r}")
    digits = hex_color.lstrip("#")
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def relative_luminance(hex_color: str) -> float:
    """WCAG relative luminance (0 black .. 1 white) of an sRGB hex colour; ValueError if it is not one."""
    linear = []
    for channel in hex_channels(hex_color):
        c = channel / 255
        linear.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = linear
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_on(hex_color: str) -> str:
    """Black or white, whichever has the higher WCAG contrast ratio on `hex_color` (not needs_halo()'s saturation
    check, which is for swatch borders). The better of the two is never below 4.5:1, so text on a user's own colour
    (a custom theme's primary, any status colour) stays readable whatever the colour."""
    luminance = relative_luminance(hex_color)
    black_ratio = (luminance + 0.05) / 0.05
    white_ratio = 1.05 / (luminance + 0.05)
    return "#000000" if black_ratio > white_ratio else "#ffffff"


def build_theme_from_palette(spec: dict) -> ft.Theme:
    """Build an ft.Theme from a user-built custom theme spec ({"seed_color":
    "#rrggbb", ...}) — the generalization of how every non-Gruvbox built-in
    theme already constructs its own "theme" entry (Nord, Dracula, Monokai,
    etc. all just seed Flet/Material's own scheme derivation instead of
    hand-building an ft.ColorScheme).

    theme_colors (Primary/Secondary/Tertiary/Error) work the same way
    ft.Theme already lets the built-in themes work: color_scheme_seed
    supplies every role Flet/Material derives on its own, and passing a
    ColorScheme alongside it only overrides the roles actually set (see
    _gruvbox_dark_theme above, which does exactly this and is this app's
    shipped default theme) — unset roles keep coming from the seed. Each
    overridden role also gets a matching on_<role>/<role>_container/
    on_<role>_container computed here (not left to the seed's originals),
    since those need to contrast against the *override*, not the seed."""
    colors = spec.get("theme_colors") or {}
    light = spec["mode"] == "light"
    fallback_bg = SPLASH_BG_LIGHT if light else SPLASH_BG_DARK  # a custom theme paints this (theme_background)
    if not colors:
        return paint_theme_canvas(ft.Theme(color_scheme_seed=spec["seed_color"], surfaces=SEED_SURFACES), fallback_bg)
    blend_toward = "#ffffff" if light else "#000000"
    scheme_kwargs = {}
    for role, value in colors.items():
        container = _shift(value, blend_toward, 0.55)
        scheme_kwargs[role] = value
        scheme_kwargs[f"on_{role}"] = contrast_on(value)
        scheme_kwargs[f"{role}_container"] = container
        scheme_kwargs[f"on_{role}_container"] = contrast_on(container)
    theme = ft.Theme(
        color_scheme_seed=spec["seed_color"], color_scheme=ft.ColorScheme(**scheme_kwargs), surfaces=SEED_SURFACES
    )
    return paint_theme_text(paint_theme_canvas(theme, fallback_bg), _custom_text_shades(spec))


def _custom_text_shades(spec: dict) -> dict:
    """The text-only shades of a custom theme's primary and error, for paint_theme_text: the user's own colour lifted to
    4.5:1 on the app's surfaces, None where the user set no colour (Flutter then keeps its own)."""
    from .text_colors import custom_text_shade  # text_colors imports this module, so the import waits for the call

    return {role: custom_text_shade(spec, role, None) for role in ("primary", "error")}


def get_theme(page: ft.Page) -> str:
    return getattr(page, "_renar_theme", DEFAULT_THEME)


def get_custom_theme(page: ft.Page) -> dict | None:
    """The active user-built custom theme's spec, if one is applied instead
    of a built-in THEMES entry."""
    return getattr(page, "_renar_custom_theme", None)


def accents(page: ft.Page) -> dict[str, str]:
    """Accent palette of the theme currently applied to `page`."""
    custom = get_custom_theme(page)
    if custom is not None:
        # unset accent keys fall back to the default theme's — a custom
        # theme only overrides what its builder actually picked
        return {**THEMES[DEFAULT_THEME]["accents"], **custom.get("accents", {})}
    spec = THEMES.get(get_theme(page)) or THEMES[DEFAULT_THEME]
    return spec["accents"]


# What the splash falls back to for a theme carrying no background of its
# own (every seed-only built-in, every custom theme — see apply_custom_theme's
# page.bgcolor = None). Material's own "no seed" defaults, kept identical to
# launcher.py's _BOOT_BG_LIGHT/DARK (the boot screen's fallback). They are not
# the Android system splash colours any more: those are pyproject.toml's
# [tool.flet.splash] (Gruvbox page colours) and, from Android 13, each
# theme's own style (TODO 60, branding/system_splash.py).
SPLASH_BG_LIGHT = "#fffbfe"
SPLASH_BG_DARK = "#141218"


def paint_theme_canvas(theme: ft.Theme, bg: str) -> ft.Theme:
    """Gives `theme` the background `bg` for the route behind each view. Flet's page transitions paint the theme's
    canvas, and a theme with no canvas colour falls back to Material's default dark #121212 (Flet's neutral surfaces).
    That was the blank frame between the splash and Home on a signed-in cold start in dark mode (item 60)."""
    theme.canvas_color = bg
    theme.scaffold_bgcolor = bg
    return theme


def paint_theme_text(theme: ft.Theme, text: dict) -> ft.Theme:
    """Gives `theme`'s text-only shades to the widgets Flutter draws in ColorScheme.primary or error by itself: a
    TextField's floating label, a TextButton's text (the language picker), a TextField's error line. Without this they
    showed the amber fill on the light look at about 2.75:1 (item 41's follow-up). A theme with no shade keeps
    Flutter's."""
    if text.get("primary") or text.get("error"):
        theme.input_decoration_theme = ft.InputDecorationTheme(
            floating_label_style=ft.TextStyle(color=text["primary"]) if text.get("primary") else None,
            error_style=ft.TextStyle(color=text["error"]) if text.get("error") else None,
        )
    if text.get("primary"):
        theme.text_button_theme = ft.TextButtonTheme(style=ft.ButtonStyle(color=text["primary"]))
    return theme


def built_in_background(spec: dict) -> str:
    return spec["bgcolor"] or (SPLASH_BG_LIGHT if spec["mode"] == ft.ThemeMode.LIGHT else SPLASH_BG_DARK)


for _spec in THEMES.values():
    paint_theme_canvas(_spec["theme"], built_in_background(_spec))
    paint_theme_text(_spec["theme"], _spec.get("text", {}))


def paint_theme_slots(page: ft.Page, theme: ft.Theme, bg: str) -> None:
    """Puts `theme` in every slot Flutter can paint from: the light theme and the dark theme (the same object, so the
    brightness the page is in never reads a different theme), and the page background. Every route that sets a theme
    goes through here, so no slot can keep a stale or default value (item 60). The theme carries Android's own bars
    too, so `page.theme_mode` is set before this is called."""
    theme.system_overlay_style = system_bar_style(page.theme_mode, bg)
    page.theme = theme
    page.dark_theme = theme
    page.bgcolor = bg


def paint_provisional_theme(page: ft.Page, cached_splash: dict | None) -> None:
    """Until load_saved_theme() picks the real theme, the first frames paint the background the boot screen showed. A
    cached background of a built-in theme paints that theme; a cached background of a custom theme paints a neutral
    theme with that background; no cache paints the signed-out look of the brightness (what the boot screen shows on a
    first launch). Every slot carries it before the first view is pushed (item 60). The real theme then replaces it
    with the same slots, so load_saved_theme() changes nothing a user sees."""
    if page.theme is not None:
        return
    light = page.theme_mode == ft.ThemeMode.LIGHT
    if cached_splash is None:
        spec = THEMES[SIGNED_OUT_LIGHT_THEME if light else DEFAULT_THEME]
        paint_theme_slots(page, spec["theme"], built_in_background(spec))
        return
    bg = cached_splash["bg"]
    match = next((spec for spec in THEMES.values() if built_in_background(spec) == bg), None)
    if match is not None:
        paint_theme_slots(page, match["theme"], bg)
    else:
        paint_theme_slots(page, paint_theme_canvas(ft.Theme(), bg), bg)


def paint_before_first_state(page: ft.Page, cached: dict | None) -> None:
    """Paints the provisional theme before the first page state is sent (TODO 60). Flet's before_main hook calls it
    while the client registers, after the client's platform and brightness are known, so the first route never paints
    Flutter's own default theme. `cached` is the previous run's splash colours (None on web and on a first launch).
    main() repeats the same mode choice, and paint_provisional_theme changes nothing once a theme is set."""
    if cached is not None:
        page.theme_mode = ft.ThemeMode.LIGHT if cached["light"] else ft.ThemeMode.DARK
    else:
        page.theme_mode = ft.ThemeMode.LIGHT if page.platform_brightness == ft.Brightness.LIGHT else ft.ThemeMode.DARK
    paint_provisional_theme(page, cached)


_SPLASH_CACHE_NAME = ".splash_colors.json"


def splash_colors(page: ft.Page) -> tuple[str, str]:
    """(background, accent) the splash should paint for `page`'s current
    theme. The accent is deliberately the palette's own "yellow" rather than
    ft.Colors.PRIMARY: Dart can't reproduce Material's HCT-derived primary
    from a seed without running that algorithm itself, but a literal hex is
    something launcher.py's Dart loading screen renders identically."""
    bg = page.bgcolor or (SPLASH_BG_LIGHT if page.theme_mode == ft.ThemeMode.LIGHT else SPLASH_BG_DARK)
    return bg, accents(page).get("yellow") or ft.Colors.PRIMARY


def _splash_cache_path() -> str:
    """Where the resolved splash colors are cached for the *next* cold start.

    This exists because the colors have to be readable *synchronously*.
    main.py must paint before it awaits anything (Flet drops its own loading
    screen the moment the client registers, so any await before the first
    paint is an empty screen — see main()'s comment), but the theme itself
    lives in SharedPreferences, reachable only through an awaited round-trip
    to that client. Painting the fallback theme and correcting it afterwards
    isn't a way out: Flutter's MaterialApp *animates* a theme change, so the
    correction becomes a ~300ms cross-fade of the whole screen, which is
    precisely the "it reloads the loading screen" artifact this avoids.

    `flet run` exports FLET_APP_STORAGE_DATA; packaged mobile builds export
    nothing, so those fall back to the unpacked app directory, which is
    app-private, writable, and survives restarts.
    """
    base = os.environ.get("FLET_APP_STORAGE_DATA") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, _SPLASH_CACHE_NAME)


# Written off the UI loop: a busy disk held it for 13 s. One thread, so two
# quick theme changes are written in order.
_splash_writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="splash-cache")


def cache_splash_colors(page: ft.Page) -> Future | None:
    """Record what the splash should paint on the next cold start. Called on
    every theme apply, so the cache tracks the theme rather than going stale
    the first time the user changes it. Returns the pending write (or
    delete, for a theme the splash can't paint). None and no file on web: every visitor would share
    the file, so main.py doesn't read it there either."""
    if page.web:
        return None
    bg, accent = splash_colors(page)
    light = page.theme_mode == ft.ThemeMode.LIGHT
    if not (isinstance(bg, str) and bg.startswith("#")):
        # ft.Colors enums are str subclasses but their values are not hex literals, and Dart can't paint them. The
        # file of the previous theme goes, or the next start would paint that one.
        return _splash_writer.submit(_delete_splash_cache, _splash_cache_path())
    if not (isinstance(accent, str) and accent.startswith("#")):
        # A named accent (Midnight's, or a Material colour) has no hex for Dart: the boot screen and the splash both
        # paint the neutral grey for it. Caching without it made Midnight's next cold start paint the signed-out look.
        accent = _NEUTRAL_ACCENT_LIGHT if light else _NEUTRAL_ACCENT_DARK
    # a look that follows the OS is only right while the OS keeps its brightness: see splash_cache_for
    payload = {"bg": bg, "accent": accent, "light": light, "follows_os": getattr(page, "_renar_follows_os", False)}
    return _splash_writer.submit(_write_splash_cache, _splash_cache_path(), payload)


# The neutral accent of the boot screen (boot_screen.dart's fallback for a theme with no hex accent), by brightness.
_NEUTRAL_ACCENT_LIGHT = "#757575"
_NEUTRAL_ACCENT_DARK = "#bdbdbd"


def _write_splash_cache(path: str, payload: dict) -> None:
    # Written beside it and swapped in, so an app killed mid-write never
    # leaves a half-written file behind.
    partial = path + ".new"
    try:
        with open(partial, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        os.replace(partial, path)
    except OSError:
        # Non-fatal: the next cold start just falls back to the generic
        # look, exactly as it did before this cache existed.
        _log.warning("could not cache splash colors — next cold start falls back to defaults", exc_info=True)


def _delete_splash_cache(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        _log.debug("no cached splash colors to delete")
    except OSError:
        _log.warning("could not delete the cached splash colors of the previous theme", exc_info=True)


def cached_splash_colors() -> dict | None:
    """The previous run's splash colors, or None on a first-ever launch (or
    anything unreadable). Callers fall back to the OS brightness."""
    try:
        with open(_splash_cache_path(), encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        _log.warning("could not read cached splash colors — falling back to defaults", exc_info=True)
        return None
    if not isinstance(data, dict) or not isinstance(data.get("bg"), str) or not isinstance(data.get("accent"), str):
        _log.warning("cached splash colors are malformed — falling back to defaults")
        return None
    return data


def fit_splash_cache(page: ft.Page, cached: dict | None) -> dict | None:
    """`cached` (the previous run's splash colours) when it still fits `page`; None when it was the signed-out look
    that follows the OS and the OS has changed brightness since. Painting that showed a light frame between the dark
    boot screen and a dark sign-in screen."""
    if cached is not None and cached.get("follows_os"):
        light_os = page.platform_brightness == ft.Brightness.LIGHT
        if bool(cached.get("light")) != light_os:
            return None
    return cached


def _shift(hex_color: str, toward: str, amount: float) -> str:
    """Blend `hex_color` toward `toward` by `amount` (0-1). ValueError if either colour is not hex."""
    r, g, bl = (
        start + (end - start) * amount for start, end in zip(hex_channels(hex_color), hex_channels(toward), strict=True)
    )
    return f"#{round(r):02x}{round(g):02x}{round(bl):02x}"


def surface_colors(page: ft.Page) -> tuple[str, str]:
    """(bgcolor, text_color) for a themed, visibly-elevated banner surface.
    Computed directly from the active theme's own data rather than passed as
    an ft.Colors.* token — SnackBar in this Flet/Flutter version doesn't
    reliably inherit the page's custom ColorScheme roles (PRIMARY_CONTAINER
    etc. silently fall back to Flutter's stock Material baseline instead),
    so a literal, always-current hex value has to be computed here and
    passed in directly. Uses the primary_container role (not
    surface_container_highest) since a banner needs to visibly stand out
    from the page behind it, not blend into it."""
    custom = get_custom_theme(page)
    if custom is not None:
        return _custom_surface(custom)
    return _builtin_surface(get_theme(page))


def _custom_surface(custom: dict) -> tuple[str, str]:
    """A custom theme's banner surface: its seed shifted toward the opposite pole, and the text colour on it."""
    # a seed-only ft.Theme (same shape as Nord/Dracula/etc.) never
    # populates .color_scheme itself — Flet derives it internally — so
    # this always falls through to the computed-shift branch below
    light = custom["mode"] == "light"
    bg = _shift(custom["seed_color"], "#000000" if light else "#ffffff", 0.2)
    # the seed can be any color: a black-seeded light theme or a
    # white-seeded dark one needs the other text color
    return bg, contrast_on(bg)


def _builtin_surface(name: str) -> tuple[str, str]:
    """A built-in theme's banner surface: its primary container when the theme sets one, else a shifted background."""
    spec = THEMES.get(name) or THEMES[DEFAULT_THEME]
    scheme = spec["theme"].color_scheme
    if scheme is not None and scheme.primary_container and scheme.on_primary_container:
        return scheme.primary_container, scheme.on_primary_container
    light = spec["mode"] == ft.ThemeMode.LIGHT
    base = spec["bgcolor"] or ("#fffbfe" if light else "#141218")
    bg = _shift(base, "#000000" if light else "#ffffff", 0.2)
    return bg, ("#000000" if light else "#ffffff")


async def apply_theme(page: ft.Page, name: str) -> None:
    """Show built-in theme `name` and save it as this device's choice (`show_theme` shows it without saving)."""
    show_theme(page, name)
    # a pick counts for this session even if saving it fails below, so
    # match_signed_out_theme never swaps it out on the next screen
    page._renar_theme_chosen = True
    try:
        prefs = ft.SharedPreferences()
        await prefs.set(THEME_KEY, name)
        await prefs.remove(CUSTOM_THEME_KEY)  # mutually exclusive with a custom theme, see above
    except Exception:
        # theme still applies this session; it just won't persist
        _log.warning("could not save theme preference", exc_info=True)


def show_theme(page: ft.Page, name: str) -> None:
    """Put built-in theme `name` on screen without saving it — the part of
    apply_theme() that needs no await, so a sync route handler can use it
    (see match_signed_out_theme)."""
    from .text_follow import follow_text_shades, snapshot_text

    before_text = snapshot_text(page)  # the text shades the open screens were drawn with
    spec = THEMES.get(name) or THEMES[DEFAULT_THEME]
    resolved_name = name if name in THEMES else DEFAULT_THEME
    page._renar_theme = resolved_name
    page._renar_custom_theme = None  # a built-in theme is mutually exclusive with a custom one
    page.theme_mode = spec["mode"]
    paint_theme_slots(page, spec["theme"], theme_background(page))
    from . import sync_logo_theme

    sync_logo_theme(page)
    # Desktop window/taskbar icon uses the selected theme's own background
    # color as its tile, not a generic dark/light binary — falls back to the
    # plain dark/light icon if a theme has no dedicated one generated yet.
    # Windows only accepts .ico here; a .png is silently ignored.
    themed_icon = os.path.join(_ASSETS, f"icon-theme-{resolved_name}.ico")
    fallback_icon = _ICON_LIGHT if spec["mode"] == ft.ThemeMode.LIGHT else _ICON_DARK
    page.window.icon = themed_icon if os.path.isfile(themed_icon) else fallback_icon
    # A bare page.update() doesn't reliably flush a changed window.icon on
    # its own — the taskbar icon would only catch up on the next unrelated
    # full-page rebuild (e.g. navigating to another view). Updating the
    # Window control directly forces that flush immediately. Skipped during
    # the very first apply_theme() call at startup, before the page has
    # rendered anything and window isn't mounted yet — that initial icon
    # goes out with the page's own first render regardless.
    if page.window.parent is not None:
        page.window.update()
    follow_text_shades(page, before_text)
    # Unconditional, not gated on `save`: this cache is what the *next* cold
    # start paints its splash with before it can await anything, so it has to
    # track the theme actually on screen — including the save=False apply
    # load_saved_theme() does at startup, which is the only one a user who
    # never changes theme again would ever get.
    cache_splash_colors(page)
    # The Android system splash (TODO 60): Android 13+ paints this theme's own style from the next cold start.
    from .system_splash import show_splash_style, splash_style_for

    show_splash_style(page, splash_style_for(page, resolved_name))


# Signed-out screens (sign in, register, confirm e-mail) on a device where
# nobody has picked a theme yet follow the OS: Gruvbox light on a light
# system, Gruvbox soft (the default) on a dark one. Only the look of those
# screens — it isn't a theme choice, so it's never saved and the premium
# gate on picking Gruvbox light doesn't apply. Once signed in, the default
# comes back. A theme someone did pick on this device always wins.
SIGNED_OUT_LIGHT_THEME = "gruvbox_light"


def is_light_theme(page: ft.Page) -> bool:
    """The active theme's brightness: a light theme, or the system's light mode when the theme follows it."""
    if page.theme_mode == ft.ThemeMode.SYSTEM:
        return page.platform_brightness == ft.Brightness.LIGHT
    return page.theme_mode == ft.ThemeMode.LIGHT


def theme_background(page: ft.Page) -> str:
    """The background every screen paints on `page`: the active theme's own `bgcolor`, or for a theme without one (the
    seed-only built-ins and every custom theme) the splash fallback of its brightness. The boot screen paints the same
    colours (launcher._theme_splash_table), so a cold start keeps one background from boot to the first screen."""
    custom = get_custom_theme(page)
    spec_bg = None if custom is not None else (THEMES.get(get_theme(page)) or THEMES[DEFAULT_THEME])["bgcolor"]
    return spec_bg or (SPLASH_BG_LIGHT if is_light_theme(page) else SPLASH_BG_DARK)


def themed_view(page: ft.Page, **kwargs) -> ft.View:
    """An ft.View painted with `theme_background` and kept in step with the theme on a switch, without rebuilding the
    screen (so nothing typed is lost). page.bgcolor alone only reaches the view on screen when it is set, so a view
    built later would fall back to the theme's tonal surface; every screen is built through this instead."""
    from . import follow_theme

    view = ft.View(bgcolor=theme_background(page), **kwargs)
    follow_theme(page, view, theme_background, "bgcolor")
    return view


def theme_was_chosen(page: ft.Page) -> bool:
    """True when this device has a saved built-in or custom theme (set by
    load_saved_theme at startup and by every saving apply)."""
    return getattr(page, "_renar_theme_chosen", False)


class Session(Enum):
    """Which screen the theme is chosen for: signed in, signed out, or the first-run welcome tour (signed in, but it
    follows the OS like the signed-out screens until a theme is chosen)."""

    SIGNED_IN = "in"
    SIGNED_OUT = "out"
    ONBOARDING = "onboarding"


# Sessions whose screens follow the OS light/dark when no theme was chosen on this device.
_FOLLOWS_OS = (Session.SIGNED_OUT, Session.ONBOARDING)


def match_signed_out_theme(page: ft.Page, session: Session) -> bool:
    """Show the theme the screen about to be built should have: the OS-matched
    Gruvbox while signed out or on the welcome tour, the default once signed
    in. Does nothing when a theme was chosen on this device. Returns True when
    the theme changed, so the caller knows the views on screen need rebuilding."""
    follows_os = session in _FOLLOWS_OS and not theme_was_chosen(page)
    follow_changed = getattr(page, "_renar_follows_os", False) != follows_os
    page._renar_follows_os = follows_os  # read by cache_splash_colors: see fit_splash_cache
    if theme_was_chosen(page):
        return False
    from .boot_look import remember_boot_look

    remember_boot_look(page, session in _FOLLOWS_OS)
    light_os = page.platform_brightness == ft.Brightness.LIGHT
    wanted = SIGNED_OUT_LIGHT_THEME if light_os and session in _FOLLOWS_OS else DEFAULT_THEME
    if get_theme(page) == wanted:
        if follow_changed:  # the same theme, but whether it follows the OS changed: the next start must know
            cache_splash_colors(page)
            from .system_splash import show_splash_style, splash_style_for

            show_splash_style(page, splash_style_for(page, wanted))
        return False
    show_theme(page, wanted)
    return True


def show_custom_theme(page: ft.Page, spec: dict) -> None:
    """Put a user-built custom theme on screen without saving it (see build_theme_from_palette). Unlike show_theme,
    `spec` isn't looked up in THEMES — it's the full palette dict (as returned by POST/GET /custom-themes), stored on
    the page so accents()/surface_colors() can read it back."""
    from .text_follow import follow_text_shades, snapshot_text

    before_text = snapshot_text(page)
    page._renar_theme = None
    page._renar_custom_theme = spec
    page.theme_mode = ft.ThemeMode.LIGHT if spec["mode"] == "light" else ft.ThemeMode.DARK
    paint_theme_slots(page, build_theme_from_palette(spec), theme_background(page))
    from . import sync_logo_theme

    sync_logo_theme(page)
    fallback_icon = _ICON_LIGHT if spec["mode"] == "light" else _ICON_DARK
    page.window.icon = fallback_icon  # custom themes have no dedicated taskbar icon
    if page.window.parent is not None:
        page.window.update()
    follow_text_shades(page, before_text)
    cache_splash_colors(page)  # see the same call in apply_theme
    from .system_splash import custom_style_name, show_splash_style

    show_splash_style(page, custom_style_name(spec))  # TODO 60: the nearest built-in's splash style


async def apply_custom_theme(page: ft.Page, spec: dict) -> None:
    """Show a custom theme and save it as this device's choice (`show_custom_theme` shows it without saving)."""
    show_custom_theme(page, spec)
    page._renar_theme_chosen = True  # see the same line in apply_theme
    try:
        prefs = ft.SharedPreferences()
        await prefs.set(CUSTOM_THEME_KEY, json.dumps(spec))
    except Exception:
        _log.warning("could not save custom theme preference", exc_info=True)


async def revert_to_last_theme(page: ft.Page) -> None:
    """Deselect the currently-applied custom theme and switch back to
    whichever built-in theme was selected before it.

    apply_custom_theme never touches THEME_KEY (only apply_theme writes it),
    so it still holds the last built-in theme the user explicitly picked —
    reading it back here is enough to "undo" a custom theme without having
    to track a separate previous-theme value."""
    try:
        prefs = ft.SharedPreferences()
        name = await prefs.get(THEME_KEY) or DEFAULT_THEME
    except Exception:
        _log.warning("could not read previous theme preference — using default", exc_info=True)
        name = DEFAULT_THEME
    await apply_theme(page, name)


async def list_custom_themes() -> list[dict]:
    """Every custom theme the user has built, newest first. Degrades to []
    on any failure — a missing/unreadable list and a corrupted one (e.g.
    malformed stored JSON) are the same "nothing usable here" case to every
    caller, so `json.loads` is inside the same try as the read: a caller
    left awaiting this with no except of its own (as custom_themes_view.py's
    load() used to) must never see an unhandled exception here, since that
    silently kills the coroutine and leaves the page stuck on its spinner."""
    try:
        return await _read_custom_themes_list()
    except Exception:
        _log.warning("could not read custom themes list", exc_info=True)
        return []


async def _read_custom_themes_list() -> list[dict]:
    """Like list_custom_themes(), but raises: what adds to the list and writes
    it back must not take a failed read for an empty list, which would delete
    every theme the user built."""
    raw = await ft.SharedPreferences().get(CUSTOM_THEMES_LIST_KEY)
    return json.loads(raw) if raw else []


async def _write_custom_themes_list(themes: list[dict]) -> None:
    prefs = ft.SharedPreferences()
    await prefs.set(CUSTOM_THEMES_LIST_KEY, json.dumps(themes))


async def save_custom_theme(spec: dict) -> dict:
    """Create or update a locally-saved custom theme. A `spec` with an "id"
    replaces that entry in place (full replacement, not a per-field merge —
    the caller always sends the complete spec); without one, it's a new
    theme and gets the next free local id, inserted at the front to match
    the old server ordering (newest first)."""
    themes = await _read_custom_themes_list()
    if spec.get("id") is not None:
        theme = dict(spec)
        themes = [theme if t["id"] == theme["id"] else t for t in themes]
    else:
        theme = {**spec, "id": max((t["id"] for t in themes), default=0) + 1}
        themes = [theme, *themes]
    await _write_custom_themes_list(themes)
    return theme


async def delete_custom_theme(theme_id: int) -> None:
    themes = [t for t in await _read_custom_themes_list() if t["id"] != theme_id]
    await _write_custom_themes_list(themes)


async def load_saved_theme(page: ft.Page) -> str:
    try:
        prefs = ft.SharedPreferences()
        custom_raw = await prefs.get(CUSTOM_THEME_KEY)
        if custom_raw:
            spec = json.loads(custom_raw)
            show_custom_theme(page, spec)
            page._renar_theme_chosen = True
            return DEFAULT_THEME
        saved = await prefs.get(THEME_KEY)
    except Exception:
        _log.warning("could not read saved theme — using default", exc_info=True)
        saved = None
    page._renar_theme_chosen = saved is not None
    name = saved or DEFAULT_THEME
    show_theme(page, name)
    return name
