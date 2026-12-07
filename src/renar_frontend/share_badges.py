#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.271213

The score pills of the share cards: the big grade badge pinned to a card corner, the small grade pill inline in a
comment's author row, the like/dislike reaction pill, and the source mark drawn under a grade.
"""

import logging
from dataclasses import dataclass

from share_canvas import SUPERSAMPLE, _measuring_draw, _paste, _pil
from share_icons import _source_glyph
from share_palette import _FG, _FG_DIM, _RAINBOW, _TYRIAN_PURPLE, _score_color
from share_text import _font

_log = logging.getLogger(__name__)

# A score-banded capsule is translucent, like compact_rating_chip's tinted glass (_CHIP_OPACITY 0.55 -> 140/255).
_CHIP_ALPHA = 140
# Tyrian purple (99) is already dark and needs a near-opaque fill, or the text and photo behind it fight for contrast.
_TYRIAN_ALPHA = 242


@dataclass(frozen=True)
class Grade:
    """A grade as a badge shows it: `value` (None is the empty "—" state) and the optional `source` mark ("renar" or
    "tmdb") drawn under the pill."""

    value: int | float | None
    source: str | None


@dataclass(frozen=True)
class GradeBadge:
    """Where a grade pill sits on a card and what it shows: `(right_x, top_y)` is its top-right anchor, `grade` the
    grade, and `r` the radius the pill's size is driven from."""

    right_x: int
    top_y: int
    grade: Grade
    r: int = 36


@dataclass(frozen=True)
class MiniGrade:
    """A small grade pill inline in a row: its right edge `right_x`, its vertical centre `cy`, the grade `value`, and
    the radius `r` its size is driven from."""

    right_x: float
    cy: float
    value: int
    r: float = 36


def _text_on(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """Near-black on a light fill, cream `_FG` everywhere else — a solid
    score-colored pill spans light bands (the yellow one) as well as dark
    ones, and cream-on-yellow reads far weaker than cream-on-red/blue/etc."""
    luma = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    return (28, 24, 20) if luma > 150 else _FG


def _rainbow_pixels(width: int) -> list[tuple[int, ...]]:
    """One row of the rainbow sweep, each pixel blended between its two neighbouring stops."""
    n = len(_RAINBOW) - 1
    pixels = []
    for x in range(width):
        t = (x / max(1, width - 1)) * n
        i = min(int(t), n - 1)
        c0, c1 = _RAINBOW[i], _RAINBOW[i + 1]
        pixels.append(tuple(round(c0[k] + (c1[k] - c0[k]) * (t - i)) for k in range(3)))
    return pixels


def _rainbow_capsule(box: tuple[int, int, int, int]):
    """The capsule of a 100: a rainbow sweep across its whole width, translucent like every other capsule."""
    Image, ImageDraw, _, _ = _pil()
    grad = Image.new("RGB", (box[2], 1))
    grad.putdata(_rainbow_pixels(box[2]))
    grad = grad.resize((box[2], box[3])).convert("RGBA")
    mask = Image.new("L", box[2:], 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=box[3] / 2, fill=_CHIP_ALPHA)
    grad.putalpha(mask)
    layer = Image.new("RGBA", box[2:], (0, 0, 0, 0))
    layer.alpha_composite(grad)
    return layer


def _score_capsule(box: tuple[int, int, int, int], color: tuple[int, int, int]):
    """A solid-colour capsule: translucent, or near-opaque for tyrian purple."""
    Image, ImageDraw, _, _ = _pil()
    layer = Image.new("RGBA", box[2:], (0, 0, 0, 0))
    alpha = _TYRIAN_ALPHA if color == _TYRIAN_PURPLE else _CHIP_ALPHA
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=box[3] / 2, fill=(*color, alpha))
    return layer


def _grade_fill(value: int | None, box: tuple[int, int, int, int]):
    """The capsule for a grade and the colour its number is drawn in: a rainbow for a 100, else the score's band, and
    the dim colour for an ungraded pill (value None)."""
    if value == 100:
        return _rainbow_capsule(box), _RAINBOW[3]  # the text colour only needs contrast: green-ish, cream reads fine
    color = _FG_DIM if value is None else _score_color(value)
    return _score_capsule(box, color), color


def _grade_text(value: int | None) -> str:
    return "—" if value is None else str(max(0, min(100, round(float(value)))))


def _pill_size(draw, text: str, font, *, r: float) -> tuple[float, float]:
    """A grade pill's width and height: the number's box plus the padding every grade pill uses, scaled by `r`."""
    tb = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = r * 0.4, r * 0.34
    return text_w + 2 * pad_x, text_h + 2 * pad_y


def _pill_layer(value: int | None, size: tuple[float, float]):
    """The pill drawn at `SUPERSAMPLE`x and scaled down for smooth corners, and the colour its number goes in."""
    Image = _pil()[0]
    pill_w, pill_h = size
    box = (0, 0, round(pill_w * SUPERSAMPLE), round(pill_h * SUPERSAMPLE))
    layer, color = _grade_fill(value, box)
    return layer.resize((round(pill_w), round(pill_h)), Image.LANCZOS), color


def _grade_badge(canvas, badge: GradeBadge) -> None:
    """Grade badge: a flat, translucent score-colored capsule around the
    number — matching compact_rating_chip's own look (rating_widget.py:
    translucent score-banded fill, rainbow gradient at 100, no border, no
    shadow) instead of inventing a new glassy/shadowed style that stood out
    from every other chip in this app. The pill hugs its top-right anchor
    regardless of how wide the number makes it. The background capsule is
    drawn at `SS`x and downsampled with LANCZOS for smooth (anti-aliased)
    corners; the text is drawn at normal resolution on top. The source mark
    sits close underneath, its own separate glyph — mini_arc_badge's own
    layout puts its source icon below the arc too, not merged into it."""
    grade = badge.grade
    value = None if grade.value is None else max(0, min(100, round(float(grade.value))))
    text = _grade_text(grade.value)

    # No stroke/halo on the digits: the pill is a solid-enough background for the text to sit directly on.
    font = _font("extrabold", max(18, round(badge.r * 0.6)))
    size = _pill_size(_measuring_draw(), text, font, r=badge.r)
    center = (badge.right_x - size[0] / 2, badge.top_y + size[1] / 2)

    layer, pill_color = _pill_layer(value, size)
    _paste(canvas, layer, (round(center[0] - size[0] / 2), round(center[1] - size[1] / 2)))

    _pil()[1].Draw(canvas).text((center[0], round(center[1])), text, font=font, fill=_text_on(pill_color), anchor="mm")

    if value is not None and grade.source:
        _source_mark_under(canvas, badge, (center[0], center[1] + size[1] / 2))


def _source_mark_under(canvas, badge: GradeBadge, bottom_center: tuple[float, float]) -> None:
    """The grade's source mark, centred a little below the pill's bottom edge."""
    glyph = _source_glyph(badge.grade.source, round(badge.r * 0.5))
    if glyph is not None:
        gy = round(bottom_center[1] + badge.r * 0.12)
        _paste(canvas, glyph, (round(bottom_center[0] - glyph.width / 2), gy))


def _mini_grade_pill(canvas, draw, spot: MiniGrade) -> float:
    """Small score-banded capsule for a commenter's own personal grade (not
    TMDB's, not Renar's community average — the same 1-100 rating the app's
    own rating widgets show as "your rating") — the comment card's inline
    equivalent of `_grade_badge`'s big per-card pill. Not just the same
    colors but the actual same shape: identical pad_x/pad_y/font-size
    formulas driven off `r` (a smaller one here), so this reads as a
    smaller instance of the very same badge. Anchored to a vertical center
    (`cy`) since it sits inline in the author row rather than pinned to a
    card corner. Returns the pill's width so callers can lay out further
    elements to its left."""
    v = max(0, min(100, round(spot.value)))
    text = str(v)
    font = _font("extrabold", max(18, round(spot.r * 0.6)))
    pill_w, pill_h = _pill_size(draw, text, font, r=spot.r)
    layer, color = _pill_layer(v, (pill_w, pill_h))
    _paste(canvas, layer, (round(spot.right_x - pill_w), round(spot.cy - pill_h / 2)))
    draw.text((spot.right_x - pill_w / 2, round(spot.cy)), text, font=font, fill=_text_on(color), anchor="mm")
    return pill_w
