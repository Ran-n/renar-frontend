#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/09
Revised: 2026/12/07 16:22:35.816647

Renders the 1024x500 Play Console feature graphic from the app's own
spiral mark and brand palette (see about_view.py's _SLATE_INK/_PATINA/
_BRONZE/_STONE).
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
ASSETS = HERE.parent / "src" / "renar_frontend" / "assets"
OUT = HERE / "logo_out" / "feature_graphic.png"

W, H = 1024, 500
BG = "#17191a"
STONE = "#edebe4"
PATINA = "#6fa391"
BRONZE = "#c99b6c"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(ASSETS / "fonts" / name), size)


def main() -> None:  # noqa: PLR0914 until BACKLOG B67 splits it
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Faint concentric rings bleeding off the right edge, echoing the mark.
    cx, cy = W + 40, H // 2
    for radius, color, width in [(520, PATINA, 3), (440, PATINA, 3), (360, BRONZE, 3)]:
        bbox = [cx - radius, cy - radius, cx + radius, cy + radius]
        draw.ellipse(bbox, outline=color, width=width)

    # Mark: pale spiral (drawn for dark backgrounds) on the left.
    mark_size = 340
    mark = Image.open(ASSETS / "icon.png").convert("RGBA")
    mark = mark.resize((mark_size, mark_size), Image.LANCZOS)
    img.paste(mark, (70, (H - mark_size) // 2), mark)

    # Wordmark + tagline to the right of the mark.
    text_x = 70 + mark_size + 50
    max_text_w = W - text_x - 40
    name_font = font("Poppins-ExtraBold.ttf", 96)
    tagline = "Movies and TV shows, tracked in one place."
    tagline_size = 30
    tagline_font = font("Poppins-Medium.ttf", tagline_size)
    while draw.textlength(tagline, font=tagline_font) > max_text_w and tagline_size > 14:
        tagline_size -= 1
        tagline_font = font("Poppins-Medium.ttf", tagline_size)

    draw.text((text_x, 168), "Renar", font=name_font, fill=STONE)
    draw.text(
        (text_x, 168 + 108),
        tagline,
        font=tagline_font,
        fill=PATINA,
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT)
    sys.stdout.write(f"wrote {OUT} ({img.size[0]}x{img.size[1]}, {img.mode})\n")


if __name__ == "__main__":
    main()
