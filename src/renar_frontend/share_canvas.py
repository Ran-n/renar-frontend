#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.301114

The Pillow side of the share cards: the lazy Pillow import, transparent layers that keep translucent marks from
replacing the pixels under them, soft shadows, rounded panels and compositing.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

from share_palette import _ACCENT, _PANEL_FILL


@lru_cache(maxsize=1)
def _pil():
    """Pillow costs ~130-150ms to import — real weight for something most
    sessions never touch. Deferred to first actual card build (never at
    module import, so `import share_files`/`init()` from main.py's cold-boot
    path and every view that merely offers a Share button stay cheap) and
    memoized so a second share in the same run doesn't pay it again."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    return Image, ImageDraw, ImageFilter, ImageFont


def _measuring_draw():
    """A drawing context on a 1x1 image, for measuring text before anything is drawn."""
    Image, ImageDraw, _, _ = _pil()
    return ImageDraw.Draw(Image.new("RGBA", (1, 1)))


# Pixels a stroke or an anti-aliased edge reaches past its glyph box.
_LAYER_MARGIN = 2

# Supersampling factor of drawn shapes: drawn at SUPERSAMPLE x, then downsampled with LANCZOS for smooth edges.
SUPERSAMPLE = 4


@dataclass(frozen=True)
class Shadow:
    """A soft drop shadow: its `blur` radius and `alpha` (0-255)."""

    blur: int = 28
    alpha: int = 130


_DEFAULT_SHADOW = Shadow()


class _Shifted:
    """A drawing surface that moves every point by (-dx, -dy). A layer that covers only part of the canvas takes the
    same calls as one the size of the whole canvas, and paints the same pixels."""

    def __init__(self, draw, dx: int, dy: int):
        self._draw = draw
        self._dx = dx
        self._dy = dy

    def _at(self, xy):
        return xy[0] - self._dx, xy[1] - self._dy

    def text(self, xy, text, **style) -> None:
        self._draw.text(self._at(xy), text, **style)

    def line(self, points, **style) -> None:
        self._draw.line([self._at(point) for point in points], **style)

    def rectangle(self, xy, **style) -> None:
        """`xy` is the flat (x0, y0, x1, y1) form."""
        x0, y0 = self._at((xy[0], xy[1]))
        x1, y1 = self._at((xy[2], xy[3]))
        self._draw.rectangle([x0, y0, x1, y1], **style)

    def textlength(self, text, **style) -> float:
        return self._draw.textlength(text, **style)


def _measure_draw():
    """A drawing surface for measuring text: it paints nothing."""
    Image, ImageDraw, _, _ = _pil()
    return ImageDraw.Draw(Image.new("L", (1, 1)))


def _union(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    """The one box that holds every box in `boxes` (which must not be empty)."""
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _padded(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    return box[0] - _LAYER_MARGIN, box[1] - _LAYER_MARGIN, box[2] + _LAYER_MARGIN, box[3] + _LAYER_MARGIN


def _on_layer(canvas, box: tuple[float, float, float, float], paint) -> None:
    """Run `paint(draw)` on a transparent layer, then composite that layer onto `canvas`. Pillow writes an RGBA fill or
    stroke into an RGBA canvas as-is: a translucent mark replaces the pixel under it instead of blending with it. Alpha
    composition is what the halos, the divider and the quote mark need, so they are drawn through a layer.

    The layer covers only `box` (x0, y0, x1, y1 in canvas pixels, clipped to the canvas), not the whole canvas. `paint`
    must draw inside `box`: what it draws there lands on the same pixels as a full-canvas layer would give."""
    Image, ImageDraw, _, _ = _pil()
    left = max(0, math.floor(box[0]))
    top = max(0, math.floor(box[1]))
    right = min(canvas.width, math.ceil(box[2]))
    bottom = min(canvas.height, math.ceil(box[3]))
    if right <= left or bottom <= top:
        return
    layer = Image.new("RGBA", (right - left, bottom - top), (0, 0, 0, 0))
    paint(_Shifted(ImageDraw.Draw(layer), left, top))
    canvas.alpha_composite(layer, (left, top))


def _rounded_panel(w: int, h: int, radius: int, *, top_accent: int = 3):
    """A floating sheet: near-solid fill, rounded on every corner, with a
    thin accent strip along the top edge — the small structural detail that
    reads as "a designed card" rather than a plain tinted box. Used by the
    comment card's quote sheet. Drawn at 2x (not the usual 4x — this panel
    spans the whole card, so a full 4x canvas would burn memory for a corner
    radius that's already large enough in absolute pixels to look reasonably
    smooth on its own) and downsampled with LANCZOS so the corners don't
    stair-step."""
    Image, ImageDraw, _, _ = _pil()
    SS = 2
    panel = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle((0, 0, w * SS, h * SS), radius=radius * SS, fill=(*_ACCENT, 255))
    draw.rounded_rectangle((0, top_accent * SS, w * SS, h * SS), radius=radius * SS, fill=_PANEL_FILL)
    return panel.resize((w, h), Image.LANCZOS)


def _drop_shadow(w: int, h: int, radius: int, *, shadow: Shadow = _DEFAULT_SHADOW):
    """Soft blurred rounded-rect shadow, sized with `shadow.blur`-worth of padding
    so the blur itself doesn't clip at the edges. Paste centered under
    where the panel/poster will sit, offset a little further down for a
    natural "resting on the photo" look rather than a flat outline glow."""
    Image, ImageDraw, ImageFilter, _ = _pil()
    pad = shadow.blur * 2
    canvas = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).rounded_rectangle((pad, pad, pad + w, pad + h), radius=radius, fill=(0, 0, 0, shadow.alpha))
    return canvas.filter(ImageFilter.GaussianBlur(shadow.blur)), pad


def _paste(base, overlay, xy: tuple[int, int]) -> None:
    base.alpha_composite(overlay, xy)
