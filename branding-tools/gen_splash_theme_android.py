#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 07:47:06.778207
Revised: 2026/12/22 15:14:04.622017

Generates the Android system splash resources of the flet_splash_theme extension (TODO 60):

- `res/values/renar_splash_themes.xml`: one splash style per built-in theme in THEMES (branding/themes.py), plus the
  follow-OS style's light version, and `res/values-night/renar_splash_themes.xml` with its dark version, from
  branding/system_splash.py's android_styles_xml(). Generated, never edited, so it can't drift from THEMES; the
  unit test tests/test_system_splash_resources.py fails when the checked-in file is out of date.
- `res/raw/keep.xml`: the resource shrinker's keep list for the splash styles and icons (android_keep_xml()). Release
  builds shrink resources, and these are only found by name at run time, so without it the styles are dropped.
- `res/drawable-<density>/renar_splash_icon_light.png` and `renar_splash_icon_dark.png`: the splash icon for a
  light and for a dark theme. The icon is by the theme's brightness, not the OS's: Android's own `-night` icon
  follows the OS, so a light theme under OS dark would get the pale mark on a light background. The pixels are
  Flet's own Android 12 splash icon (flet_platform_assets.render_splash) of assets/splash_android.png and
  assets/splash_dark_android.png, the same artwork the app's `android12splash` is made from.

Run after changing THEMES or the splash artwork: `uv run python branding-tools/gen_splash_theme_android.py`.
"""

import logging
from pathlib import Path

from flet_platform_assets import render_splash
from PIL import Image

from renar_frontend.branding.system_splash import android_keep_xml, android_night_styles_xml, android_styles_xml

_log = logging.getLogger("gen_splash_theme_android")

ROOT = Path(__file__).resolve().parent.parent
RES = (
    ROOT
    / "flutter_packages"
    / "flet_splash_theme"
    / "src"
    / "flutter"
    / "flet_splash_theme"
    / "android"
    / "src"
    / "main"
    / "res"
)
ASSETS = ROOT / "src" / "renar_frontend" / "assets"
_ANDROID12_ICON = "android12splash.png"


def _artwork(name: str) -> Image.Image:
    return Image.open(ASSETS / name).convert("RGBA")


def _write_styles() -> None:
    for folder, text in (("values", android_styles_xml()), ("values-night", android_night_styles_xml())):
        styles = RES / folder / "renar_splash_themes.xml"
        styles.parent.mkdir(parents=True, exist_ok=True)
        styles.write_text(text, encoding="utf-8", newline="\n")
        _log.info("wrote %s", styles)


def _write_keep() -> None:
    keep = RES / "raw" / "keep.xml"
    keep.parent.mkdir(parents=True, exist_ok=True)
    keep.write_text(android_keep_xml(), encoding="utf-8", newline="\n")
    _log.info("wrote %s", keep)


def _write_icons() -> None:
    result = render_splash(_artwork("splash_android.png"), _artwork("splash_dark_android.png"), platform="android")
    for asset in result.assets:
        if not asset.relative_path.endswith(_ANDROID12_ICON):
            continue
        # `drawable-<density>/` is the light mark, `drawable-night-<density>/` the dark one.
        folder = Path(asset.relative_path).parent.name
        density = folder.rsplit("-", 1)[1]
        kind = "dark" if folder.startswith("drawable-night-") else "light"
        target = RES / f"drawable-{density}" / f"renar_splash_icon_{kind}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        # A flat-colour mark: 128 colours are visually the same and a sixth the size of the RGBA original.
        asset.image.quantize(colors=128, method=Image.Quantize.FASTOCTREE).save(target, format="PNG", optimize=True)
        _log.info("wrote %s", target)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _write_styles()
    _write_keep()
    _write_icons()


if __name__ == "__main__":
    main()
