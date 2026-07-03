"""Copy the app icons over flet_web's defaults (favicon, PWA icons, splash).

Run once after (re)installing flet: `uv run python brand_flet_web.py`
"""
import json
import os
import shutil

import flet_web

WEB = os.path.join(os.path.dirname(flet_web.__file__), "web")
ASSETS = os.path.join(os.path.dirname(__file__), "assets")

COPIES = [
    ("favicon.png", "favicon.png"),
    ("icon-192.png", os.path.join("icons", "icon-192.png")),
    ("icon-512.png", os.path.join("icons", "icon-512.png")),
    ("icon-maskable-192.png", os.path.join("icons", "icon-maskable-192.png")),
    ("icon-maskable-512.png", os.path.join("icons", "icon-maskable-512.png")),
    ("apple-touch-icon.png", os.path.join("icons", "apple-touch-icon-192.png")),
    ("icon-192.png", os.path.join("icons", "loading-animation.png")),
]

for src, dst in COPIES:
    shutil.copyfile(os.path.join(ASSETS, src), os.path.join(WEB, dst))

manifest_path = os.path.join(WEB, "manifest.json")
with open(manifest_path) as f:
    manifest = json.load(f)
manifest.update(name="Xoutaim", short_name="Xoutaim",
                theme_color="#180D36", background_color="#180D36")
with open(manifest_path, "w") as f:
    json.dump(manifest, f, indent=2)

print("flet_web branded as Xoutaim")
