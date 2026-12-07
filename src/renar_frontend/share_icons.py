#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.550633

The small drawn icons of the share cards: the Renar and TMDB source marks shown under a grade, and the like/dislike
reaction pill.
"""

import base64
import logging
from dataclasses import dataclass
from io import BytesIO

from branding import LOGO_B64
from share_canvas import SUPERSAMPLE, _paste, _pil
from share_palette import _FG, _TMDB_BLUE, _TMDB_GREEN, _TMDB_NAVY
from share_text import _font

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Reaction:
    """A like or dislike pill: the triangle's left edge `x`, the shared vertical centre `cy`, its `direction` ("up" or
    anything else for down), the `count` and the `scale` of the whole pill."""

    x: float
    cy: float
    direction: str
    count: int
    scale: float = 1.0


def _tmdb_glyph(size: int):
    """The TMDB favicon replica: a navy rounded square with the green-to-blue pill across its middle."""
    Image, ImageDraw, _, _ = _pil()
    # Drawn at 4x and downsampled with LANCZOS — this glyph is tiny
    # (badge-scale, ~15-70px), so the navy rounded-rect and the pill
    # mask's own rounding both stair-step visibly at native resolution.
    ss = size * SUPERSAMPLE
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, ss, ss), radius=round(ss * 0.22), fill=(*_TMDB_NAVY, 255))
    pill_w, pill_h = round(ss * 0.62), round(ss * 0.24)
    grad = Image.new("RGB", (pill_w, 1))
    grad.putdata([
        tuple(round(_TMDB_GREEN[c] + (_TMDB_BLUE[c] - _TMDB_GREEN[c]) * (x / max(1, pill_w - 1))) for c in range(3))
        for x in range(pill_w)
    ])
    grad = grad.resize((pill_w, pill_h)).convert("RGBA")
    mask = Image.new("L", (pill_w, pill_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, pill_w, pill_h), radius=pill_h / 2, fill=255)
    grad.putalpha(mask)
    img.alpha_composite(grad, (round((ss - pill_w) / 2), round((ss - pill_h) / 2)))
    return img.resize((size, size), Image.LANCZOS)


def _renar_glyph(size: int):
    """The Renar app icon, thumbnailed to `size`; None when the icon is missing or cannot be decoded."""
    Image, _, _, _ = _pil()
    try:
        if LOGO_B64:
            logo = Image.open(BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
            logo.thumbnail((size, size), Image.LANCZOS)
            return logo
    except Exception:
        _log.warning("could not paste Renar source glyph onto share card", exc_info=True)
    return None


def _source_glyph(source: str, size: int):
    """Small source-identifying mark — the Renar app icon or a TMDB favicon
    replica, the same two glyphs rating_widget.py's `mini_arc_badge` shows
    under its own arc (`_source_icon`) — instead of spelling the source out
    as text. Returns None for an unrecognized source."""
    if source == "renar":
        return _renar_glyph(size)
    if source == "tmdb":
        return _tmdb_glyph(size)
    return None


def _triangle(direction: str, tw: int, th: int):
    """The reaction's arrow on its own supersampled tile: pointing up, or down for any other direction."""
    Image, ImageDraw, _, _ = _pil()
    tri_layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    tri_draw = ImageDraw.Draw(tri_layer)
    if direction == "up":
        tri_draw.polygon([(0, th), (tw, th), (tw / 2, 0)], fill=_FG)
    else:
        tri_draw.polygon([(0, 0), (tw, 0), (tw / 2, th)], fill=_FG)
    return tri_layer


def _paste_triangle(canvas, reaction: Reaction, *, size: tuple[float, float]) -> None:
    """The like/dislike triangle, `size` = (width, half height), with its left edge at the reaction's x.

    Drawn on its own 4x-supersampled tile and downsampled with LANCZOS: at this ~15-24px size a plain `polygon()`
    triangle's angled edges stair-step visibly (the count text next to it is already anti-aliased by Pillow's own
    text rendering, so only the shape needs this treatment)."""
    Image = _pil()[0]
    tri_w, tri_half = size
    tw, th = round(tri_w * SUPERSAMPLE), round(2 * tri_half * SUPERSAMPLE)
    tri_layer = _triangle(reaction.direction, tw, th)
    tri_layer = tri_layer.resize((round(tri_w), round(2 * tri_half)), Image.LANCZOS)
    _paste(canvas, tri_layer, (round(reaction.x), round(reaction.cy - tri_half)))


def _reaction_pill(canvas, draw, reaction: Reaction) -> float:
    """Like/dislike as a triangle + count, drawn straight onto the card —
    no separate tinted chip floating over the background behind it. `cy` is
    the shared vertical center both the triangle and the count text are drawn
    against, so the arrow tip/base and the digits align on the same line.
    Returns the pill's width."""
    scale = reaction.scale
    font = _font("medium", round(16 * scale))
    tri_w, tri_half = 15 * scale, 7 * scale
    _paste_triangle(canvas, reaction, size=(tri_w, tri_half))
    text = str(reaction.count or 0)
    text_x = reaction.x + tri_w + 10 * scale
    draw.text((text_x, reaction.cy), text, font=font, fill=_FG, anchor="lm")
    return text_x - reaction.x + draw.textlength(text, font=font)
