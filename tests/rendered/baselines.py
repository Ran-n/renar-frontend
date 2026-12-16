#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:48.068659
Revised: 2026/12/10 12:41:09.578752

Reviewed baseline PNGs for the rendered desktop tests (`tests/rendered/baselines/`).

A capture matches its baseline when at most MAX_DIFF_RATIO of its pixels differ. A missing baseline fails the test; it
is written only when UPDATE_SNAPSHOTS=1, and then the new PNG must be looked at before it is committed.
"""

import os
from pathlib import Path

import pytest
from PIL import Image, ImageChops

BASELINE_DIR = Path(__file__).resolve().parent / "baselines"
MAX_DIFF_RATIO = 0.02
PIXEL_TOLERANCE = 32  # per pixel, luminance steps: anti-aliasing and sub-pixel repaint noise stay under this
UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"


def compare_to_baseline(name: str, current: Image.Image) -> None:
    path = BASELINE_DIR / f"{name}.png"
    if UPDATE:
        BASELINE_DIR.mkdir(parents=True, exist_ok=True)
        current.save(path)
        return
    if not path.exists():
        pytest.fail(f"no rendered baseline at {path} - run with UPDATE_SNAPSHOTS=1 and review the PNG")
    baseline = Image.open(path).convert("RGB")
    if baseline.size != current.size:
        pytest.fail(f"{name}: baseline is {baseline.size}, the capture is {current.size}")
    diff = ImageChops.difference(baseline, current).convert("L").point(lambda p: 255 if p > PIXEL_TOLERANCE else 0)
    ratio = diff.histogram()[255] / (diff.width * diff.height)
    if ratio > MAX_DIFF_RATIO:
        _save_actual(name, current)
    assert ratio <= MAX_DIFF_RATIO, (
        f"{name}: {ratio:.2%} of pixels differ from the baseline (budget {MAX_DIFF_RATIO:.0%}); "
        f"if the change is intended, re-run with UPDATE_SNAPSHOTS=1"
    )


def _save_actual(name: str, current: Image.Image) -> None:
    """When RENDERED_ACTUAL_DIR is set, a failing capture is kept there to look at (never in the repo)."""
    folder = os.environ.get("RENDERED_ACTUAL_DIR")
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        current.save(Path(folder) / f"{name}.png")
