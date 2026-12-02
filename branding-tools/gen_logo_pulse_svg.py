#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/23 09:38:01.259504
Revised: 2026/12/02 15:12:42.984284

Generates renar-mark-pulse.svg: a scalable, CSS-animated version of the
breathing mark used by branding.pulsing_logo().

Unlike gen_logo_draw_svg.py's SMIL <mask> animation (needed there because
the draw reveal is genuine progressive content change), a pulse is just a
scale+opacity transform on otherwise-static content, so plain CSS keyframes
on a <g transform-origin> do it — no masking, no per-frame raster cost.
Mirrors pulsing_logo()'s own live Flet transform (see branding/__init__.py's
_PULSE_SCALE/_PULSE_REST_OPACITY/_PULSE_HALF_MS) so the two stay visually in
sync; keep the constants below matched to those if either changes.

Like renar-mark-draw.svg, this isn't consumed anywhere in the app itself
(nothing in src/renar_frontend imports it) — it's a standalone asset for
contexts outside the Flet runtime (site, README, social preview) where a
live client-side transform isn't an option.
"""

import os
import sys

from gen_logo import STANDARD, build_geometry

OUT = os.path.join(os.path.dirname(__file__), "renar-mark-pulse.svg")

SCALE = 512

# Keep matched to branding._PULSE_SCALE / _PULSE_REST_OPACITY / _PULSE_HALF_MS.
PULSE_SCALE = 1.08
REST_OPACITY = 0.88
HALF_S = 0.9
TOTAL_S = HALF_S * 2

# Light-background palette, matching renar-mark-draw.svg's existing hex values.
MARK_HEX = "#26282a"
DOT_HEX = "#a67a4f"
RING_HEX = "#3f6c5f"
RING_OPACITY = 0.4


def build_svg():
    geom = build_geometry(SCALE, **STANDARD)
    polygon_d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in geom["polygon"]) + " Z"
    cx, cy = geom["cx"], geom["cy"]
    dcx, dcy = geom["dot_center"]
    dr = geom["dot_r"]
    ring_attrs = f'fill="none" stroke="{RING_HEX}" stroke-width="{geom["ringW"]:.2f}" opacity="{RING_OPACITY}"'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SCALE} {SCALE}" width="{SCALE}" height="{SCALE}">
  <title>Renar mark (pulsing)</title>
  <style>
    .pulse {{
      transform-box: view-box;
      transform-origin: {cx:.2f}px {cy:.2f}px;
      animation: renar-pulse {TOTAL_S:.2f}s ease-in-out infinite;
    }}
    @keyframes renar-pulse {{
      0%, 100% {{ transform: scale(1); opacity: {REST_OPACITY}; }}
      50% {{ transform: scale({PULSE_SCALE}); opacity: 1; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .pulse {{ animation: none; }}
    }}
  </style>
  <g class="pulse">
    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{geom["ringR1"]:.2f}" {ring_attrs}/>
    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{geom["ringR2"]:.2f}" {ring_attrs}/>
    <path d="{polygon_d}" fill="{MARK_HEX}"/>
    <circle cx="{dcx:.2f}" cy="{dcy:.2f}" r="{dr:.2f}" fill="{DOT_HEX}"/>
  </g>
</svg>
"""


if __name__ == "__main__":
    svg = build_svg()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    sys.stdout.write(f"wrote {OUT}\n")
