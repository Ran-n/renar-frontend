#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.518817

The hero layout shared by the title, episode and season cards: a full-bleed backdrop behind a bottom scrim, the poster
tile top-left, the grade badge top-right and the eyebrow, subtitle, title and meta lines bottom-left.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from api_client import ApiClient
from share_badges import Grade, GradeBadge, _grade_badge
from share_canvas import Shadow, _drop_shadow, _measure_draw, _on_layer, _padded, _paste, _pil, _union
from share_cover import _backdrop_layer, _bottom_scrim, _poster_tile
from share_files import _new_card_path
from share_footer import _branding_mark
from share_palette import (
    _ACCENT,
    _BADGE_R,
    _CARD_H,
    _CARD_W,
    _FG,
    _FG_DIM,
    _GREEN,
    _POSTER_GAP,
    _POSTER_H_MAX,
    _POSTER_H_MIN,
    _POSTER_W_MAX,
    _RED,
)
from share_text import LineFit, TextLook, _draw_tracked_halo, _font, _halo_text, _text_box, _wrap

MARGIN = 80


@dataclass(frozen=True)
class StatusLine:
    """A subtitle line and the status fact after it: `status` is `(text, ended)`, red when ended, else green."""

    text: str
    status: tuple[str, bool] | None


@dataclass(frozen=True)
class HeroCard:
    """Everything the hero layout draws: the art (`backdrop_url`, `poster_url`), the `eyebrow` category word, the
    `subtitle` row with its optional status, the `title` (wrapping to `title_max_lines`), the `meta_lines` as
    `(text, colour)` pairs, the optional grade `badge`, and the file name prefix `out_prefix`."""

    backdrop_url: str | None
    poster_url: str | None
    eyebrow: str | None
    subtitle: str | None
    subtitle_status: tuple[str, bool] | None
    title: str
    meta_lines: list[tuple[str, tuple[int, int, int]]]
    badge: Grade | None
    out_prefix: str
    title_max_lines: int = 2


@dataclass(frozen=True)
class _HeroText:
    """The measured text stack of a hero card: each row's text and font, plus the total heights it takes."""

    eyebrow_line: str | None
    eyebrow_h: int
    subtitle_line: str | None
    subtitle_h: int
    subtitle_suffix: str | None
    lines: list[str]
    facts: list[tuple[str, tuple[int, int, int]]]
    eyebrow_font: object
    subtitle_font: object
    title_font: object
    meta_font: object
    text_top: float


class _HeroEyebrow(NamedTuple):
    line: str | None
    h: int
    font: object


class _HeroSubtitle(NamedTuple):
    line: str | None
    h: int
    suffix: str | None
    font: object


def _hero_eyebrow(draw, card: HeroCard, *, content_w: float) -> _HeroEyebrow:
    """The eyebrow row, upper-cased and cut to one line, and the height it takes (0 without one)."""
    eyebrow_size = 34
    font = _font("extrabold", eyebrow_size)
    line = _wrap(draw, card.eyebrow.upper(), font, fit=LineFit(content_w, 1))[0] if card.eyebrow else None
    return _HeroEyebrow(line, round(eyebrow_size * 1.53) if line else 0, font)


def _hero_subtitle(draw, card: HeroCard, *, content_w: float) -> _HeroSubtitle:
    """The subtitle row with its status suffix, cut to one line, and the height it takes (0 without one)."""
    subtitle_size = 46
    font = _font("semibold", subtitle_size)
    suffix = f" · {card.subtitle_status[0]}" if card.subtitle and card.subtitle_status else None
    full = f"{card.subtitle}{suffix}" if suffix else card.subtitle
    line = _wrap(draw, full, font, fit=LineFit(content_w, 1))[0] if full else None
    return _HeroSubtitle(line, round(subtitle_size * 1.45) if line else 0, suffix, font)


def _measure_hero(draw, card: HeroCard) -> _HeroText:
    """Wraps every row of the card against its width and works out where the stack starts (`text_top`)."""
    content_w = _CARD_W - 2 * MARGIN - 260
    title_content_w = _CARD_W - 2 * MARGIN - 150
    eyebrow = _hero_eyebrow(draw, card, content_w=content_w)
    subtitle = _hero_subtitle(draw, card, content_w=content_w)

    title_font = _font("extrabold", 76)
    lines = _wrap(draw, card.title, title_font, fit=LineFit(title_content_w, card.title_max_lines))
    meta_font = _font("regular", 38)
    # one fact per line: each already-complete fact only gets wrapped if it alone is too wide for the card
    facts = [
        (_wrap(draw, text, meta_font, fit=LineFit(content_w, 1))[0], color) for text, color in card.meta_lines if text
    ]
    text_top = _CARD_H - MARGIN - len(facts) * 48 - len(lines) * 92 - subtitle.h - eyebrow.h
    return _HeroText(
        eyebrow.line,
        eyebrow.h,
        subtitle.line,
        subtitle.h,
        subtitle.suffix,
        lines,
        facts,
        eyebrow.font,
        subtitle.font,
        title_font,
        meta_font,
        text_top,
    )


def _paste_poster(canvas, api: ApiClient, card: HeroCard, *, text_top: float) -> None:
    """The poster tile top-left, sized off the measured text stack (`text_top`): a text-light card gets a bigger one."""
    poster_r = 28
    poster_h = max(_POSTER_H_MIN, min(_POSTER_H_MAX, text_top - MARGIN - _POSTER_GAP))
    poster_w = min(_POSTER_W_MAX, round(poster_h * 2 / 3))
    poster_h = round(poster_w * 3 / 2)
    shadow, spad = _drop_shadow(poster_w, poster_h, poster_r, shadow=Shadow(blur=38, alpha=150))
    _paste(canvas, shadow, (MARGIN - spad, MARGIN - spad + 14))
    _paste(canvas, _poster_tile(api, card.poster_url, (poster_w, poster_h), radius=poster_r), (MARGIN, MARGIN))


def _draw_status_suffixed(canvas, xy, line: StatusLine, *, look: TextLook) -> None:
    """The subtitle row's own draw call: `line.text` (normal case, the title lines' own dark-stroke halo) in
    `look.fill`, then — if `line.status` is set — a dim " · " separator followed by the status text, green, or red when
    the status says ended. Used by the season card's show-name subtitle, which appends the show's own airing/ended
    status this way."""
    x, y = xy
    segments = [(line.text, look.fill)]
    if line.status:
        segments += [(" · ", _FG_DIM), (line.status[0], _RED if line.status[1] else _GREEN)]
    measure = _measure_draw()
    halo = TextLook(font=look.font, anchor="lm", stroke_width=2)
    boxes = []
    seg_x = x
    for text, _color in segments:
        boxes.append(_text_box((seg_x, y), text, halo))
        seg_x += measure.textlength(text, font=look.font)

    def paint(draw):
        seg_x = x
        for text, color in segments:
            draw.text(
                (seg_x, y), text, font=look.font, fill=color, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, 150)
            )
            seg_x += draw.textlength(text, font=look.font)

    _on_layer(canvas, _padded(_union(boxes)), paint)


def _paint_text(canvas, card: HeroCard, text: _HeroText) -> None:
    """The text stack, top to bottom: eyebrow, subtitle (with its status), title lines, then the meta facts."""
    tx = MARGIN
    ty = text.text_top
    if text.eyebrow_line:
        _draw_tracked_halo(
            canvas,
            (tx, ty + text.eyebrow_h / 2),
            text.eyebrow_line,
            look=TextLook(text.eyebrow_font, _ACCENT, tracking=3),
        )
        ty += text.eyebrow_h
    if text.subtitle_line:
        main, status = text.subtitle_line, None
        if text.subtitle_suffix and text.subtitle_line.endswith(text.subtitle_suffix):
            main = text.subtitle_line[: -len(text.subtitle_suffix)]
            status = card.subtitle_status
        _draw_status_suffixed(
            canvas, (tx, ty + text.subtitle_h / 2), StatusLine(main, status), look=TextLook(text.subtitle_font, _FG)
        )
        ty += text.subtitle_h
    for line in text.lines:
        _halo_text(
            canvas,
            (tx, ty),
            line,
            look=TextLook(text.title_font, _FG, "lt", stroke_width=3, stroke_fill=(0, 0, 0, 150)),
        )
        ty += 92
    for fact, color in text.facts:
        _halo_text(
            canvas,
            (tx, ty),
            fact,
            look=TextLook(text.meta_font, color, "lt", stroke_width=2, stroke_fill=(0, 0, 0, 130)),
        )
        ty += 48


def _hero_card(api: ApiClient, card: HeroCard) -> Path:
    """Shared shape for title/episode/season cards: full-bleed backdrop (or episode still) behind a bottom scrim, a
    top-left poster tile, the grade badge top-right, and eyebrow/subtitle/title/meta bottom-left — the same layout as
    home_view.py's `render_hero_card`, so a shared card reads as the same component the app already shows on its own
    home screen. Titles always wrap to fit rather than truncating early — see `title_max_lines`. `eyebrow` is a short,
    fixed category word ("TV SHOW", "EPISODE", "SEASON"); `subtitle` is the proper name (a show), drawn bigger in normal
    case. `meta_lines` are one fact per line, each coloured by the caller."""
    canvas = _bottom_scrim(_backdrop_layer(api, card.backdrop_url, _CARD_W, h=_CARD_H), (_CARD_W, _CARD_H))
    text = _measure_hero(_pil()[1].Draw(canvas), card)
    _paste_poster(canvas, api, card, text_top=text.text_top)
    if card.badge is not None:
        _grade_badge(canvas, GradeBadge(_CARD_W - MARGIN, MARGIN, card.badge, r=_BADGE_R))
    _paint_text(canvas, card, text)
    _branding_mark(canvas, _CARD_W - MARGIN, _CARD_H - MARGIN)
    out = _new_card_path(card.out_prefix)
    canvas.convert("RGB").save(out, "PNG")
    return out
