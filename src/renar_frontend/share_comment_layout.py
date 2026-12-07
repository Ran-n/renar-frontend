#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.343550
Revised: 2026/12/07 17:22:55.362498

Measures a comment share card before anything is drawn: fonts, fixed sizes, the wrapped header and
quote lines, and the y position of every block.
"""

from dataclasses import dataclass

from share_canvas import _measuring_draw
from share_footer import _branding_box_h
from share_text import LineFit, _font, _wrap

# The comment card is drawn at this scale: every size in it is a 900px-wide design value times this.
_COMMENT_SCALE = 1.6


def _cs(px: float) -> int:
    return round(px * _COMMENT_SCALE)


@dataclass(frozen=True)
class CommentCard:
    """What a comment card shows: the commented title, the quote, its author and its reactions."""

    title: str
    poster_url: str | None
    comment_text: str
    author_name: str
    author_avatar: str | None = None
    author_ring_color: str | None = None
    author_name_color: str | None = None
    author_badge: str | None = None
    author_seen: bool = False
    author_rating: int | None = None
    created_at: str | None = None
    likes: int = 0
    dislikes: int = 0
    kind: str | None = None
    show_title: str | None = None
    episode_label: str | None = None


@dataclass(frozen=True)
class _CommentFonts:
    eyebrow: object
    subtitle: object
    title: object
    meta: object
    author: object
    quote: object


@dataclass(frozen=True)
class _CommentMetrics:
    """The card's fixed sizes, in canvas pixels."""

    panel_w: int
    pad: int
    radius: int
    divider_gap: int
    avatar_r: int
    author_row_h: int
    quote_gap: int
    quote_mark_h: int
    quote_line_h: int
    date_gap: int
    date_line_h: int
    reactions_gap: int
    bottom_band_h: int
    brand_scale: float


@dataclass(frozen=True)
class _CommentHeader:
    """The header block: the poster tile beside the eyebrow, subtitle and title lines."""

    eyebrow_line: str | None
    subtitle_line: str | None
    title_line: list[str]
    h: int
    text_stack_h: int
    eyebrow_h: int
    eyebrow_gap: int
    subtitle_h: int
    subtitle_gap: int
    title_line_h: int


@dataclass(frozen=True)
class _CommentFlow:
    """The y positions of each block, top to bottom. `date_y` is None when the comment has no date."""

    rule_y: int
    author_top: int
    quote_top: int
    date_y: int | None
    bottom_y: int


@dataclass(frozen=True)
class _CommentLayout:
    """Every measure of a comment card, worked out before anything is drawn."""

    panel_h: int
    metrics: _CommentMetrics
    fonts: _CommentFonts
    quote_lines: list[str]
    header: _CommentHeader
    flow: _CommentFlow


def _comment_fonts() -> _CommentFonts:
    return _CommentFonts(
        eyebrow=_font("extrabold", _cs(15)),
        subtitle=_font("semibold", _cs(20)),
        title=_font("extrabold", _cs(30)),
        meta=_font("medium", _cs(18)),
        author=_font("semibold", _cs(24)),
        quote=_font("semibold", _cs(38)),
    )


def _comment_metrics() -> _CommentMetrics:
    avatar_r = _cs(32)
    return _CommentMetrics(
        panel_w=_cs(900),
        pad=_cs(48),
        radius=_cs(32),
        divider_gap=_cs(28),
        avatar_r=avatar_r,
        author_row_h=2 * avatar_r,
        quote_gap=_cs(36),
        quote_mark_h=_cs(40),
        quote_line_h=_cs(48),
        date_gap=_cs(16),
        date_line_h=_cs(30),
        reactions_gap=_cs(32),
        bottom_band_h=max(_cs(34), _branding_box_h(0.55 * _COMMENT_SCALE)),
        brand_scale=0.55 * _COMMENT_SCALE,
    )


def _comment_header(card: CommentCard, fonts: _CommentFonts, measure_draw, *, text_w: int) -> _CommentHeader:
    eyebrow_line = (
        _wrap(measure_draw, (card.kind or "").upper(), fonts.eyebrow, fit=LineFit(text_w, 1))[0] if card.kind else None
    )
    subtitle_line = (
        _wrap(measure_draw, card.show_title, fonts.subtitle, fit=LineFit(text_w, 1))[0]
        if card.episode_label and card.show_title
        else None
    )
    display_title = f"{card.episode_label} · {card.title}" if card.episode_label else card.title
    title_line = _wrap(measure_draw, display_title, fonts.title, fit=LineFit(text_w, 2))
    eyebrow_h = _cs(22) if eyebrow_line else 0
    eyebrow_gap = _cs(10) if eyebrow_line else 0
    subtitle_h = _cs(28) if subtitle_line else 0
    subtitle_gap = _cs(6) if subtitle_line else 0
    title_line_h = _cs(38)
    text_stack_h = eyebrow_h + eyebrow_gap + subtitle_h + subtitle_gap + len(title_line) * title_line_h
    return _CommentHeader(
        eyebrow_line=eyebrow_line,
        subtitle_line=subtitle_line,
        title_line=title_line,
        h=max(_cs(144), text_stack_h),  # the poster tile is 144 tall
        text_stack_h=text_stack_h,
        eyebrow_h=eyebrow_h,
        eyebrow_gap=eyebrow_gap,
        subtitle_h=subtitle_h,
        subtitle_gap=subtitle_gap,
        title_line_h=title_line_h,
    )


def _comment_flow(
    card: CommentCard, header: _CommentHeader, quote_lines: list[str], *, m: _CommentMetrics
) -> _CommentFlow:
    """The vertical flow of the card, in the order it is drawn: the rule under the header, the author row, the quote,
    the date, and the reactions band."""
    rule_y = m.pad + header.h + m.divider_gap
    author_top = rule_y + round(m.divider_gap * 0.6)
    quote_top = author_top + m.author_row_h + m.quote_gap
    quote_end = quote_top + m.quote_mark_h + len(quote_lines) * m.quote_line_h
    date_y = quote_end + m.date_gap if card.created_at else None
    bottom_y = (date_y + m.date_line_h if date_y is not None else quote_end) + m.reactions_gap
    return _CommentFlow(rule_y=rule_y, author_top=author_top, quote_top=quote_top, date_y=date_y, bottom_y=bottom_y)


def _measure_comment(card: CommentCard) -> _CommentLayout:
    """Every position and size of the card, before it is drawn."""
    fonts = _comment_fonts()
    m = _comment_metrics()
    measure_draw = _measuring_draw()
    quote_lines = _wrap(measure_draw, card.comment_text, fonts.quote, fit=LineFit(m.panel_w - 2 * m.pad, 7))
    # the poster tile is 96 wide, with 24 of air before the text
    header = _comment_header(card, fonts, measure_draw, text_w=m.panel_w - 2 * m.pad - _cs(96) - _cs(24))
    flow = _comment_flow(card, header, quote_lines, m=m)
    panel_h = _comment_panel_h(card, header, m=m, quote_line_count=len(quote_lines))
    return _CommentLayout(panel_h=panel_h, metrics=m, fonts=fonts, quote_lines=quote_lines, header=header, flow=flow)


def _comment_panel_h(card: CommentCard, header: _CommentHeader, *, m: _CommentMetrics, quote_line_count: int) -> int:
    """The panel's height: the header, the author row, the quote, the date when there is one, the reactions band."""
    quote_block_h = m.quote_mark_h + quote_line_count * m.quote_line_h
    date_block_h = (m.date_gap + m.date_line_h) if card.created_at else 0
    return round(
        m.pad
        + header.h
        + m.divider_gap
        + m.author_row_h
        + m.quote_gap
        + quote_block_h
        + date_block_h
        + m.reactions_gap
        + m.bottom_band_h
        + m.pad
    )
