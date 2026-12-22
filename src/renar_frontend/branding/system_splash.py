#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 07:47:06.673230
Revised: 2026/12/22 15:14:04.494297

The Android system splash follows the chosen theme (TODO 60).

Android draws its splash before any app code runs, from the activity's launch theme. On Android 13 and newer the
activity can name another splash style at run time (`Activity.getSplashScreen().setSplashScreenTheme`, done by the
flet_splash_theme extension). Each built-in theme has one style, `renar_splash_<key>`, generated from THEMES by
branding-tools/gen_splash_theme_android.py: its background is the theme's page background and its icon is the
light or dark mark of the theme's brightness. A custom theme has no style of its own. It paints the splash
background of its brightness, so it takes the built-in style whose background is nearest to that one.

Off Android, and on web, nothing here runs. Android 12 and older keep the fixed colours of pyproject.toml's
[tool.flet.splash], as does a first launch before any style was set.
"""

import logging
import math
from collections.abc import Mapping

import flet as ft

from .themes import (
    DEFAULT_THEME,
    SIGNED_OUT_LIGHT_THEME,
    SPLASH_BG_DARK,
    SPLASH_BG_LIGHT,
    THEMES,
    built_in_background,
)

_log = logging.getLogger(__name__)

# The style names the generated resources use. Flat and stable: the OS keeps the name it was given.
STYLE_PREFIX = "renar_splash_"
# The splash of screens that follow the OS (signed out, the welcome tour, with no theme chosen): Gruvbox light in
# `values/`, Gruvbox in `values-night/`, so Android itself picks the look of the OS at launch. A fixed style was the
# last run's look, so after the OS switched between light and dark the first frames showed the other one.
FOLLOW_OS_STYLE = f"{STYLE_PREFIX}follow_os"


def splash_style_for(page: ft.Page, theme_key: str) -> str:
    """The style for the screen now on show: the follow-OS one while it follows the OS, else the theme's own."""
    return FOLLOW_OS_STYLE if getattr(page, "_renar_follows_os", False) else builtin_style_name(theme_key)


# What the native side answers when the style is set, or when the OS is too old to use one: not a failure.
_EXPECTED_ANSWERS = frozenset({"applied", "unsupported"})
# The style last sent to the native side, kept on the page so an unchanged theme isn't sent again.
_SENT_ATTR = "_renar_splash_style_sent"


def builtin_style_name(key: str) -> str:
    """The splash style of built-in theme `key`."""
    return f"{STYLE_PREFIX}{key}"


def is_android(page: ft.Page) -> bool:
    """Whether `page` runs in the Android app (apk or aab), not in a phone's browser."""
    return not page.web and page.platform == ft.PagePlatform.ANDROID


def _is_light(mode: object) -> bool:
    # THEMES hold ft.ThemeMode members, custom theme specs hold the plain strings "light" and "dark".
    return mode in (ft.ThemeMode.LIGHT, "light")


def builtin_palette(themes: Mapping[str, dict] = THEMES) -> dict[str, tuple[str, bool]]:
    """{key: (background, is_light)} of every built-in theme, the background it paints (`built_in_background`)."""
    return {key: (built_in_background(spec), _is_light(spec["mode"])) for key, spec in themes.items()}


def _linear(channel: float) -> float:
    """An sRGB channel in 0-1 with the gamma curve removed."""
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def _cube_root(value: float) -> float:
    return math.copysign(abs(value) ** (1 / 3), value)


def oklab(hex_color: str) -> tuple[float, float, float]:
    """OKLab coordinates (Björn Ottosson, 2020; public domain) of a "#rrggbb" colour: a perceptually uniform space,
    so the Euclidean distance between two points is a fair measure of how different two colours look."""
    red, green, blue = (_linear(int(hex_color.lstrip("#")[i : i + 2], 16) / 255) for i in (0, 2, 4))
    long_ = _cube_root(0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue)
    medium = _cube_root(0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue)
    short = _cube_root(0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue)
    lightness = 0.2104542553 * long_ + 0.7936177850 * medium - 0.0040720468 * short
    green_red = 1.9779984951 * long_ - 2.4285922050 * medium + 0.4505937099 * short
    blue_yellow = 0.0259040371 * long_ + 0.7827717662 * medium - 0.8086757660 * short
    return lightness, green_red, blue_yellow


def color_distance(first: str, second: str) -> float:
    """How different two "#rrggbb" colours look: the Euclidean distance in OKLab."""
    return math.dist(oklab(first), oklab(second))


def nearest_builtin(background: str, light: bool, palette: Mapping[str, tuple[str, bool]]) -> str:
    """The key of the built-in whose background is nearest to `background` among the built-ins of the same
    brightness. A tie goes to the built-in listed first in THEMES."""
    candidates = {key: bg for key, (bg, is_light) in palette.items() if is_light == light}
    if not candidates:
        raise ValueError(f"no built-in theme is {'light' if light else 'dark'}")
    return min(candidates, key=lambda key: color_distance(background, candidates[key]))


def custom_style_name(spec: Mapping) -> str:
    """The splash style a custom theme takes: the one of the built-in whose background is nearest to the splash
    background the custom theme paints (`theme_background`), among the built-ins of its brightness."""
    light = _is_light(spec["mode"])
    background = SPLASH_BG_LIGHT if light else SPLASH_BG_DARK
    return builtin_style_name(nearest_builtin(background, light, builtin_palette()))


def _style_xml(name: str, background: str, light: bool) -> str:
    parent = "@android:style/Theme.Light.NoTitleBar" if light else "@android:style/Theme.Black.NoTitleBar"
    icon = "@drawable/renar_splash_icon_light" if light else "@drawable/renar_splash_icon_dark"
    return (
        f'    <style name="{name}" parent="{parent}">\n'
        '        <item name="android:forceDarkAllowed">false</item>\n'
        '        <item name="android:windowFullscreen">false</item>\n'
        '        <item name="android:windowDrawsSystemBarBackgrounds">false</item>\n'
        '        <item name="android:windowLayoutInDisplayCutoutMode">shortEdges</item>\n'
        f'        <item name="android:windowSplashScreenBackground">{background}</item>\n'
        f'        <item name="android:windowSplashScreenAnimatedIcon">{icon}</item>\n'
        # The window and status bar take the page colour and the icon brightness of the theme, with no
        # contrast check over the bar (unset, the bar was drawn 25% darker than the page; TODO 60 (b)).
        f'        <item name="android:windowBackground">{background}</item>\n'
        f'        <item name="android:statusBarColor">{background}</item>\n'
        f'        <item name="android:windowLightStatusBar">{str(light).lower()}</item>\n'
        '        <item name="android:enforceStatusBarContrast">false</item>\n'
        "    </style>\n"
    )


def _resources(styles: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!-- Written by branding-tools/gen_splash_theme_android.py from THEMES: change those, not this file. -->\n"
        "<resources>\n" + "".join(styles) + "</resources>\n"
    )


def android_styles_xml(palette: Mapping[str, tuple[str, bool]] | None = None) -> str:
    """The `values/renar_splash_themes.xml` resource file: one splash style per built-in theme, and the follow-OS
    style's light version (see FOLLOW_OS_STYLE)."""
    palette = palette or builtin_palette()
    styles = [_style_xml(builtin_style_name(key), bg, light) for key, (bg, light) in palette.items()]
    styles.append(_style_xml(FOLLOW_OS_STYLE, *palette[SIGNED_OUT_LIGHT_THEME]))
    return _resources(styles)


def android_night_styles_xml(palette: Mapping[str, tuple[str, bool]] | None = None) -> str:
    """The `values-night/renar_splash_themes.xml` resource file: the follow-OS style's dark version, which Android
    takes instead of the light one while the OS is dark."""
    palette = palette or builtin_palette()
    return _resources([_style_xml(FOLLOW_OS_STYLE, *palette[DEFAULT_THEME])])


def android_keep_xml() -> str:
    """The `raw/keep.xml` resource file. Release builds shrink resources (R8): a style or icon that nothing names in
    the code is dropped, and these are only ever looked up by name (`getIdentifier` in FletSplashThemePlugin.kt), so
    without this file no theme's splash style would exist in the APK."""
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!-- Written by branding-tools/gen_splash_theme_android.py: change that, not this file. -->\n"
        '<resources xmlns:tools="http://schemas.android.com/tools"\n'
        f'    tools:keep="@style/{STYLE_PREFIX}*,@drawable/renar_splash_icon_*" />\n'
    )


def show_splash_style(page: ft.Page, style: str) -> None:
    """Make `style` the Android system splash from the next cold start on, and now. Sync, so show_theme() can call
    it. Does nothing off Android, and sends nothing when `style` is the one last sent."""
    if not is_android(page) or getattr(page, _SENT_ATTR, None) == style:
        return
    setattr(page, _SENT_ATTR, style)
    page.run_task(_send_style, page, style)


async def _send_style(page: ft.Page, style: str) -> None:
    try:
        from flet_splash_theme import SplashTheme
    except ImportError:
        _log.warning("the splash theme extension is missing; the system splash keeps its fixed colour", exc_info=True)
        return
    try:
        answer = await SplashTheme().set_style(style)
    except Exception:
        _log.warning("could not set the system splash style %s", style, exc_info=True)
        _forget_sent(page, style)
        return
    if answer not in _EXPECTED_ANSWERS:
        _log.warning("the system splash style %s was not set: %s", style, answer)
        _forget_sent(page, style)


def _forget_sent(page: ft.Page, style: str) -> None:
    """A style the system did not take is no longer "the one last sent", so the next show_splash_style() sends it."""
    if getattr(page, _SENT_ATTR, None) == style:
        setattr(page, _SENT_ATTR, None)
