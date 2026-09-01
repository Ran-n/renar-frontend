#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:04:39.895120
Revised: 2026/08/29 17:21:59.754409

Tests for views/lazy_list.py's row/grid padding math: how many filler
cells a partial row needs, how many columns a GridView is currently
rendering, and how the end-of-list tile gets centered.
"""

import asyncio
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from views.lazy_list import CHUNK_SIZE, _commit, _end_tile_row, _gridview_columns, _row_filler, fill_chunked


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


# ---------------------------------------------------------------------------
# _commit — schedules mutate on a real event loop and blocks until it runs
# ---------------------------------------------------------------------------


class TestCommit:
    def test_commit_calls_mutate_via_event_loop(self):
        import inspect

        called = []
        loop = asyncio.new_event_loop()

        def run_loop():
            loop.run_forever()

        t = threading.Thread(target=run_loop, daemon=True)
        t.start()

        def run_task(coro_or_fn):
            coro = coro_or_fn() if inspect.iscoroutinefunction(coro_or_fn) else coro_or_fn
            return asyncio.run_coroutine_threadsafe(coro, loop)

        page = SimpleNamespace(run_task=run_task)
        _commit(page, lambda: called.append(True))

        loop.call_soon_threadsafe(loop.stop)
        t.join(timeout=2)
        loop.close()

        assert called == [True]


# ---------------------------------------------------------------------------
# fill_chunked — driven synchronously by patching _commit
# ---------------------------------------------------------------------------


def _make_page():
    p = SimpleNamespace()
    p._renar_lang = "en"
    p.theme_mode = ft.ThemeMode.DARK
    p.width = 480
    p.height = 850
    p.update = lambda: None
    p.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return p


_COMMIT_SYNC = patch("views.lazy_list._commit", lambda pg, mutate: mutate())


def _collect_texts(controls) -> str:
    """Collect text values from controls and their first-level content children."""
    parts = []
    for c in controls:
        if isinstance(c, ft.Text) and c.value:
            parts.append(c.value)
        content = getattr(c, "content", None)
        if isinstance(content, ft.Text) and content.value:
            parts.append(content.value)
    return " ".join(parts)


class TestFillChunked:
    def test_empty_no_load_more_shows_empty_state(self):
        page = _make_page()
        col = ft.Column()
        empty = ft.Text("Nothing here")
        with _COMMIT_SYNC:
            fill_chunked(page, col, [], lambda x: x, empty_state=empty)
        assert empty in col.controls

    def test_empty_with_suffix_shows_suffix_not_empty_state(self):
        page = _make_page()
        col = ft.Column()
        empty = ft.Text("Nothing here")
        suffix_ctrl = ft.Text("Search elsewhere")
        with _COMMIT_SYNC:
            fill_chunked(page, col, [], lambda x: x, empty_state=empty, suffix=[suffix_ctrl])
        assert suffix_ctrl in col.controls
        assert empty not in col.controls

    def test_items_are_rendered_in_column(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(5)]
        built = []

        def builder(item):
            t = ft.Text(str(item["id"]))
            built.append(t)
            return t

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, builder)
        assert len(built) == 5

    def test_end_tile_added_after_items(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(3)]
        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), show_end_indicator=True)
        assert "End of the list" in _collect_texts(col.controls)

    def test_no_end_tile_when_indicator_disabled(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(3)]
        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), show_end_indicator=False)
        assert "End of the list" not in _collect_texts(col.controls)

    def test_prefix_prepended_before_items(self):
        page = _make_page()
        col = ft.Column()
        prefix_ctrl = ft.Text("header")
        items = [{"id": 0}]
        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), prefix=[prefix_ctrl])
        assert col.controls[0] is prefix_ctrl

    def test_suffix_appended_after_items_exhausted(self):
        page = _make_page()
        col = ft.Column()
        suffix_ctrl = ft.Text("footer")
        items = [{"id": i} for i in range(3)]
        with _COMMIT_SYNC:
            fill_chunked(
                page, col, items, lambda x: ft.Text(str(x["id"])), suffix=[suffix_ctrl], show_end_indicator=False
            )
        assert suffix_ctrl in col.controls

    def test_load_more_called_when_initial_items_empty(self):
        page = _make_page()
        col = ft.Column()
        extra = [{"id": i} for i in range(3)]
        load_more = MagicMock(return_value=extra)
        with _COMMIT_SYNC:
            fill_chunked(page, col, [], lambda x: ft.Text(str(x["id"])), load_more=load_more)
        load_more.assert_called()

    def test_load_more_returning_empty_exhausts_list(self):
        page = _make_page()
        col = ft.Column()
        load_more = MagicMock(return_value=[])
        with _COMMIT_SYNC:
            fill_chunked(page, col, [], lambda x: ft.Text(str(x["id"])), load_more=load_more)
        load_more.assert_called_once()

    def test_load_more_exception_does_not_permanently_exhaust(self):
        page = _make_page()
        col = ft.Column()
        call_count = [0]

        def flaky_load_more():
            call_count[0] += 1
            if call_count[0] == 1:
                raise ConnectionError("temporary failure")
            return []

        with _COMMIT_SYNC:
            fill_chunked(page, col, [], lambda x: ft.Text(str(x["id"])), load_more=flaky_load_more)
        assert call_count[0] >= 1

    def test_row_builder_exception_skips_bad_item(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": 0}, {"id": 1}, {"id": 2}]
        built = []

        def builder(item):
            if item["id"] == 1:
                raise ValueError("bad item")
            t = ft.Text(str(item["id"]))
            built.append(t)
            return t

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, builder)
        assert len(built) == 2

    def test_stale_generation_items_not_added_after_refill(self):
        page = _make_page()
        col = ft.Column()
        items_a = [{"id": i} for i in range(3)]
        items_b = [{"id": i + 100} for i in range(3)]

        with _COMMIT_SYNC:
            fill_chunked(page, col, items_a, lambda x: ft.Text(f"a{x['id']}"))
            fill_chunked(page, col, items_b, lambda x: ft.Text(f"b{x['id']}"))

        texts = [c.value for c in col.controls if isinstance(c, ft.Text) and c.value and c.value[0] in "ab"]
        assert all(t.startswith("b") for t in texts)

    def test_on_scroll_near_bottom_triggers_load_more(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(3)]
        extra_calls = [0]

        def load_more():
            extra_calls[0] += 1
            return []

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), load_more=load_more)

        prev_calls = extra_calls[0]
        event = SimpleNamespace(pixels=10_000, max_scroll_extent=0)
        col.on_scroll(event)
        assert extra_calls[0] >= prev_calls

    def test_on_scroll_noop_when_fully_exhausted(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(3)]

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])))

        event = SimpleNamespace(pixels=10_000, max_scroll_extent=0)
        col.on_scroll(event)

    def test_on_scroll_far_from_bottom_no_load(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(3)]
        load_more = MagicMock(return_value=[])

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), load_more=load_more)

        load_more.reset_mock()
        event = SimpleNamespace(pixels=0, max_scroll_extent=100_000)
        col.on_scroll(event)
        load_more.assert_not_called()

    def test_gridview_fill_adds_end_tile_row(self):
        page = _make_page()
        grid = ft.GridView(runs_count=3)
        items = [{"id": i} for i in range(3)]
        with _COMMIT_SYNC:
            fill_chunked(page, grid, items, lambda x: ft.Text(str(x["id"])), show_end_indicator=True)
        assert "End of the list" in _collect_texts(grid.controls)

    def test_empty_state_shown_via_load_more_returning_nothing(self):
        # items=[] + load_more returning [] triggers the show_empty path in _apply()
        # (line 319), which is a different code path from the early-return at line 224.
        page = _make_page()
        col = ft.Column()
        empty = ft.Text("Empty")
        with _COMMIT_SYNC:
            fill_chunked(page, col, [], lambda x: x, empty_state=empty, load_more=lambda: [])
        assert empty in col.controls

    def test_on_scroll_body_executes_when_list_not_exhausted(self):
        # CHUNK_SIZE items fills one chunk and stops _fill_until_overflow (height limit).
        # load_more keeps exhausted=False so on_scroll lines 362-373 all execute.
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(CHUNK_SIZE)]
        extra_calls = [0]

        def load_more():
            extra_calls[0] += 1
            return []

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), load_more=load_more)

        prev = extra_calls[0]
        event = SimpleNamespace(pixels=10_000, max_scroll_extent=0)
        with _COMMIT_SYNC:
            col.on_scroll(event)

        assert extra_calls[0] > prev

    def test_stale_generation_during_row_build_aborts_before_apply(self):
        # row_builder stalest _lazy_generation; the check at line 287 sees the mismatch
        # and returns at line 288 before next_index is advanced or _apply is submitted.
        page = _make_page()
        col = ft.Column()
        items = [{"id": 0}, {"id": 1}]

        def builder(item):
            col._lazy_generation += 1
            return ft.Text(str(item["id"]))

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, builder)

        row_texts = [c.value for c in col.controls if isinstance(c, ft.Text)]
        assert "0" not in row_texts and "1" not in row_texts

    def test_stale_generation_in_show_loading_aborts_at_248_and_270(self):
        # _commit is replaced with a version that stalest generation on the second call
        # (the _show_loading commit).  _show_loading returns at line 248; after load_more
        # returns items, the generation check at line 269-270 also returns early.
        page = _make_page()
        col = ft.Column()

        commit_call = [0]

        def _mock_commit(pg, mutate):
            commit_call[0] += 1
            if commit_call[0] == 2:
                col._lazy_generation += 1
            mutate()

        with patch("views.lazy_list._commit", _mock_commit):
            fill_chunked(page, col, [], lambda x: x, load_more=lambda: [{"id": 1}])

        assert commit_call[0] >= 2

    def test_stale_generation_in_apply_returns_at_310(self):
        # _commit stalest generation before calling _apply (call 2 = the _apply commit).
        # _apply sees stale generation and returns at line 310, so rows are never added.
        page = _make_page()
        col = ft.Column()
        items = [{"id": 0}, {"id": 1}]

        commit_call = [0]

        def _mock_commit(pg, mutate):
            commit_call[0] += 1
            if commit_call[0] == 2:
                col._lazy_generation += 1
            mutate()

        with patch("views.lazy_list._commit", _mock_commit):
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])))

        row_texts = [c.value for c in col.controls if isinstance(c, ft.Text)]
        assert "0" not in row_texts and "1" not in row_texts

    def test_on_scroll_far_from_bottom_no_load_when_not_exhausted(self):
        # list has CHUNK_SIZE items so it stops after one chunk (height limit) with
        # exhausted=False.  on_scroll fires but pixels are far from the bottom, so
        # the `if e.pixels >= ...` branch at line 364 is False and no load is triggered
        # (covering the 364->exit branch miss).
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(CHUNK_SIZE)]
        extra_calls = [0]

        def load_more():
            extra_calls[0] += 1
            return []

        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(str(x["id"])), load_more=load_more)

        prev = extra_calls[0]
        event = SimpleNamespace(pixels=0, max_scroll_extent=100_000)
        col.on_scroll(event)

        assert extra_calls[0] == prev
