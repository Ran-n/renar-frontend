#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:41:13.887704
Revised: 2026/12/07 16:22:35.879385

Generates Renar spiral-mark PNG/ICO/SVG assets, reproducing the exact
geometry from the approved artifact's drawSpiral() canvas routine.
"""

import math
import os
import sys

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "logo_out")
os.makedirs(OUT, exist_ok=True)

SS = 4  # supersample factor for antialiasing


def smoothstep(t):
    return t * t * (3 - 2 * t)


def hex_to_rgba(h, alpha=255):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, alpha)


# Size reason: over the limits until BACKLOG B67 splits it.
def build_geometry(  # noqa: PLR0914, PLR0915 until BACKLOG B67 splits it
    scale,
    rOuterFrac,
    rInnerFrac,
    strokeOuterFrac,
    strokeInnerFrac,
    turns=1.5,
    steps=340,
    rot=0.0,
):
    cx = cy = scale / 2
    rOuter = scale * rOuterFrac
    rInner = scale * rInnerFrac
    wTip = max(0.25, scale * strokeOuterFrac)
    wVessel = max(1.6, scale * strokeInnerFrac)

    ringW = max(0.45, rOuter * 0.05)
    ringR1, ringR2 = rOuter * 1.14, rOuter * 1.32
    spiralStartR = (ringR1 + ringR2) / 2
    wStart = wTip
    coilThetaMax = turns * math.pi * 2

    pts = []
    for i in range(steps + 1):
        t = i / steps
        theta = coilThetaMax * t
        ang = theta - math.pi / 2 - 0.16 * math.pi + rot
        r = rInner + (spiralStartR - rInner) * (1 - t) ** 1.12
        w = wStart + (wVessel - wStart) * smoothstep(t)
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r, w))

    left, right = [], []
    n = len(pts)
    for i in range(n):
        x0, y0, _ = pts[0 if i == 0 else i - 1]
        x1, y1, _ = pts[n - 1 if i == steps else i + 1]
        tx, ty = x1 - x0, y1 - y0
        length = math.hypot(tx, ty) or 1
        nx, ny = -ty / length, tx / length
        hw = pts[i][2] / 2
        px, py, _ = pts[i]
        left.append((px + nx * hw, py + ny * hw))
        right.append((px - nx * hw, py - ny * hw))

    inner_x, inner_y, inner_w = pts[-1]
    a0 = math.atan2(left[-1][1] - inner_y, left[-1][0] - inner_x)
    a1 = math.atan2(right[-1][1] - inner_y, right[-1][0] - inner_x)
    # normalize sweep a0 -> a1 going the same "outward" way the canvas arc(...,a0,a1,false) takes
    if a1 < a0:
        a1 += math.pi * 2
    cap = []
    cap_steps = 20
    for i in range(cap_steps + 1):
        a = a0 + (a1 - a0) * (i / cap_steps)
        cap.append((inner_x + math.cos(a) * inner_w / 2, inner_y + math.sin(a) * inner_w / 2))

    polygon = left + cap + list(reversed(right))
    return {
        "ringR1": ringR1,
        "ringR2": ringR2,
        "ringW": ringW,
        "polygon": polygon,
        "dot_center": (inner_x, inner_y),
        "dot_r": inner_w / 2,
        "cx": cx,
        "cy": cy,
        # Centerline, outer tip (near the rings) to inner end (the dot). A
        # "drawn" animation walks this reversed (dot -> tip).
        "centerline": [(x, y) for x, y, _w in pts],
        "max_w": wVessel,
    }


STANDARD = dict(rOuterFrac=0.32, rInnerFrac=0.038, strokeOuterFrac=0.009, strokeInnerFrac=0.09)
MASKABLE_SCALE = 0.75  # keep the ring safely inside the platform safe-zone


ROUNDING_FRAC = 0.225  # corner radius as a fraction of tile size, matching Windows 11 / macOS tile rounding


def round_corners(img, radius_frac=ROUNDING_FRAC):
    """Punch rounded-rect transparency into an opaque square tile, so OS
    surfaces (taskbar, window icon, app tiles) render a soft tile instead of
    a hard-edged box."""
    S = img.width
    r = round(S * radius_frac)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=r, fill=255)
    out = img.copy()
    out.putalpha(mask)
    return out


# Size reason: over the limits until BACKLOG B67 splits it.
def render(size, geom_kwargs, mark_rgba, ring_rgba, dot_rgba, bg_rgba, rounded=False):
    S = size * SS
    geom = build_geometry(S, **geom_kwargs)

    bg = Image.new("RGBA", (S, S), bg_rgba)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    for r in (geom["ringR1"], geom["ringR2"]):
        bbox = [geom["cx"] - r, geom["cy"] - r, geom["cx"] + r, geom["cy"] + r]
        draw.ellipse(bbox, outline=ring_rgba, width=max(1, round(geom["ringW"])))

    draw.polygon(geom["polygon"], fill=mark_rgba)

    dcx, dcy = geom["dot_center"]
    dr = geom["dot_r"]
    draw.ellipse([dcx - dr, dcy - dr, dcx + dr, dcy + dr], fill=dot_rgba)

    composited = Image.alpha_composite(bg, layer)
    if rounded:
        composited = round_corners(composited)
    return composited.resize((size, size), Image.LANCZOS)


# Palette (dark-bg / "reversed" variant — matches the approved artifact's icon-dark render).
# This is the app icon (favicon/taskbar/PWA/window icon) palette, dark by default.
MARK = hex_to_rgba("e9e5da")
DOT = hex_to_rgba("c99b6c")
RING = (111, 163, 145, 128)  # rgba(111,163,145,0.5) from the artifact
INK_BG = hex_to_rgba("17191a")
TRANSPARENT = (0, 0, 0, 0)

# Palette for light backgrounds (in-app logo control on light themes) — the
# original mark colors from renar-mark.svg, dark ink on a transparent bg.
MARK_LIGHT = hex_to_rgba("26282a")
DOT_LIGHT = hex_to_rgba("a67a4f")
RING_LIGHT = (63, 108, 95, 102)  # rgba(63,108,95,0.4) from renar-mark.svg
LIGHT_BG = hex_to_rgba("ffffff")

# Single flat color for Android's monochrome adaptive icon: the launcher
# recolors this itself (Material You theming), so the source must be one
# opaque color on transparent, per the Android adaptive-icon spec.
MONOCHROME = hex_to_rgba("ffffff")

# rounded=True on every tile that lands on an OS surface (taskbar, window
# icon, browser tab, home-screen tile) so it reads as a soft tile rather than
# a hard-edged box. Android maskable tiles stay square-bleed since the OS
# applies its own mask shape; the transparent full-bleed marks need none.
jobs = [
    ("icon", 1024, STANDARD, TRANSPARENT, False),
    ("icon_small", 128, STANDARD, TRANSPARENT, False),
    ("favicon", 64, STANDARD, INK_BG, True),
    ("icon-192", 192, STANDARD, INK_BG, True),
    ("icon-512", 512, STANDARD, INK_BG, True),
    ("apple-touch-icon", 180, STANDARD, INK_BG, True),
    (
        "icon-maskable-192",
        192,
        {k: v * MASKABLE_SCALE for k, v in STANDARD.items()},
        INK_BG,
        False,
    ),
    (
        "icon-maskable-512",
        512,
        {k: v * MASKABLE_SCALE for k, v in STANDARD.items()},
        INK_BG,
        False,
    ),
    ("icon-ico-base", 256, STANDARD, INK_BG, True),
]

for name, size, geom_kwargs, bg, rounded in jobs:
    img = render(size, geom_kwargs, MARK, RING, DOT, bg, rounded=rounded)
    img.save(os.path.join(OUT, f"{name}.png"))
    sys.stdout.write(f"wrote {name}.png @ {size}x{size}\n")

# In-app logo variant for light-theme/light-background use (see branding.logo()).
light_jobs = [
    ("icon_light", 1024, STANDARD, TRANSPARENT),
    ("icon_small_light", 128, STANDARD, TRANSPARENT),
]

for name, size, geom_kwargs, bg in light_jobs:
    img = render(size, geom_kwargs, MARK_LIGHT, RING_LIGHT, DOT_LIGHT, bg)
    img.save(os.path.join(OUT, f"{name}.png"))
    sys.stdout.write(f"wrote {name}.png @ {size}x{size}\n")

ico_base = Image.open(os.path.join(OUT, "icon-ico-base.png"))
ico_base.save(
    os.path.join(OUT, "icon.ico"),
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
sys.stdout.write("wrote icon.ico\n")

# Opaque light-bg tiles — favicon/taskbar/PWA counterparts to the dark tiles
# above, for surfaces that switch by OS light/dark theme (browser tab icon,
# desktop window icon).
light_bg_jobs = [
    ("favicon-light", 64, STANDARD, LIGHT_BG, True),
    ("icon-192-light", 192, STANDARD, LIGHT_BG, True),
    ("icon-512-light", 512, STANDARD, LIGHT_BG, True),
    ("apple-touch-icon-light", 180, STANDARD, LIGHT_BG, True),
    (
        "icon-maskable-192-light",
        192,
        {k: v * MASKABLE_SCALE for k, v in STANDARD.items()},
        LIGHT_BG,
        False,
    ),
    (
        "icon-maskable-512-light",
        512,
        {k: v * MASKABLE_SCALE for k, v in STANDARD.items()},
        LIGHT_BG,
        False,
    ),
    ("icon-ico-base-light", 256, STANDARD, LIGHT_BG, True),
]

for name, size, geom_kwargs, bg, rounded in light_bg_jobs:
    img = render(size, geom_kwargs, MARK_LIGHT, RING_LIGHT, DOT_LIGHT, bg, rounded=rounded)
    img.save(os.path.join(OUT, f"{name}.png"))
    sys.stdout.write(f"wrote {name}.png @ {size}x{size}\n")

ico_base_light = Image.open(os.path.join(OUT, "icon-ico-base-light.png"))
ico_base_light.save(
    os.path.join(OUT, "icon-light.ico"),
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
sys.stdout.write("wrote icon-light.ico\n")

# Android adaptive "monochrome" icon (single opaque color, transparent bg) —
# the launcher tints it to match the user's system theme/wallpaper. This is
# the only standards-based way a *manifest* icon can react to phone theme;
# there's no equivalent for a true light/dark asset swap on install.
monochrome_geom = {k: v * MASKABLE_SCALE for k, v in STANDARD.items()}
monochrome_img = render(512, monochrome_geom, MONOCHROME, MONOCHROME, MONOCHROME, TRANSPARENT)
monochrome_img.save(os.path.join(OUT, "icon-monochrome.png"))
sys.stdout.write("wrote icon-monochrome.png @ 512x512\n")

# Per-theme desktop window icon: each in-app theme's own surface color as the
# tile background (not just a generic dark/light binary), mirrored from
# branding/themes.py's THEMES table. "midnight" and "light" don't pin an
# explicit bgcolor (Flet derives one from a Material seed color) — the hex
# below approximates Flutter's M3 baseline dark/light surface tone for a
# deep-purple seed; close enough for an icon tile, not pixel-exact.
THEME_BACKGROUNDS = {
    "gruvbox": ("#282828", "dark"),
    "gruvbox_hard": ("#1d2021", "dark"),
    "gruvbox_light": ("#fbf1c7", "light"),
    "midnight": ("#141218", "dark"),
    "light": ("#fffbfe", "light"),
    "nord": ("#2e3440", "dark"),
    "dracula": ("#282a36", "dark"),
    "solarized_light": ("#fdf6e3", "light"),
    "solarized_dark": ("#002b36", "dark"),
    "catppuccin": ("#1e1e2e", "dark"),
    "monokai": ("#272822", "dark"),
    "one_dark": ("#282c34", "dark"),
    "everforest": ("#2d353b", "dark"),
    "everforest_light": ("#f3ead3", "light"),
    "catppuccin_latte": ("#eff1f5", "light"),
    "ayu_dark": ("#1f2430", "dark"),
    "ayu_light": ("#fafafa", "light"),
}

for theme_name, (bg_hex, mode) in THEME_BACKGROUNDS.items():
    bg = hex_to_rgba(bg_hex)
    mark, ring, dot = (MARK, RING, DOT) if mode == "dark" else (MARK_LIGHT, RING_LIGHT, DOT_LIGHT)
    img = render(256, STANDARD, mark, ring, dot, bg, rounded=True)
    png_path = os.path.join(OUT, f"icon-theme-{theme_name}.png")
    img.save(png_path)
    Image.open(png_path).save(
        os.path.join(OUT, f"icon-theme-{theme_name}.ico"),
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    sys.stdout.write(f"wrote icon-theme-{theme_name}.ico\n")
