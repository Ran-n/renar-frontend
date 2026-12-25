#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:49:09.143729
Revised: 2026/12/25 14:56:13.693387

Android's launch splash in the colours of the chosen theme, put into the Gradle project dx writes (build.py).

Android draws it before any of the app runs. From Android 13 on the app names the style of its next one
(SplashTheme.kt), so every built-in theme gets a style here, called after its page's colour: that is all the activity
is told, and a custom theme's page is always that of the built-in `light` or `midnight`. Before Android 13, and before
a theme is on screen for the first time, the splash is the app's own style, which follows the phone's mode; Android 12
is the first that draws the icon.

Both icons of the home screen open the app through another activity (launcher_icon.py), and Android leaves the icon out
of such a splash unless its style asks for it (`BEHAVIOUR`).

The icons in splash/ are Renar's mark on a light and on a dark page.
"""

import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICONS = HERE / "splash"
THEMES = HERE.parents[1] / "crates" / "model" / "theme" / "src" / "built_in.rs"
PREFIX = "renar_splash_"
XML = '<?xml version="1.0" encoding="utf-8"?>\n'

# the icon of the splash that follows the phone, for the app's own style (build.py)
ICON = "renar_splash_icon"

# the style item that keeps the icon on the splash, from Android 13 on
BEHAVIOUR = {"windowSplashScreenBehavior": "icon_preferred"}

# the release build drops what no code names, and these are only looked up by name
KEEP = (
    f'{XML}<resources xmlns:tools="http://schemas.android.com/tools"\n'
    f'    tools:keep="@style/{PREFIX}*,@drawable/{ICON}*" />\n'
)


def pages(source: str) -> dict[str, bool]:
    """Every built-in theme's page colour in built_in.rs's text, and whether that theme is light."""
    themes = source.count("    BuiltIn {\n")
    found = re.findall(r'light: (true|false),\s+premium: (?:true|false),\s+page: "#([0-9a-f]{6})"', source)
    if not found or len(found) != themes:
        raise SystemExit(f"{THEMES}: {themes} themes and {len(found)} page colours, its shape changed")
    return {page: light == "true" for light, page in found}


def style(page: str, light: bool) -> str:
    """The splash of the themes whose page is `page`."""
    parent, icon = ("Theme.Light", "light") if light else ("Theme.Black", "dark")
    items = {
        "forceDarkAllowed": "false",
        "windowFullscreen": "false",
        "windowDrawsSystemBarBackgrounds": "false",
        "windowLayoutInDisplayCutoutMode": "shortEdges",
        "windowSplashScreenBackground": f"#{page}",
        "windowSplashScreenAnimatedIcon": f"@drawable/{ICON}_{icon}",
        **BEHAVIOUR,
        "windowBackground": f"#{page}",
        "statusBarColor": f"#{page}",
        "windowLightStatusBar": str(light).lower(),
        "enforceStatusBarContrast": "false",
    }
    lines = "".join(f'        <item name="android:{name}">{value}</item>\n' for name, value in items.items())
    return f'    <style name="{PREFIX}{page}" parent="@android:style/{parent}.NoTitleBar">\n{lines}    </style>\n'


def add_splash(res: Path) -> None:
    """Puts the styles and their icons into the resources folder `res`. Safe to repeat."""
    styles = "".join(style(page, light) for page, light in pages(THEMES.read_text(encoding="utf-8")).items())
    files = {
        "values/renar_splash_themes.xml": f"{XML}<resources>\n{styles}</resources>\n",
        "values/renar_splash_icon.xml": _icon("light"),
        "values-night/renar_splash_icon.xml": _icon("dark"),
        "raw/keep.xml": KEEP,
    }
    for name, text in files.items():
        path = res / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    shutil.copytree(ICONS, res, dirs_exist_ok=True)


def _icon(mode: str) -> str:
    return f'{XML}<resources>\n    <drawable name="{ICON}">@drawable/{ICON}_{mode}</drawable>\n</resources>\n'
