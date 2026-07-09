#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.814564
Revised: 2026/07/07 13:25:29.814564

App themes. Gruvbox dark is the default.
"""

import logging

import flet as ft

_log = logging.getLogger(__name__)

THEME_KEY = "xoutaim.theme"
DEFAULT_THEME = "gruvbox"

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

THEMES: dict[str, dict] = {
    "gruvbox": {
        "label": "Gruvbox (default)",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": GRUVBOX["bg0"],
        "accents": {k: GRUVBOX[k] for k in ACCENT_KEYS},
        "theme": ft.Theme(
            color_scheme_seed=GRUVBOX["yellow"],
            color_scheme=ft.ColorScheme(
                primary=GRUVBOX["yellow"],
                on_primary=GRUVBOX["bg0"],
                primary_container=GRUVBOX["bg2"],
                on_primary_container=GRUVBOX["cream"],
                secondary=GRUVBOX["orange"],
                on_secondary=GRUVBOX["bg0"],
                tertiary=GRUVBOX["aqua"],
                surface=GRUVBOX["bg0"],
                on_surface=GRUVBOX["fg"],
                surface_variant=GRUVBOX["bg1"],
                on_surface_variant=GRUVBOX["fg_dim"],
                background=GRUVBOX["bg0"],
                on_background=GRUVBOX["fg"],
                error=GRUVBOX["red"],
                outline=GRUVBOX["bg2"],
            ),
        ),
    },
    "midnight": {
        "label": "Midnight violet",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": None,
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
    },
}


def accents(page: ft.Page) -> dict[str, str]:
    """Accent palette of the theme currently applied to `page`."""
    name = getattr(page, "_xoutaim_theme", DEFAULT_THEME)
    spec = THEMES.get(name) or THEMES[DEFAULT_THEME]
    return spec["accents"]


def apply_theme(page: ft.Page, name: str, save: bool = True) -> None:
    spec = THEMES.get(name) or THEMES[DEFAULT_THEME]
    page._xoutaim_theme = name if name in THEMES else DEFAULT_THEME
    page.theme = spec["theme"]
    page.theme_mode = spec["mode"]
    page.bgcolor = spec["bgcolor"]
    if save:
        try:
            page.client_storage.set(THEME_KEY, name)
        except Exception:
            # theme still applies this session; it just won't persist
            _log.warning("could not save theme preference", exc_info=True)


def load_saved_theme(page: ft.Page) -> str:
    try:
        name = page.client_storage.get(THEME_KEY) or DEFAULT_THEME
    except Exception:
        _log.warning("could not read saved theme — using default", exc_info=True)
        name = DEFAULT_THEME
    apply_theme(page, name, save=False)
    return name
