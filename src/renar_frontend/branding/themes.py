#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.814564
Revised: 2026/07/30 09:58:20.037124

App themes. Gruvbox dark is the default.
"""

import logging
import os

import flet as ft

_log = logging.getLogger(__name__)

THEME_KEY = "renar.theme"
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
GRUVBOX_SOFT = {
    "bg0": "#32302f",
    "bg1": "#45403d",
    "bg2": "#5a524d",
    "outline": "#6f645d",
}
GRUVBOX_MEDIUM = {
    "bg0": GRUVBOX["bg0"],
    "bg1": GRUVBOX["bg1"],
    "bg2": GRUVBOX["bg2"],
    "outline": GRUVBOX["bg2"],
}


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
            on_surface_variant=GRUVBOX["fg_dim"],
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
        "label": "Gruvbox (default)",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": GRUVBOX_MEDIUM["bg0"],
        "premium": False,
        "accents": {k: GRUVBOX[k] for k in ACCENT_KEYS},
        "theme": _gruvbox_dark_theme(GRUVBOX_MEDIUM),
    },
    "gruvbox_hard": {
        "label": "Gruvbox hard",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": GRUVBOX_HARD["bg0"],
        "premium": True,
        "accents": {k: GRUVBOX[k] for k in ACCENT_KEYS},
        "theme": _gruvbox_dark_theme(GRUVBOX_HARD),
    },
    "gruvbox_soft": {
        "label": "Gruvbox soft",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": GRUVBOX_SOFT["bg0"],
        "premium": True,
        "accents": {k: GRUVBOX[k] for k in ACCENT_KEYS},
        "theme": _gruvbox_dark_theme(GRUVBOX_SOFT),
    },
    "gruvbox_light": {
        "label": "Gruvbox light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": GRUVBOX_LIGHT["bg0"],
        "premium": True,
        "accents": {k: GRUVBOX_LIGHT[k] for k in ACCENT_KEYS},
        "theme": ft.Theme(
            color_scheme_seed=GRUVBOX_LIGHT["yellow"],
            color_scheme=ft.ColorScheme(
                primary=GRUVBOX_LIGHT["yellow"],
                on_primary=GRUVBOX_LIGHT["bg0"],
                primary_container=GRUVBOX_LIGHT["bg2"],
                on_primary_container=GRUVBOX_LIGHT["dark"],
                secondary=GRUVBOX_LIGHT["orange"],
                on_secondary=GRUVBOX_LIGHT["bg0"],
                tertiary=GRUVBOX_LIGHT["aqua"],
                surface=GRUVBOX_LIGHT["bg0"],
                on_surface=GRUVBOX_LIGHT["fg"],
                surface_container_highest=GRUVBOX_LIGHT["bg1"],
                on_surface_variant=GRUVBOX_LIGHT["fg_dim"],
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
    },
    "catppuccin": {
        "label": "Catppuccin mocha",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": CATPPUCCIN["bg"],
        "premium": True,
        "theme": ft.Theme(color_scheme_seed=CATPPUCCIN["purple"]),
        "accents": {k: CATPPUCCIN[k] for k in ACCENT_KEYS},
    },
}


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


def get_theme(page: ft.Page) -> str:
    return getattr(page, "_renar_theme", DEFAULT_THEME)


def accents(page: ft.Page) -> dict[str, str]:
    """Accent palette of the theme currently applied to `page`."""
    spec = THEMES.get(get_theme(page)) or THEMES[DEFAULT_THEME]
    return spec["accents"]


def _shift(hex_color: str, toward: str, amount: float) -> str:
    """Blend `hex_color` toward `toward` by `amount` (0-1)."""
    a = hex_color.lstrip("#")
    b = toward.lstrip("#")
    r, g, bl = (int(a[i : i + 2], 16) + (int(b[i : i + 2], 16) - int(a[i : i + 2], 16)) * amount for i in (0, 2, 4))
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
    spec = THEMES.get(get_theme(page)) or THEMES[DEFAULT_THEME]
    scheme = spec["theme"].color_scheme
    if scheme is not None and scheme.primary_container and scheme.on_primary_container:
        return scheme.primary_container, scheme.on_primary_container
    light = spec["mode"] == ft.ThemeMode.LIGHT
    base = spec["bgcolor"] or ("#fffbfe" if light else "#141218")
    bg = _shift(base, "#000000" if light else "#ffffff", 0.2)
    return bg, ("#000000" if light else "#ffffff")


async def apply_theme(page: ft.Page, name: str, save: bool = True) -> None:
    spec = THEMES.get(name) or THEMES[DEFAULT_THEME]
    resolved_name = name if name in THEMES else DEFAULT_THEME
    page._renar_theme = resolved_name
    page.theme = spec["theme"]
    page.theme_mode = spec["mode"]
    page.bgcolor = spec["bgcolor"]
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
    # If the confirm-email nudge (see views/ui.py's show_confirm_email_banner)
    # happens to still be on screen, recolor it in place — its colors are
    # computed once at construction (SnackBar doesn't pick up this app's
    # ColorScheme roles reactively), so a live theme switch would otherwise
    # leave it showing stale colors until the next login.
    from views.ui import refresh_confirm_email_banner_theme

    refresh_confirm_email_banner_theme(page)
    if save:
        try:
            await ft.SharedPreferences().set(THEME_KEY, name)
        except Exception:
            # theme still applies this session; it just won't persist
            _log.warning("could not save theme preference", exc_info=True)


async def load_saved_theme(page: ft.Page) -> str:
    try:
        name = await ft.SharedPreferences().get(THEME_KEY) or DEFAULT_THEME
    except Exception:
        _log.warning("could not read saved theme — using default", exc_info=True)
        name = DEFAULT_THEME
    await apply_theme(page, name, save=False)
    return name
