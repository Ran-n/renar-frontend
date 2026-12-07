#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.341717
Revised: 2026/12/07 17:22:55.489577

The episode grid share card: the veiled backdrop, the show's name and source column, the poster, and the grid of
grades from share_grid.py laid over them.
"""

from dataclasses import dataclass
from pathlib import Path

from api_client import ApiClient
from share_canvas import _drop_shadow, _paste, _pil
from share_cover import _backdrop_layer, _poster_tile
from share_files import _new_card_path
from share_footer import _branding_mark
from share_grid import _Area, _draw_grid
from share_palette import _ACCENT, _CARD_H, _CARD_W, _FG, _FG_DIM
from share_text import LineFit, TextLook, _draw_tracked_halo, _font, _halo_text, _wrap

_MARGIN = 80
_SIDE_W = 520  # poster + titles column
_HEADER_H = 54  # the season numbers above the columns


@dataclass(frozen=True)
class GridCard:
    """What the episode grid card shows: the show's name, the category `kind`, the `source_label` naming whose grades
    the cells are, and the poster and backdrop art. The grades themselves are passed to the builder."""

    show_title: str
    kind: str | None = None
    source_label: str | None = None
    poster_url: str | None = None
    backdrop_url: str | None = None


def _veiled_backdrop(api: ApiClient, backdrop_url: str | None):
    """The backdrop under a flat dark veil, not the hero card's bottom gradient: the grid covers the whole frame, so
    every part of it needs the same contrast."""
    Image, _, _, _ = _pil()
    canvas = _backdrop_layer(api, backdrop_url, _CARD_W, h=_CARD_H)
    return Image.alpha_composite(canvas, Image.new("RGBA", canvas.size, (20, 20, 20, 205)))


def _draw_side_column(canvas, card: GridCard) -> int:
    """The eyebrow, the show's name and the source line, down the left column. Returns the y below the last line."""
    draw = _pil()[1].Draw(canvas)
    ty = _MARGIN
    if card.kind:
        eyebrow_font = _font("extrabold", 34)
        for text in _wrap(draw, card.kind.upper(), eyebrow_font, fit=LineFit(_SIDE_W, 2)):
            _draw_tracked_halo(canvas, (_MARGIN, ty + 26), text, look=TextLook(eyebrow_font, _ACCENT, tracking=3))
            ty += 52
        ty += 14  # clear of the title's ascenders
    title_font = _font("extrabold", 64)
    title_look = TextLook(title_font, _FG, "lt", stroke_width=3, stroke_fill=(0, 0, 0, 150))
    for text in _wrap(draw, card.show_title, title_font, fit=LineFit(_SIDE_W, 3)):
        _halo_text(canvas, (_MARGIN, ty), text, look=title_look)
        ty += 78
    if card.source_label:
        source_font = _font("regular", 38)
        source_look = TextLook(source_font, _FG_DIM, "lt", stroke_width=2, stroke_fill=(0, 0, 0, 130))
        for text in _wrap(draw, card.source_label, source_font, fit=LineFit(_SIDE_W, 2)):
            _halo_text(canvas, (_MARGIN, ty + 8), text, look=source_look)
            ty += 50
    return ty


def _paste_poster(canvas, api: ApiClient, poster_url: str | None, *, ty: int) -> None:
    """The show's poster bottom-left, under the side column's text, when there is room for one at least 240px tall."""
    poster_h = min(_CARD_H - _MARGIN - (ty + 40), 600)
    if poster_h < 240:
        return
    poster_w = round(poster_h * 2 / 3)
    shadow, pad = _drop_shadow(poster_w, poster_h, 28)
    _paste(canvas, shadow, (_MARGIN - pad, _CARD_H - _MARGIN - poster_h - pad + 10))
    tile = _poster_tile(api, poster_url, (poster_w, poster_h), radius=28)
    _paste(canvas, tile, (_MARGIN, _CARD_H - _MARGIN - poster_h))


def build_episode_grid_card(
    api: ApiClient, card: GridCard, seasons: list[tuple[int, list[int | float | None]]]
) -> Path:
    """Whole-show episode-grade card: one column per season, one cell per
    episode going down the column, each cell colored by its grade's tier
    (the same bands as every rating chip in the app, Tyrian purple at 99,
    a rainbow at 100) with the grade number on it. The grade is None for an
    episode with no grade from the chosen source: those are grey cells.
    `source_label` names whose grades these are on the card.

    The show's poster and name sit in a left column; the grid takes the
    rest, scaled to fit whatever the show's shape is. On a very long show
    the cells get small: under _GRID_NUMBER_MIN_CELL pixels the numbers are
    dropped and the colors alone carry the card, rather than printing
    digits nobody can read.
    """
    canvas = _veiled_backdrop(api, card.backdrop_url)
    ty = _draw_side_column(canvas, card)
    _paste_poster(canvas, api, card.poster_url, ty=ty)
    area_x = _MARGIN + _SIDE_W + 60  # right of the side column
    area_y = _MARGIN + _HEADER_H
    area = _Area(area_x, area_y, _CARD_W - _MARGIN - area_x, _CARD_H - _MARGIN - 150 - area_y)
    _draw_grid(canvas, seasons, area)
    _branding_mark(canvas, _CARD_W - _MARGIN, _CARD_H - _MARGIN)
    out = _new_card_path("grid")
    canvas.convert("RGB").save(out, "PNG")
    return out
