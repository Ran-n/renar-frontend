#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:42:13.354265
Revised: 2026/12/07 16:22:36.275604

Generates the spinning-mark loading indicator as a packed frame sequence
(same [u16 count][u32 len][u16 duration_ms][PNG] format gen_logo_draw's
packer emits — see branding._load_frames' docstring for why frame-by-frame
beats an embedded animated GIF/WebP here).

Only the mark + dot rotate about the rings' shared center (via gen_logo's
`rot` geometry param); the rings themselves are rotation-invariant circles,
so this reads as a needle spinning inside a fixed halo rather than the whole
mark tumbling. Requires no ffmpeg — frames are packed directly, not encoded
to video first.
"""

import io
import math
import os
import struct
import sys

from gen_logo import DOT, DOT_LIGHT, MARK, MARK_LIGHT, RING, RING_LIGHT, STANDARD, TRANSPARENT, render

ASSETS = os.path.join(os.path.dirname(__file__), "..", "src", "renar_frontend", "assets")

SIZE = 128
FRAMES = 24
FRAME_DURATION_MS = 100  # 24 * 100ms = 2.4s per rotation, looped forever by the player


# Size reason: over the limits until BACKLOG B67 splits it.
def pack_frames(path, mark, ring, dot):
    with open(path, "wb") as f:
        f.write(struct.pack(">H", FRAMES))
        for i in range(FRAMES):
            rot = 2 * math.pi * (i / FRAMES)
            img = render(SIZE, {**STANDARD, "rot": rot}, mark, ring, dot, TRANSPARENT, rounded=False)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png = buf.getvalue()
            f.write(struct.pack(">IH", len(png), FRAME_DURATION_MS))
            f.write(png)


def main():
    os.makedirs(ASSETS, exist_ok=True)
    pack_frames(os.path.join(ASSETS, "logo_spin_frames_dark.bin"), MARK, RING, DOT)
    pack_frames(os.path.join(ASSETS, "logo_spin_frames_light.bin"), MARK_LIGHT, RING_LIGHT, DOT_LIGHT)
    sys.stdout.write("wrote logo_spin_frames_dark.bin, logo_spin_frames_light.bin\n")


if __name__ == "__main__":
    main()
