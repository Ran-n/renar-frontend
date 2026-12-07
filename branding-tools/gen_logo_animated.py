#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:42:12.832656
Revised: 2026/12/07 16:22:35.953987

Generates an animated (spinning) version of the Renar spiral mark.

Renders one rotation of the same geometry gen_logo.py uses (the whole mark
rigidly spinning about its own center, rings included) as a PNG frame
sequence, then hands off to logo_video.assemble() for the ffmpeg encode.
Requires ffmpeg on PATH.
"""

import math
import os
import shutil
import sys
import tempfile

from gen_logo import (
    DOT,
    DOT_LIGHT,
    INK_BG,
    LIGHT_BG,
    MARK,
    MARK_LIGHT,
    RING,
    RING_LIGHT,
    STANDARD,
    TRANSPARENT,
    render,
)
from logo_video import FPS, assemble

OUT = os.path.join(os.path.dirname(__file__), "logo_out", "animated")
os.makedirs(OUT, exist_ok=True)

SIZE = 256
DURATION_S = 2.4  # one full rotation
FRAMES = round(FPS * DURATION_S)


# Size reason: over the limits until BACKLOG B67 splits it.
def render_frames(frames_dir, mark, ring, dot, bg):
    for i in range(FRAMES):
        rot = 2 * math.pi * (i / FRAMES)
        img = render(SIZE, {**STANDARD, "rot": rot}, mark, ring, dot, bg, rounded=False)
        img.save(os.path.join(frames_dir, f"f{i:04d}.png"))


def main():
    if shutil.which("ffmpeg") is None:
        sys.exit("ffmpeg not found on PATH")

    jobs = [
        ("spin-dark", MARK, RING, DOT, INK_BG, False),
        ("spin-light", MARK_LIGHT, RING_LIGHT, DOT_LIGHT, LIGHT_BG, False),
        ("spin-transparent-dark", MARK, RING, DOT, TRANSPARENT, True),
        (
            "spin-transparent-light",
            MARK_LIGHT,
            RING_LIGHT,
            DOT_LIGHT,
            TRANSPARENT,
            True,
        ),
    ]
    for name, mark, ring, dot, bg, transparent in jobs:
        with tempfile.TemporaryDirectory() as frames_dir:
            render_frames(frames_dir, mark, ring, dot, bg)
            assemble(frames_dir, OUT, name, transparent)
        sys.stdout.write(f"wrote {name}.*\n")


if __name__ == "__main__":
    main()
