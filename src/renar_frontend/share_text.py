#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.647755

Text for the share cards: the bundled Poppins weights, greedy word-wrap measured against the real glyphs, manual
letter-spacing, and the dark-halo lines drawn over backdrop art.
"""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from share_canvas import _measure_draw, _on_layer, _padded, _pil, _union

_FONTS_DIR = Path(__file__).parent / "assets" / "fonts"


_FONT_FILES = {
    "regular": "Poppins-Regular.ttf",
    "medium": "Poppins-Medium.ttf",
    "semibold": "Poppins-SemiBold.ttf",
    "extrabold": "Poppins-ExtraBold.ttf",
}


@cache
def _font(weight: str, size: int):
    """Bundled Poppins weight at `size`, memoized (a card draws the same
    handful of (weight, size) pairs many times over)."""
    _, _, _, ImageFont = _pil()
    return ImageFont.truetype(str(_FONTS_DIR / _FONT_FILES[weight]), size)


@dataclass(frozen=True)
class LineFit:
    """How a text run must fit: at most `max_width` pixels a line, over at most `max_lines` lines."""

    max_width: int
    max_lines: int


@dataclass(frozen=True)
class TextLook:
    """How one run of text is set: its `font`, its `fill` (None leaves Pillow's default), the `anchor` it is placed by,
    the letter-spacing `tracking` (tracked helpers only), and its stroke (`stroke_width`/`stroke_fill`)."""

    font: object
    fill: tuple | None = None
    anchor: str = "la"
    tracking: int = 3
    stroke_width: int = 0
    stroke_fill: tuple | None = None

    def draw_kwargs(self) -> dict:
        """The keyword arguments Pillow's draw.text takes for this look. Unset fields are left out, so Pillow applies
        its own defaults to them exactly as before."""
        kwargs = {"font": self.font, "anchor": self.anchor}
        if self.fill is not None:
            kwargs["fill"] = self.fill
        if self.stroke_width:
            kwargs["stroke_width"] = self.stroke_width
        if self.stroke_fill is not None:
            kwargs["stroke_fill"] = self.stroke_fill
        return kwargs


def _wrap_words(draw, words: list[str], font, *, fit: LineFit) -> tuple[list[str], int]:
    """Greedy word-wrap of `words` against the real glyph widths. Returns the lines and how many words were used."""
    lines: list[str] = []
    current = ""
    i = 0
    while i < len(words) and len(lines) < fit.max_lines:
        candidate = f"{current} {words[i]}".strip()
        if not current or draw.textlength(candidate, font=font) <= fit.max_width:
            current = candidate
            i += 1
        else:
            lines.append(current)
            current = ""
    if current:
        lines.append(current)
    return lines, i


def _shorten_to(draw, text: str, font, *, max_width: int) -> str:
    """`text` cut one character at a time until it fits `max_width`."""
    while draw.textlength(text, font=font) > max_width and len(text) > 1:
        text = text[:-1]
    return text


def _shorten_with_ellipsis(draw, text: str, font, *, max_width: int) -> str:
    """`text` cut back until it fits with a trailing "…" appended."""
    while draw.textlength(text + "…", font=font) > max_width and len(text) > 1:
        text = text[:-1]
    return text + "…"


def _wrap(draw, text: str, font, *, fit: LineFit) -> list[str]:
    # Greedy word-wrap measured against the real font's glyph widths, not
    # textwrap's char-count approximation — that used an "M"-repeated
    # average (the widest common glyph) to guess chars-per-line, which
    # badly undercounted for ordinary mixed-case text and wrapped lines
    # far short of the actual available width.
    words = text.split()
    if not words:
        return [text]
    lines, used = _wrap_words(draw, words, font, fit=fit)
    fitted = [_shorten_to(draw, line, font, max_width=fit.max_width) for line in lines[: fit.max_lines]]
    if used < len(words) and fitted:
        fitted[-1] = _shorten_with_ellipsis(draw, fitted[-1], font, max_width=fit.max_width)
    return fitted


def _tracked_width(draw, text: str, font, *, tracking: int) -> float:
    if not text:
        return 0.0
    return sum(draw.textlength(ch, font=font) + tracking for ch in text) - tracking


def _draw_tracked(draw, xy: tuple[float, float], text: str, *, look: TextLook) -> None:
    """Manual letter-spacing: Pillow has no native tracking, and a tight
    uppercase eyebrow label reads noticeably better with a little air
    between the letters than jammed at the font's own default advance."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=look.font, fill=look.fill, anchor="lm")
        x += draw.textlength(ch, font=look.font) + look.tracking


def _text_box(xy, text: str, look: TextLook) -> tuple[float, float, float, float]:
    """The box one line of text covers on the canvas, stroke included."""
    return _measure_draw().textbbox(xy, text, font=look.font, anchor=look.anchor, stroke_width=look.stroke_width)


def _halo_text(canvas, xy: tuple[float, float], text: str, *, look: TextLook) -> None:
    """One line of text drawn with its own (possibly translucent) stroke."""
    box = _padded(_text_box(xy, text, look))
    _on_layer(canvas, box, lambda draw: draw.text(xy, text, **look.draw_kwargs()))


def _draw_tracked_halo(canvas, xy: tuple[float, float], text: str, *, look: TextLook) -> None:
    """`_draw_tracked` with a dark stroke halo under each glyph — for
    tracked labels sitting directly on backdrop art with no panel behind
    them to guarantee contrast."""
    if not text:
        return
    measure = _measure_draw()
    halo = TextLook(font=look.font, fill=look.fill, anchor="lm", tracking=look.tracking, stroke_width=2)
    x, y = xy
    boxes = []
    for ch in text:
        boxes.append(_text_box((x, y), ch, halo))
        x += measure.textlength(ch, font=look.font) + look.tracking

    def paint(draw):
        x, y = xy
        for ch in text:
            draw.text(
                (x, y), ch, font=look.font, fill=look.fill, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, 170)
            )
            x += draw.textlength(ch, font=look.font) + look.tracking

    _on_layer(canvas, _padded(_union(boxes)), paint)
