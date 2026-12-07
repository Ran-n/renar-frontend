#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:41:57.117605
Revised: 2026/12/07 16:22:36.018237

Generates a "hand-drawn" reveal of the Renar spiral mark: the two orbit
rings are on screen from frame one, the central dot pops in, then the line
grows outward from the dot to the outer tip, then the whole thing holds
before looping.

Reuses gen_logo.py's exact geometry (the ribbon polygon, dot, rings) and
masks it with a growing round-capped stroke traced along the spiral's
centerline — so the reveal's leading edge is rounded, but everywhere the
mask has already passed, the ribbon's own tapered edge shows through
unchanged. Requires ffmpeg on PATH.
"""

import bisect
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
    SS,
    STANDARD,
    TRANSPARENT,
    build_geometry,
    smoothstep,
)
from logo_video import FPS, assemble
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "logo_out", "animated")
os.makedirs(OUT, exist_ok=True)

SIZE = 256

RING_HOLD_S = 0.35  # rings alone, visible from frame one
DOT_POP_S = 0.35  # the central dot growing in
DRAW_S = 1.8  # line growing from the dot to the tip
HOLD_S = 0.7  # everything fully visible before the loop resets
DOT_START_S = RING_HOLD_S
DRAW_START_S = RING_HOLD_S + DOT_POP_S
TOTAL_S = DRAW_START_S + DRAW_S + HOLD_S
FRAMES = round(FPS * TOTAL_S)


# Size reason: over the limits until BACKLOG B67 splits it.
def render_frame(size, mark_rgba, ring_rgba, dot_rgba, bg_rgba, t):  # noqa: PLR0914, PLR0915 until BACKLOG B67 splits it
    S = size * SS
    geom = build_geometry(S, **STANDARD)
    centerline = list(reversed(geom["centerline"]))  # dot (index 0) -> outer tip
    n = len(centerline)
    mask_width = geom["max_w"] * 1.6

    # Points are evenly spaced in the spiral's t parameter, not in pixels:
    # near the dot the radius barely changes per step, so samples bunch up
    # tightly there and spread out further along the coil. Walking by index
    # (as if evenly spaced) makes the reveal stall right after the dot, then
    # visibly jump once it reaches the sparser samples. Walking by arc length
    # instead keeps the leading edge moving at a steady, organic pace.
    arc = [0.0]
    for i in range(1, n):
        x0, y0 = centerline[i - 1]
        x1, y1 = centerline[i]
        arc.append(arc[-1] + math.hypot(x1 - x0, y1 - y0))
    total_len = arc[-1]

    bg = Image.new("RGBA", (S, S), bg_rgba)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(layer)
    for r in (geom["ringR1"], geom["ringR2"]):
        bbox = [geom["cx"] - r, geom["cy"] - r, geom["cx"] + r, geom["cy"] + r]
        ldraw.ellipse(bbox, outline=ring_rgba, width=max(1, round(geom["ringW"])))
    composited = Image.alpha_composite(bg, layer)

    dot_t = max(0.0, min(1.0, (t - DOT_START_S) / DOT_POP_S))
    if dot_t > 0:
        dcx, dcy = geom["dot_center"]
        dr = geom["dot_r"] * smoothstep(dot_t)
        ddraw = ImageDraw.Draw(composited)
        ddraw.ellipse([dcx - dr, dcy - dr, dcx + dr, dcy + dr], fill=dot_rgba)

    draw_t = max(0.0, min(1.0, (t - DRAW_START_S) / DRAW_S))
    if draw_t > 0:
        # Linear, not smoothstep: smoothstep has zero velocity at both ends
        # of the draw phase, so the line would still crawl for the first
        # few frames right after the dot pops in (and the matching slowdown
        # into the hold is redundant — the hold already stops it). A
        # constant pace along the arc length reads as one continuous pen
        # stroke instead of a hesitant start.
        target = draw_t * total_len

        if target >= total_len:
            coords = list(centerline)
        else:
            lead_i = max(0, bisect.bisect_right(arc, target) - 1)
            x0, y0 = centerline[lead_i]
            x1, y1 = centerline[lead_i + 1]
            seg_len = arc[lead_i + 1] - arc[lead_i]
            frac = (target - arc[lead_i]) / seg_len if seg_len > 0 else 0.0
            coords = centerline[: lead_i + 1]
            coords.append((x0 + (x1 - x0) * frac, y0 + (y1 - y0) * frac))

        # Stamp a filled circle at every sample point rather than relying on
        # PIL's polyline joint rendering, which leaves small uncovered
        # notches on the inside of a tightly-curving line like this coil.
        # The stamp radius is padded above the ribbon's own half-width so
        # neighbouring stamps overlap generously and the fill reads solid,
        # not stippled, all the way along the reveal.
        mask = Image.new("L", (S, S), 0)
        mdraw = ImageDraw.Draw(mask)
        r = mask_width / 2
        for px, py in coords:
            mdraw.ellipse([px - r, py - r, px + r, py + r], fill=255)

        mark_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(mark_layer).polygon(geom["polygon"], fill=mark_rgba)
        revealed_mark = Image.composite(mark_layer, Image.new("RGBA", (S, S), (0, 0, 0, 0)), mask)
        composited = Image.alpha_composite(composited, revealed_mark)

        # Redraw the dot on top: the reveal mask can eat into it near the
        # inner coil, and it must stay fully solid once popped in.
        dcx, dcy = geom["dot_center"]
        dr = geom["dot_r"]
        ddraw = ImageDraw.Draw(composited)
        ddraw.ellipse([dcx - dr, dcy - dr, dcx + dr, dcy + dr], fill=dot_rgba)

    return composited.resize((size, size), Image.LANCZOS)


# Size reason: over the limits until BACKLOG B67 splits it.
def render_frames(frames_dir, mark, ring, dot, bg):
    for i in range(FRAMES):
        t = TOTAL_S * (i / FRAMES)
        img = render_frame(SIZE, mark, ring, dot, bg, t)
        img.save(os.path.join(frames_dir, f"f{i:04d}.png"))


def main():
    if shutil.which("ffmpeg") is None:
        sys.exit("ffmpeg not found on PATH")

    jobs = [
        ("draw-dark", MARK, RING, DOT, INK_BG, False),
        ("draw-light", MARK_LIGHT, RING_LIGHT, DOT_LIGHT, LIGHT_BG, False),
        ("draw-transparent-dark", MARK, RING, DOT, TRANSPARENT, True),
        (
            "draw-transparent-light",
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
