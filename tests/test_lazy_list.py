#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:04:39.895120
Revised: 2026/08/20 10:49:54.444452

Tests for views/lazy_list.py's row/grid padding math: how many filler
cells a partial row needs, how many columns a GridView is currently
rendering, and how the end-of-list tile gets centered.
"""

from types import SimpleNamespace

import flet as ft

from views.lazy_list import _end_tile_row, _gridview_columns, _row_filler


def fake_page(width=None):
    return SimpleNamespace(width=width)


class TestRowFiller:
    def test_single_column_never_needs_filling(self):
        assert _row_filler(5, columns=1) == []

    def test_zero_columns_never_needs_filling(self):
        assert _row_filler(5, columns=0) == []

    def test_next_index_lands_on_a_fresh_row_needs_no_filler(self):
        assert _row_filler(6, columns=3) == []  # 6 % 3 == 0

    def test_partial_row_gets_exactly_enough_fillers_to_complete_it(self):
        fillers = _row_filler(7, columns=3)  # 7 % 3 == 1, row has 2 slots left
        assert len(fillers) == 2
        assert all(isinstance(f, ft.Container) and f.opacity == 0 for f in fillers)

    def test_last_column_of_the_row_needs_a_single_filler(self):
        assert len(_row_filler(4, columns=3)) == 2  # 4 % 3 == 1


class TestGridviewColumns:
    def test_non_gridview_column_returns_zero(self):
        assert _gridview_columns(ft.Column(), fake_page()) == 0

    def test_runs_count_grid_returns_it_directly(self):
        grid = ft.GridView(runs_count=4)
        assert _gridview_columns(grid, fake_page()) == 4

    def test_max_extent_grid_estimates_columns_from_page_width(self):
        # available = (page.width or 480) - 20; columns = ceil((available + spacing) / (max_extent + spacing))
        # = ceil((980 - 20 + 10) / (150 + 10)) = ceil(970 / 160) = 7
        # runs_count must be explicitly None: flet's own GridView default is
        # 1, not None, which would short-circuit before the max_extent path.
        grid = ft.GridView(max_extent=150, spacing=10, runs_count=None)
        assert _gridview_columns(grid, fake_page(width=980)) == 7

    def test_max_extent_grid_falls_back_to_480_width_when_unset(self):
        grid = ft.GridView(max_extent=150, spacing=10, runs_count=None)
        assert _gridview_columns(grid, fake_page(width=None)) == _gridview_columns(grid, fake_page(width=480))

    def test_max_extent_grid_never_returns_fewer_than_one_column(self):
        grid = ft.GridView(max_extent=10_000, spacing=0, runs_count=None)
        assert _gridview_columns(grid, fake_page(width=100)) == 1

    def test_neither_runs_count_nor_max_extent_set_returns_zero(self):
        grid = ft.GridView(runs_count=None)
        assert _gridview_columns(grid, fake_page()) == 0

    def test_max_extent_grid_with_default_runs_count_still_estimates_columns(self):
        # explore_view.py builds its grid with only max_extent set, leaving
        # runs_count at flet's own default of 1 (not None) — the earlier
        # tests above sidestepped this by passing runs_count=None explicitly,
        # which let a bug ship where a truthy default runs_count of 1
        # short-circuited before max_extent was ever checked.
        grid = ft.GridView(max_extent=150, spacing=10)
        assert _gridview_columns(grid, fake_page(width=980)) == 7


class TestEndTileRow:
    def test_single_column_returns_just_the_end_tile(self):
        row = _end_tile_row(fake_page(), columns=1)
        assert len(row) == 1

    def test_multi_column_centers_the_tile_with_symmetric_fillers(self):
        row = _end_tile_row(fake_page(), columns=5)
        assert len(row) == 5
        leading = row[:2]
        trailing = row[3:]
        assert all(isinstance(c, ft.Container) and c.opacity == 0 for c in leading)
        assert all(isinstance(c, ft.Container) and c.opacity == 0 for c in trailing)

    def test_even_column_count_puts_one_more_filler_on_the_trailing_side(self):
        row = _end_tile_row(fake_page(), columns=4)
        assert len(row) == 4
        # leading = (4-1)//2 = 1, trailing = 4-1-1 = 2
        leading_fillers = row[:1]
        trailing_fillers = row[2:]
        assert len(leading_fillers) == 1
        assert len(trailing_fillers) == 2
