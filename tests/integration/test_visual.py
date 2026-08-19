#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:19:59.666454
Revised: 2026/08/19 12:15:26.273194

Visual regression: screenshot a known, static screen and diff it
pixel-by-pixel against a checked-in baseline PNG (tests/integration/
visual_baselines/). Flags an unintended rendering change (broken layout,
wrong theme colors, a control silently disappearing) that no DOM-based
assertion could see, since the canvas is a Flutter surface rendered to
<canvas>/WebGL rather than real DOM (see conftest.py's `page` fixture).

Deliberately loose (default 2% differing-pixel budget): font hinting and
anti-aliasing are not bit-identical across machines/GPUs, so this catches
gross regressions, not sub-pixel rendering noise. An intentional visual
change is accepted by re-running with UPDATE_SNAPSHOTS=1, which overwrites
the baseline for review in the same diff as the change that caused it.
"""

import io
import os
from pathlib import Path

import pytest
from PIL import Image, ImageChops

pytestmark = [pytest.mark.ui, pytest.mark.visual]

_BASELINE_DIR = Path(__file__).parent / "visual_baselines"
_UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"
_MAX_DIFF_RATIO = 0.02


def _compare_to_baseline(name: str, png_bytes: bytes) -> None:
    path = _BASELINE_DIR / f"{name}.png"
    current = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if _UPDATE:
        path.parent.mkdir(parents=True, exist_ok=True)
        current.save(path)
        return
    if not path.exists():
        pytest.fail(f"no visual baseline at {path} — run with UPDATE_SNAPSHOTS=1 to create it")
    baseline = Image.open(path).convert("RGB")
    if baseline.size != current.size:
        pytest.fail(f"{name}: baseline is {baseline.size}, current screenshot is {current.size}")
    diff = ImageChops.difference(baseline, current).convert("L").point(lambda p: 255 if p else 0)
    differing = diff.histogram()[255]
    ratio = differing / (diff.width * diff.height)
    assert ratio <= _MAX_DIFF_RATIO, (
        f"{name}: {ratio:.2%} of pixels differ from the baseline (budget {_MAX_DIFF_RATIO:.0%}) — "
        f"if intentional, re-run with UPDATE_SNAPSHOTS=1"
    )


def test_boot_screen_matches_baseline(page, live_web):
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    # Let any boot-time transition (splash -> login form) settle before
    # capturing — a screenshot mid-transition would never match either state.
    page.wait_for_timeout(1500)
    _compare_to_baseline("boot_screen", page.screenshot())
