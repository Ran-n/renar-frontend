"""App themes. Gruvbox dark is the default."""
import flet as ft

THEME_KEY = "xoutaim.theme"
DEFAULT_THEME = "gruvbox"

_GRUVBOX = {
    "bg0": "#282828", "bg1": "#3c3836", "bg2": "#504945",
    "fg": "#ebdbb2", "fg_dim": "#a89984", "cream": "#fbf1c7",
    "yellow": "#fabd2f", "orange": "#fe8019", "red": "#fb4934",
    "green": "#b8bb26", "aqua": "#8ec07c", "blue": "#83a598",
}

THEMES: dict[str, dict] = {
    "gruvbox": {
        "label": "Gruvbox (default)",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": _GRUVBOX["bg0"],
        "theme": ft.Theme(
            color_scheme_seed=_GRUVBOX["yellow"],
            color_scheme=ft.ColorScheme(
                primary=_GRUVBOX["yellow"],
                on_primary=_GRUVBOX["bg0"],
                primary_container=_GRUVBOX["bg2"],
                on_primary_container=_GRUVBOX["cream"],
                secondary=_GRUVBOX["orange"],
                on_secondary=_GRUVBOX["bg0"],
                tertiary=_GRUVBOX["aqua"],
                surface=_GRUVBOX["bg0"],
                on_surface=_GRUVBOX["fg"],
                surface_variant=_GRUVBOX["bg1"],
                on_surface_variant=_GRUVBOX["fg_dim"],
                background=_GRUVBOX["bg0"],
                on_background=_GRUVBOX["fg"],
                error=_GRUVBOX["red"],
                outline=_GRUVBOX["bg2"],
            ),
        ),
    },
    "midnight": {
        "label": "Midnight violet",
        "mode": ft.ThemeMode.DARK,
        "bgcolor": None,
        "theme": ft.Theme(color_scheme_seed=ft.Colors.DEEP_PURPLE),
    },
    "light": {
        "label": "Light",
        "mode": ft.ThemeMode.LIGHT,
        "bgcolor": None,
        "theme": ft.Theme(color_scheme_seed=ft.Colors.DEEP_PURPLE),
    },
}


def apply_theme(page: ft.Page, name: str, save: bool = True) -> None:
    spec = THEMES.get(name) or THEMES[DEFAULT_THEME]
    page.theme = spec["theme"]
    page.theme_mode = spec["mode"]
    page.bgcolor = spec["bgcolor"]
    if save:
        try:
            page.client_storage.set(THEME_KEY, name)
        except Exception:
            pass


def load_saved_theme(page: ft.Page) -> str:
    try:
        name = page.client_storage.get(THEME_KEY) or DEFAULT_THEME
    except Exception:
        name = DEFAULT_THEME
    apply_theme(page, name, save=False)
    return name
