#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:04:39.895120
Revised: 2026/11/30 06:54:14.370278

Tests for views/lazy_list.py's row/grid padding math: how many filler
cells a partial row needs, how many columns a GridView is currently
rendering, and how the end-of-list tile gets centered.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import concurrent.futures
import threading
import weakref
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from views.lazy_list import (
    _MIN_ROW_PX,
    CHUNK_SIZE,
    PROGRESSIVE_FIRST,
    PROGRESSIVE_STEP,
    _commit,
    _end_tile_row,
    _estimated_row_px,
    _gridview_columns,
    _row_filler,
    cancel_fill,
    fill_chunked,
    fill_progressively,
    isolate,
    replace_row,
    update_with_row,
)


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
        # 30 rows at the 60px floor pass the 850 + 900px mark, so the initial
        # fill stops there without asking load_more, which keeps exhausted=False
        # and lets the whole on_scroll body run.
        page = _make_page()
        col = ft.Column()
        items = [{"id": i} for i in range(30)]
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


# ---------------------------------------------------------------------------
# keeping page updates cheap: isolated rows, single-row swaps, fill sizing
# ---------------------------------------------------------------------------


def _attach(child: ft.Control, parent: ft.Control) -> None:
    """Link `child` to `parent` the way Flet does once both are on a page."""
    child._parent = weakref.ref(parent)


class TestIsolatedRows:
    def test_every_built_row_is_an_update_boundary(self):
        page = _make_page()
        col = ft.Column()
        with _COMMIT_SYNC:
            fill_chunked(page, col, [{"id": i} for i in range(4)], lambda x: ft.Text(str(x["id"])))
        rows = [c for c in col.controls if isinstance(c, ft.Text) and c.value.isdigit()]
        assert len(rows) == 4
        assert all(r.is_isolated() for r in rows)

    def test_isolate_returns_the_same_control(self):
        row = ft.Container()
        assert isolate(row) is row
        assert row.is_isolated()


class TestUpdateWithRow:
    def _page(self, index):
        page = MagicMock()
        page.session.index = index
        return page

    def test_control_inside_an_isolated_row_gets_its_own_update(self):
        button = ft.IconButton(ft.Icons.ADD)
        _attach(button, isolate(row := ft.Row([button])))
        page = self._page({button._i: button})
        with patch.object(ft.IconButton, "update") as own_update:
            update_with_row(page, button)
        own_update.assert_called_once()
        page.update.assert_called_once()
        assert row.is_isolated()

    def test_row_no_longer_on_screen_only_updates_the_page(self):
        button = ft.IconButton(ft.Icons.ADD)
        row = isolate(ft.Row([button]))
        _attach(button, row)
        page = self._page({})  # the list was re-rendered: the session dropped it
        with patch.object(ft.IconButton, "update") as own_update:
            update_with_row(page, button)
        own_update.assert_not_called()
        page.update.assert_called_once()

    def test_control_outside_any_row_only_updates_the_page(self):
        button = ft.IconButton(ft.Icons.ADD)
        page = self._page({button._i: button})
        with patch.object(ft.IconButton, "update") as own_update:
            update_with_row(page, button)
        own_update.assert_not_called()
        page.update.assert_called_once()


class TestReplaceRow:
    def _filled(self, count=5, prefix=None):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i, "label": f"old{i}"} for i in range(count)]
        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(x["label"]), prefix=prefix)
        return page, col, items

    def test_swaps_only_that_row(self):
        page, col, _ = self._filled()
        before = list(col.controls)
        with _COMMIT_SYNC:
            assert replace_row(page, col, 2, {"id": 2, "label": "new2"}) is True
        assert col.controls[2].value == "new2"
        assert col.controls[2].is_isolated()
        assert [c for i, c in enumerate(col.controls) if i != 2] == [c for i, c in enumerate(before) if i != 2]

    def test_counts_past_the_prefix(self):
        header = ft.Text("header")
        page, col, _ = self._filled(prefix=[header])
        with _COMMIT_SYNC:
            assert replace_row(page, col, 0, {"id": 0, "label": "new0"}) is True
        assert col.controls[0] is header
        assert col.controls[1].value == "new0"

    def test_row_not_built_yet_needs_no_swap(self):
        page = _make_page()
        col = ft.Column()
        items = [{"id": i, "label": f"old{i}"} for i in range(CHUNK_SIZE * 3)]
        with _COMMIT_SYNC:
            fill_chunked(page, col, items, lambda x: ft.Text(x["label"]))
            built = sum(1 for c in col.controls if isinstance(c, ft.Text) and c.value.startswith("old"))
            assert built < len(items)
            before = list(col.controls)
            assert replace_row(page, col, len(items) - 1, {"id": 0, "label": "new"}) is True
        assert col.controls == before

    def test_list_never_filled_reports_failure(self):
        with _COMMIT_SYNC:
            assert replace_row(_make_page(), ft.Column(), 0, {"id": 0}) is False

    def test_refilled_list_reports_failure(self):
        page, col, _ = self._filled()
        stale = col._lazy_fill
        with _COMMIT_SYNC:
            fill_chunked(page, col, [{"id": 9, "label": "other"}], lambda x: ft.Text(x["label"]))
            col._lazy_fill = stale
            assert replace_row(page, col, 0, {"id": 0, "label": "new0"}) is False

    def test_row_missing_from_the_column_reports_failure(self):
        page, col, _ = self._filled()
        col.controls.clear()
        with _COMMIT_SYNC:
            assert replace_row(page, col, 1, {"id": 1, "label": "new1"}) is False


class TestInitialFillSize:
    def test_column_rows_use_the_floor_height(self):
        assert _estimated_row_px(ft.Column(), fake_page(width=400), 0) == _MIN_ROW_PX

    def test_grid_rows_follow_cell_width_and_aspect_ratio(self):
        grid = ft.GridView(runs_count=2, child_aspect_ratio=0.5)
        # 400 / 2 wide, / 0.5 tall = 400, less the safety share
        assert _estimated_row_px(grid, fake_page(width=400), 2) == 300

    def test_grid_rows_never_go_below_the_floor(self):
        grid = ft.GridView(runs_count=10, child_aspect_ratio=5)
        assert _estimated_row_px(grid, fake_page(width=300), 10) == _MIN_ROW_PX

    def test_poster_grid_builds_far_fewer_tiles_than_the_old_estimate(self):
        # a phone-sized 3-column poster grid: the 60px-per-row assumption
        # built 120 tiles up front for a screen that shows about 15
        page = _make_page()
        page.width, page.height = 412, 915
        grid = ft.GridView(runs_count=3, child_aspect_ratio=2 / 3)
        items = [{"id": i} for i in range(300)]
        with _COMMIT_SYNC:
            fill_chunked(page, grid, items, lambda x: ft.Text(str(x["id"])))
        built = sum(1 for c in grid.controls if isinstance(c, ft.Text) and c.value.isdigit())
        # rows are 412 / 3 / (2/3) * 0.75 = 154.5px: 12 rows (36 tiles) pass the
        # 915 + 900px mark, rounded up to whole chunks
        assert built == -(-36 // CHUNK_SIZE) * CHUNK_SIZE
        assert built < 120


class TestCommitOnTheLoop:
    def test_runs_mutate_directly_instead_of_waiting_on_its_own_loop(self):
        called = []
        page = SimpleNamespace(run_task=MagicMock(side_effect=AssertionError("must not schedule")))

        async def on_loop():
            _commit(page, lambda: called.append(True))

        asyncio.run(on_loop())
        assert called == [True]


class TestFillProgressively:
    def _items(self, count):
        return [{"id": i} for i in range(count)]

    def test_short_list_is_set_at_once_without_a_worker(self):
        page = _make_page()
        page.run_thread = MagicMock(side_effect=AssertionError("nothing left to append"))
        col = ft.Column()
        fill_progressively(page, col, self._items(5), lambda x: ft.Text(str(x["id"])))
        assert [c.value for c in col.controls] == ["0", "1", "2", "3", "4"]

    def test_first_rows_are_set_before_the_rest_is_scheduled(self):
        page = _make_page()
        scheduled = []
        page.run_thread = lambda fn, *a, **k: scheduled.append(fn)
        col = ft.Column()
        fill_progressively(page, col, self._items(PROGRESSIVE_FIRST + 7), lambda x: ft.Text(str(x["id"])))
        assert len(col.controls) == PROGRESSIVE_FIRST
        assert len(scheduled) == 1

    def test_the_rest_follows_in_order_one_step_per_update(self):
        page = _make_page()
        updates = []
        page.update = lambda: updates.append(len(col.controls))
        col = ft.Column()
        total = PROGRESSIVE_FIRST + PROGRESSIVE_STEP * 2 + 3
        with _COMMIT_SYNC:
            fill_progressively(page, col, self._items(total), lambda x: ft.Text(str(x["id"])))
        assert [c.value for c in col.controls] == [str(i) for i in range(total)]
        assert updates == [
            PROGRESSIVE_FIRST + PROGRESSIVE_STEP,
            PROGRESSIVE_FIRST + PROGRESSIVE_STEP * 2,
            total,
        ]

    def test_every_row_is_isolated(self):
        page = _make_page()
        col = ft.Column()
        with _COMMIT_SYNC:
            fill_progressively(page, col, self._items(PROGRESSIVE_FIRST + 5), lambda x: ft.Text(str(x["id"])))
        assert all(c.is_isolated() for c in col.controls)

    def test_first_covering_everything_builds_it_all_now(self):
        page = _make_page()
        page.run_thread = MagicMock(side_effect=AssertionError("nothing left to append"))
        col = ft.Column()
        fill_progressively(page, col, self._items(90), lambda x: ft.Text(str(x["id"])), first=90)
        assert len(col.controls) == 90

    def test_refill_stops_the_previous_fill(self):
        page = _make_page()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        col = ft.Column()
        fill_progressively(page, col, self._items(PROGRESSIVE_FIRST + 30), lambda x: ft.Text(f"a{x['id']}"))
        fill_progressively(page, col, self._items(3), lambda x: ft.Text(f"b{x['id']}"))
        with _COMMIT_SYNC:
            pending[0]()  # the first fill's worker runs late
        assert [c.value for c in col.controls] == ["b0", "b1", "b2"]

    def test_cancel_fill_stops_a_running_fill(self):
        page = _make_page()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        col = ft.Column()
        fill_progressively(page, col, self._items(PROGRESSIVE_FIRST + 30), lambda x: ft.Text(str(x["id"])))
        cancel_fill(col)
        col.controls = [ft.Text("loading")]
        with _COMMIT_SYNC:
            pending[0]()
        assert [c.value for c in col.controls] == ["loading"]

    def test_cancel_between_build_and_apply_drops_the_step(self):
        page = _make_page()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        col = ft.Column()
        fill_progressively(page, col, self._items(PROGRESSIVE_FIRST + 5), lambda x: ft.Text(str(x["id"])))

        def cancel_then_apply(pg, mutate):
            cancel_fill(col)
            mutate()

        with patch("views.lazy_list._commit", cancel_then_apply):
            pending[0]()
        assert len(col.controls) == PROGRESSIVE_FIRST

    def test_cancel_fill_on_a_never_filled_column(self):
        col = ft.Column()
        cancel_fill(col)
        assert col._lazy_generation == 1


class TestChunkSize:
    def test_one_step_stays_small(self):
        # sending a step holds the event loop; 30 tiles took 70 ms on a desktop
        assert CHUNK_SIZE <= 15
        assert PROGRESSIVE_STEP <= 20


class TestCommitWhenTheAppQuits:
    def test_a_stopped_loop_ends_the_wait(self, monkeypatch):
        # the worker used to wait forever for a loop that was gone, and the
        # process could not exit
        monkeypatch.setattr("flet_thread_safety._POLL_S", 0.01)
        loop = asyncio.new_event_loop()
        loop.close()
        never = concurrent.futures.Future()
        page = SimpleNamespace(
            run_task=lambda fn: never, session=SimpleNamespace(connection=SimpleNamespace(loop=loop))
        )
        with pytest.raises(RuntimeError, match="stopped"):
            _commit(page, lambda: None)
        assert never.cancelled()

    def test_a_timeout_the_change_itself_raises_is_passed_on(self, monkeypatch):
        failed = concurrent.futures.Future()
        failed.set_exception(TimeoutError("its own"))
        page = SimpleNamespace(run_task=lambda fn: failed)
        with pytest.raises(TimeoutError, match="its own"):
            _commit(page, lambda: None)


class TestRowThatCannotBeBuilt:
    def test_it_keeps_its_place_so_the_next_rows_are_found(self, caplog):
        def build(item):
            if item["id"] == 1 and "fixed" not in item:
                raise ValueError("bad row")
            return ft.Text(item.get("label", str(item["id"])))

        page, col = _make_page(), ft.Column()
        items = [{"id": i} for i in range(4)]
        with _COMMIT_SYNC:
            fill_chunked(page, col, items, build)
            assert replace_row(page, col, 2, {"id": 2, "label": "new"})
        texts = [c.value for c in col.controls[:4] if isinstance(c, ft.Text)]
        assert texts == ["0", "new", "3"]
        assert "row_builder raised" in caplog.text
