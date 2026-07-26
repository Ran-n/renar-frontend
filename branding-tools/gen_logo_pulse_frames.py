#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/23 00:00:00.000000
Revised: 2026/07/23 09:33:21.927603

Generates the pulsating-mark loading indicator as a packed frame sequence
(same format gen_logo_spin_frames/gen_logo_draw_frames pack — see
branding._load_frames' docstring for why frame-by-frame beats an embedded
animated GIF/WebP here).

Not the primary pulse implementation — branding.pulsing_logo() drives a live
client-side scale/opacity animation instead, since Flutter interpolating a
transform locally beats pushing ~13 image swaps/sec over the socket (see that
function's docstring). This asset is the fallback in reserve, mirroring the
draw/spin frame sequences, in case the live transform ever turns out as
unreliable here as the plain `ft.Rotate` + `on_animation_end` loop did for
the spin indicator.

The whole mark (rings, spiral, dot) breathes as one unit around the shared
center — every STANDARD fraction scaled together each frame, the same trick
`gen_logo.py`'s maskable-icon jobs already use for a uniform shrink — rather
than only the mark rotating like the spin frames do.
"""

import io
import math
import os
import struct

from gen_logo import DOT, DOT_LIGHT, MARK, MARK_LIGHT, RING, RING_LIGHT, STANDARD, TRANSPARENT, render

ASSETS = os.path.join(os.path.dirname(__file__), "..", "src", "renar_frontend", "assets")

SIZE = 128
FRAMES = 24
FRAME_DURATION_MS = 75  # 24 * 75ms = 1.8s per breath, looped forever by the player
AMPLITUDE = 0.08  # peak growth at the mid-breath, matching the CSS mockup's scale(1.08)


def pack_frames(path, mark, ring, dot):
    with open(path, "wb") as f:
        f.write(struct.pack(">H", FRAMES))
        for i in range(FRAMES):
            t = i / FRAMES
            # 0 -> A -> 0 across the cycle (never shrinks below rest size),
            # matching the "0%,100%: scale(1); 50%: scale(1+A)" CSS keyframe
            # shape rather than a plain sine that would dip below 1 as well.
            scale_factor = 1 + AMPLITUDE * (1 - math.cos(2 * math.pi * t)) / 2
            geom_kwargs = {k: v * scale_factor for k, v in STANDARD.items()}
            img = render(SIZE, geom_kwargs, mark, ring, dot, TRANSPARENT, rounded=False)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png = buf.getvalue()
            f.write(struct.pack(">IH", len(png), FRAME_DURATION_MS))
            f.write(png)


def main():
    os.makedirs(ASSETS, exist_ok=True)
    pack_frames(os.path.join(ASSETS, "logo_pulse_frames_dark.bin"), MARK, RING, DOT)
    pack_frames(os.path.join(ASSETS, "logo_pulse_frames_light.bin"), MARK_LIGHT, RING_LIGHT, DOT_LIGHT)
    print("wrote logo_pulse_frames_dark.bin, logo_pulse_frames_light.bin")


if __name__ == "__main__":
    main()
