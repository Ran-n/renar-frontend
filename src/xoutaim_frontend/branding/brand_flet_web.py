#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.256058
Revised: 2026/07/17 14:34:46.850520

Copy the app icons over flet_web's defaults (favicon, PWA icons, splash).

Runs automatically on app start (see main.py), so a flet upgrade or a
fresh venv can't bring the Flet logo back. Can also be run by hand:
`uv run python src/xoutaim_frontend/branding/brand_flet_web.py`
"""

import json
import os
import shutil

ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")

COPIES = [
    ("favicon.png", "favicon.png"),
    ("icon-192.png", os.path.join("icons", "icon-192.png")),
    ("icon-512.png", os.path.join("icons", "icon-512.png")),
    ("icon-maskable-192.png", os.path.join("icons", "icon-maskable-192.png")),
    ("icon-maskable-512.png", os.path.join("icons", "icon-maskable-512.png")),
    ("apple-touch-icon.png", os.path.join("icons", "apple-touch-icon-192.png")),
    ("icon-192.png", os.path.join("icons", "loading-animation.png")),
]

MANIFEST = dict(name="Xoutaim", short_name="Xoutaim", theme_color="#180D36", background_color="#180D36")


def _same_bytes(a: str, b: str) -> bool:
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def brand() -> bool:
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
        manifest = json.load(f)
    if manifest != {**manifest, **MANIFEST}:
        manifest.update(MANIFEST)
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)
        changed = True

    return changed


if __name__ == "__main__":
    print("flet_web branded as Xoutaim" if brand() else "flet_web already branded")
