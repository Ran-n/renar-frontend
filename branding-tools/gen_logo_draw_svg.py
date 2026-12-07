#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:42:12.574868
Revised: 2026/12/07 16:22:36.142161

Generates renar-mark-draw.svg: a scalable, SMIL-animated version of the
"line drawn from the dot" reveal produced by gen_logo_draw.py.

Same technique, done natively in SVG so there's no raster/frame cost: a
<mask> holds a round-capped stroke traced along the spiral centerline (dot
to outer tip) with an animated stroke-dasharray/dashoffset "draw-in", then
the mask is applied to the real ribbon fill. The rings are static (on
screen from frame one), the dot scales in via <animate>, then the line
draws once the dot has popped in.
"""

import math
import os
import sys

from gen_logo import STANDARD, build_geometry

OUT = os.path.join(os.path.dirname(__file__), "renar-mark-draw.svg")

SCALE = 512
RING_HOLD_S = 0.35
DOT_POP_S = 0.35
DRAW_S = 1.8
HOLD_S = 0.7
TOTAL_S = RING_HOLD_S + DOT_POP_S + DRAW_S + HOLD_S

# Light-background palette, matching renar-mark.svg's existing hex values.
MARK_HEX = "#26282a"
DOT_HEX = "#a67a4f"
RING_HEX = "#3f6c5f"
RING_OPACITY = 0.4


def path_length(points):
    return sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False))


def build_svg():  # noqa: PLR0914 until BACKLOG B67 splits it
    geom = build_geometry(SCALE, **STANDARD)
    centerline = list(reversed(geom["centerline"]))  # dot -> outer tip
    length = path_length(centerline)
    mask_width = geom["max_w"] * 1.6

    d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in centerline)
    polygon_d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in geom["polygon"]) + " Z"
    dcx, dcy = geom["dot_center"]
    dr = geom["dot_r"]

    dot_start_frac = RING_HOLD_S / TOTAL_S
    draw_start_frac = (RING_HOLD_S + DOT_POP_S) / TOTAL_S

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SCALE} {SCALE}" width="{SCALE}" height="{SCALE}">
  <title>Renar mark (drawn)</title>
  <defs>
    <mask id="draw-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="{SCALE}" height="{SCALE}">
      <path d="{d}" fill="none" stroke="white" stroke-width="{mask_width:.2f}" stroke-linecap="round" stroke-linejoin="round"
            stroke-dasharray="{length:.2f}" stroke-dashoffset="{length:.2f}">
        <animate attributeName="stroke-dashoffset" values="{length:.2f};{length:.2f};0;0" keyTimes="0;{draw_start_frac:.4f};1;1"
                 dur="{TOTAL_S:.2f}s" repeatCount="indefinite"/>
      </path>
    </mask>
  </defs>
  <circle cx="{geom["cx"]:.2f}" cy="{geom["cy"]:.2f}" r="{geom["ringR1"]:.2f}" fill="none" stroke="{RING_HEX}" stroke-width="{geom["ringW"]:.2f}" opacity="{RING_OPACITY}"/>
  <circle cx="{geom["cx"]:.2f}" cy="{geom["cy"]:.2f}" r="{geom["ringR2"]:.2f}" fill="none" stroke="{RING_HEX}" stroke-width="{geom["ringW"]:.2f}" opacity="{RING_OPACITY}"/>
  <path d="{polygon_d}" fill="{MARK_HEX}" mask="url(#draw-mask)"/>
  <circle cx="{dcx:.2f}" cy="{dcy:.2f}" r="0" fill="{DOT_HEX}">
    <animate attributeName="r" values="0;0;{dr:.2f};{dr:.2f}" keyTimes="0;{dot_start_frac:.4f};{draw_start_frac:.4f};1"
             calcMode="spline" keySplines="0 0 1 1;0.34 1 0.64 1;0 0 1 1"
             dur="{TOTAL_S:.2f}s" repeatCount="indefinite"/>
  </circle>
</svg>
"""


if __name__ == "__main__":
    svg = build_svg()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    sys.stdout.write(f"wrote {OUT}\n")
