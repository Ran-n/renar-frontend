#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:41.926968
Revised: 2026/12/11 16:55:41.926968

The baseline comparison of the visual tests: the settled screenshot, the diff against `visual_baselines/` within the
2% budget, the UPDATE_SNAPSHOTS=1 re-recording, and the ink check of a band of the watch line. Not a test module.
"""

import io
import os
import time
from pathlib import Path

import pytest
from PIL import Image, ImageChops

BASELINE_DIR = Path(__file__).parent / "visual_baselines"
UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"
MAX_DIFF_RATIO = 0.02


def settled_png(page, seconds: float = 10) -> bytes:
    """The screenshot once two frames in a row match: a screen still loading its images under load is not the state
    the baseline shows."""
    deadline = time.monotonic() + seconds
    previous = page.screenshot()
    while time.monotonic() < deadline:
        page.wait_for_timeout(500)
        current = page.screenshot()
        if current == previous:
            return current
        previous = current
    return previous


def _blacked_out(image: Image.Image, boxes: tuple) -> Image.Image:
    """A copy of `image` with each (left, top, right, bottom) box painted black, so text that changes with the data
    (a count of accounts, say) is not compared."""
    masked = image.copy()
    for box in boxes:
        masked.paste((0, 0, 0), box)
    return masked


def compare_to_baseline(name: str, png_bytes: bytes, ignore: tuple = ()) -> None:
    path = BASELINE_DIR / f"{name}.png"
    current = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if UPDATE:
        path.parent.mkdir(parents=True, exist_ok=True)
        current.save(path)
        return
    if not path.exists():
        pytest.fail(f"no visual baseline at {path} — run with UPDATE_SNAPSHOTS=1 to create it")
    baseline = Image.open(path).convert("RGB")
    if ignore:
        baseline, current = _blacked_out(baseline, ignore), _blacked_out(current, ignore)
    if baseline.size != current.size:
        pytest.fail(f"{name}: baseline is {baseline.size}, current screenshot is {current.size}")
    diff = ImageChops.difference(baseline, current).convert("L").point(lambda p: 255 if p else 0)
    differing = diff.histogram()[255]
    ratio = differing / (diff.width * diff.height)
    assert ratio <= MAX_DIFF_RATIO, (
        f"{name}: {ratio:.2%} of pixels differ from the baseline (budget {MAX_DIFF_RATIO:.0%}) — "
        f"if intentional, re-run with UPDATE_SNAPSHOTS=1"
    )


def ink_in_band(png: bytes, top: int, bottom: int) -> int:
    """How many pixels of the band differ from the page background (read at the bottom-left corner)."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    background = image.getpixel((4, image.height - 4))
    band = image.crop((0, top, image.width, bottom))
    diff = ImageChops.difference(band, Image.new("RGB", band.size, background)).convert("L")
    return diff.point(lambda p: 255 if p > 40 else 0).histogram()[255]
