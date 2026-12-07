#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.459106

The grid of the episode grid share card: how the grid is sized to its area, the coloured grade cells, and the painter
that lays the season columns and labels down.
"""

from dataclasses import dataclass

from share_badges import _text_on
from share_canvas import SUPERSAMPLE, _paste, _pil
from share_palette import _FG_DIM, _RAINBOW, _score_color
from share_text import TextLook, _font, _halo_text

# An ungraded (or unwatched) episode: a filled cell the same size and shape
# as a graded one, just colorless — never omitted and never an outline, so
# the grid keeps its shape and a gap reads as "no grade", not "no episode".
_GRID_EMPTY = (88, 82, 76)


_GRID_CELL_MAX = 96  # a short show doesn't blow its few cells up to poster size


_GRID_NUMBER_MIN_CELL = 30  # below this a two-digit grade is no longer legible


@dataclass(frozen=True)
class _Area:
    """A rectangle on the card, in canvas pixels."""

    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class _Grid:
    """Where the grid's cells go: the left edge `x0` of the first column, the `top` row's y, the cell and gap sizes,
    and `label_every`, the column step between season numbers."""

    x0: int
    top: int
    cell: int
    gap: int
    label_every: int


def grid_cell_size(columns: int, rows: int, area_w: int, *, area_h: int) -> tuple[int, int]:
    """(cell, gap) in pixels for a `columns` x `rows` grid of square cells
    that fits `area_w` x `area_h`: as big as fits, never over
    _GRID_CELL_MAX, with a gap of about an eighth of a cell (at least 2px)."""
    if columns <= 0 or rows <= 0:
        return 0, 0
    # cell + gap = pitch; gap = pitch / 9 keeps the 1:8 gap:cell ratio
    pitch = min((area_w + area_w / (9 * columns)) / columns, (area_h + area_h / (9 * rows)) / rows)
    cell = min(_GRID_CELL_MAX, int(pitch * 8 / 9))
    gap = max(2, round(cell / 8))
    # the rounding above can overshoot by a pixel or two on a tight grid
    while cell > 1 and (columns * cell + (columns - 1) * gap > area_w or rows * cell + (rows - 1) * gap > area_h):
        cell -= 1
        gap = max(2, round(cell / 8))
    return cell, gap


def _cell_fill(v: int | None, big: int):
    """A `big`-sided square in the grade's colour (the rainbow for a 100, grey ungraded), and the colour the digits
    are matched against."""
    Image = _pil()[0]
    if v == 100:
        fill = Image.new("RGB", (len(_RAINBOW), 1))
        fill.putdata(_RAINBOW)
        fill = fill.resize((big, big), Image.BILINEAR).convert("RGBA")
        return fill, (255, 235, 59)  # the gradient's light middle: dark digits read on all of it
    color = _GRID_EMPTY if v is None else _score_color(v)
    return Image.new("RGBA", (big, big), (*color, 255)), color


def _grid_cell(size: int, value: int | float | None):
    """One square cell: score-colored (rainbow at 100, grey when ungraded),
    with the grade on it when the cell is big enough to read. Drawn at 4x
    and downsampled so the rounded corners don't stair-step."""
    Image, ImageDraw, _, _ = _pil()
    big = size * SUPERSAMPLE
    v = None if value is None else max(0, min(100, round(float(value))))
    fill, text_base = _cell_fill(v, big)
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big, big), radius=round(big * 0.2), fill=255)
    fill.putalpha(mask)
    cell = fill.resize((size, size), Image.LANCZOS)
    if v is not None and size >= _GRID_NUMBER_MIN_CELL:
        font = _font("extrabold", max(12, round(size * (0.36 if v == 100 else 0.44))))
        ImageDraw.Draw(cell).text((size / 2, size / 2), str(v), font=font, fill=_text_on(text_base), anchor="mm")
    return cell


def _grid_layout(area: _Area, columns: int, rows: int) -> _Grid | None:
    """Sizes the grid to fit `area`, centred across it; None when there is nothing to draw."""
    cell, gap = grid_cell_size(columns, rows, area.w, area_h=area.h)
    if cell <= 0:
        return None
    grid_w = columns * cell + (columns - 1) * gap
    x0 = area.x + (area.w - grid_w) // 2
    # season numbers thin out when the columns are too narrow for them
    label_every = 1 if cell >= _GRID_NUMBER_MIN_CELL else max(1, round(_GRID_NUMBER_MIN_CELL * 1.6 / (cell + gap)))
    return _Grid(x0=x0, top=area.y, cell=cell, gap=gap, label_every=label_every)


class _GridPainter:
    """Paints the grid's season labels and grade cells onto `canvas`, reusing each distinct cell image."""

    def __init__(self, canvas, grid: _Grid):
        self._canvas = canvas
        self._grid = grid
        self._cells: dict[int | None, object] = {}

    def _cell(self, key: int | None):
        if key not in self._cells:
            self._cells[key] = _grid_cell(self._grid.cell, key)
        return self._cells[key]

    def season_label(self, number: int, x: float) -> None:
        look = TextLook(
            _font("semibold", max(14, min(34, round(self._grid.cell * 0.5)))),
            _FG_DIM,
            "mb",
            stroke_width=2,
            stroke_fill=(0, 0, 0, 130),
        )
        _halo_text(self._canvas, (x + self._grid.cell / 2, self._grid.top - 14), str(number), look=look)

    def column(self, x: int, grades: list[int | float | None]) -> None:
        """One season's column: a cell per episode, top to bottom."""
        grid = self._grid
        for row, grade in enumerate(grades):
            key = None if grade is None else max(0, min(100, round(float(grade))))
            _paste(self._canvas, self._cell(key), (x, grid.top + row * (grid.cell + grid.gap)))


def _draw_grid(canvas, seasons: list[tuple[int, list[int | float | None]]], area: _Area) -> None:
    columns = len(seasons)
    rows = max((len(grades) for _number, grades in seasons), default=0)
    grid = _grid_layout(area, columns, rows)
    if grid is None:
        return
    painter = _GridPainter(canvas, grid)
    for column, (number, grades) in enumerate(seasons):
        x = grid.x0 + column * (grid.cell + grid.gap)
        if column % grid.label_every == 0:
            painter.season_label(number, x)
        painter.column(x, grades)
