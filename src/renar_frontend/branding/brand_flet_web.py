#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.256058
Revised: 2026/12/07 17:22:54.932825

Copy the app icons over flet_web's defaults (favicon, PWA icons, splash).

Runs automatically on app start (see main.py), so a flet upgrade or a
fresh venv can't bring the Flet logo back. Can also be run by hand:
`uv run python src/renar_frontend/branding/brand_flet_web.py`
"""

import json
import logging
import os
import re
import shutil

_log = logging.getLogger(__name__)

ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")

COPIES = [
    ("favicon.png", "favicon.png"),
    ("favicon-light.png", "favicon-light.png"),
    ("icon-192.png", os.path.join("icons", "icon-192.png")),
    ("icon-512.png", os.path.join("icons", "icon-512.png")),
    ("icon-maskable-192.png", os.path.join("icons", "icon-maskable-192.png")),
    ("icon-maskable-512.png", os.path.join("icons", "icon-maskable-512.png")),
    ("icon-monochrome.png", os.path.join("icons", "icon-monochrome.png")),
    ("apple-touch-icon.png", os.path.join("icons", "apple-touch-icon-192.png")),
    # Animated PNG (APNG) — browsers sniff the file signature, not the
    # extension, so this plays as a spinning mark instead of a static frame.
    ("loading-animation.png", os.path.join("icons", "loading-animation.png")),
]

MANIFEST = dict(name="Renar", short_name="Renar", theme_color="#180D36", background_color="#180D36")

# Android's adaptive-icon "monochrome" purpose: the launcher recolors this
# single-color glyph to match the phone's theme/wallpaper (Material You).
# It's additive — browsers that don't understand "monochrome" keep using the
# maskable/plain icons already listed, so this is safe to always add.
MONOCHROME_ICON = {
    "src": "icons/icon-monochrome.png",
    "sizes": "512x512",
    "type": "image/png",
    "purpose": "monochrome",
}

# Two <link rel="icon"> tags gated on prefers-color-scheme so the browser-tab
# favicon (and installed-PWA taskbar/dock icon on platforms that resolve it
# from these tags rather than the manifest) follows the OS light/dark theme.
_FAVICON_BLOCK = """<!-- Favicon -->
  <link rel="icon" type="image/png" href="favicon-light.png" media="(prefers-color-scheme: light)" />
  <link rel="icon" type="image/png" href="favicon.png" media="(prefers-color-scheme: dark)" />
  <link rel="icon" type="image/png" href="favicon.png" />"""


def _same_bytes(a: str, b: str) -> bool:
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == fb.read()
    except OSError:
        _log.info("could not compare %s with %s: copying it", a, b, exc_info=True)
        return False


def brand() -> bool:  # noqa: PLR0914, PLR0915 until BACKLOG B45 splits it
    """Overwrite flet_web's default images/manifest in site-packages.

    Idempotent: only writes what differs. Returns True if anything changed.
    """
    import flet_web

    web = os.path.join(os.path.dirname(flet_web.__file__), "web")
    changed = False

    for src, dst in COPIES:
        src, dst = os.path.join(ASSETS, src), os.path.join(web, dst)
        if not _same_bytes(src, dst):
            shutil.copyfile(src, dst)
            changed = True

    manifest_path = os.path.join(web, "manifest.json")
    with open(manifest_path) as f:
        old_manifest_text = f.read()
        manifest = json.loads(old_manifest_text)
    icons = manifest.setdefault("icons", [])
    if MONOCHROME_ICON not in icons:
        icons.append(MONOCHROME_ICON)
    manifest.update(MANIFEST)
    new_manifest_text = json.dumps(manifest, indent=2)
    if new_manifest_text != old_manifest_text:
        with open(manifest_path, "w") as f:
            f.write(new_manifest_text)
        changed = True

    index_path = os.path.join(web, "index.html")
    with open(index_path, encoding="utf-8") as f:
        index_html = f.read()
    patched_html = re.sub(
        r"<!-- Favicon -->\n(?:.*\n)*?(?=\n  <title>)",
        _FAVICON_BLOCK + "\n",
        index_html,
    )
    if patched_html != index_html:
        with open(index_path, "w", encoding="utf-8") as f:
            f.write(patched_html)
        changed = True
    elif _FAVICON_BLOCK not in patched_html:
        # not already ours, and nothing matched to replace: flet_web's own
        # markup changed, so its default favicon stays — say so, rather than
        # letting the caller report the build as "already branded"
        _log.warning("flet_web's index.html has no favicon block to replace: its default favicon stays")

    return changed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _log.info("flet_web branded as Renar" if brand() else "flet_web already branded")
