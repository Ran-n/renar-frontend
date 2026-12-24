#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 18:20:32.108709
Revised: 2026/12/24 01:00:40.011109

The README's screenshots (branding-tools/readme_screenshots.py): each SVG holds a light and a dark capture and follows
the reader's colour scheme, and the README shows every one of them.
"""

import base64
import importlib.util
import io
import re
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("readme_screenshots", ROOT / "branding-tools" / "readme_screenshots.py")
shots = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(shots)

_LOOK = re.compile(r'<g class="(light|dark)">.*?base64,([^"]+)"/></g>')


@pytest.mark.parametrize("shot", shots.SHOTS, ids=lambda shot: shot.name)
def test_a_screenshot_follows_the_colour_scheme(shot):
    text = (shots.OUT / f"{shot.name}.svg").read_text(encoding="utf-8")
    assert f"<title>{shot.title}</title>" in text
    assert "@media (prefers-color-scheme: dark)" in text
    brightness = {}
    for look, data in _LOOK.findall(text):
        capture = Image.open(io.BytesIO(base64.b64decode(data))).convert("L")
        brightness[look] = capture.getpixel((capture.width // 2, 2))
    assert brightness["light"] > 128 > brightness["dark"]


def test_looks_of_different_sizes_are_refused():
    with pytest.raises(ValueError, match="differ in size"):
        shots.svg(shots.SHOTS[0], Image.new("RGB", (8, 8)), Image.new("RGB", (8, 10)))


def test_the_readme_shows_every_screenshot():
    shown = set(re.findall(r"assets/screenshots/(\w+)\.svg", (ROOT / "README.md").read_text(encoding="utf-8")))
    assert shown == {shot.name for shot in shots.SHOTS} == {path.stem for path in shots.OUT.glob("*.svg")}
