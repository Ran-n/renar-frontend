#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:32:18.464416
Revised: 2026/12/07 16:22:36.080293

Packs the self-drawing reveal (see gen_logo_draw.py) into the frame-sequence
format `branding._load_frames()` reads (`logo_draw_frames_{dark,light}.bin`) —
the counterpart to gen_logo_spin_frames.py for the *draw* animation.

Consecutive identical PNG frames (the ring-hold at the start and the final
hold, where geometry doesn't change between samples) are collapsed into one
packed entry with their durations summed, rather than storing dozens of
byte-identical PNGs — same effect as flipping `ft.Image.src` less often,
smaller asset, no visual difference.

SIZE is rendered well above the largest current in-app display size (96px,
see branding.drawing_logo callers) so the frames stay crisp on high-DPI
screens instead of the source resolution itself being the blur bottleneck.
"""

import os
import struct
import sys

from gen_logo import DOT, DOT_LIGHT, MARK, MARK_LIGHT, RING, RING_LIGHT, TRANSPARENT
from gen_logo_draw import FPS, TOTAL_S, render_frame

ASSETS = os.path.join(os.path.dirname(__file__), "..", "src", "renar_frontend", "assets")

# 4x the largest current display size (96px, see branding.drawing_logo
# callers) covers up to a 4x device pixel ratio without upscaling blur.
SIZE = 384
STEP_S = 1 / FPS


# Size reason: over the limits until BACKLOG B67 splits it.
def pack_frames(path, mark, ring, dot, bg):
    import io

    n_steps = round(TOTAL_S / STEP_S)
    raw = []
    for i in range(n_steps):
        t = i * STEP_S
        img = render_frame(SIZE, mark, ring, dot, bg, t)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw.append(buf.getvalue())

    # Collapse consecutive byte-identical frames into one entry with the
    # combined duration.
    packed: list[tuple[bytes, int]] = []
    for png in raw:
        if packed and packed[-1][0] == png:
            prev_png, prev_dur = packed[-1]
            packed[-1] = (prev_png, prev_dur + round(STEP_S * 1000))
        else:
            packed.append((png, round(STEP_S * 1000)))

    with open(path, "wb") as f:
        f.write(struct.pack(">H", len(packed)))
        for png, duration_ms in packed:
            f.write(struct.pack(">IH", len(png), duration_ms))
            f.write(png)


def main():
    os.makedirs(ASSETS, exist_ok=True)
    pack_frames(os.path.join(ASSETS, "logo_draw_frames_dark.bin"), MARK, RING, DOT, TRANSPARENT)
    pack_frames(os.path.join(ASSETS, "logo_draw_frames_light.bin"), MARK_LIGHT, RING_LIGHT, DOT_LIGHT, TRANSPARENT)
    sys.stdout.write("wrote logo_draw_frames_dark.bin, logo_draw_frames_light.bin\n")


if __name__ == "__main__":
    main()
