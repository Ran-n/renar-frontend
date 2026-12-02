#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/30 08:44:15.648164

The Upcoming screen's runtime pieces, run for real: the saved filters (an
in-memory SharedPreferences), the fade overlay, the history insert with its
size-change wait and scroll correction, the back-to-today jump, and the
"load older" bookkeeping. The view's own closure cells give access to its
state, so each test drives the real coroutine rather than a stand-in.
"""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from test_upcoming_view import _base_entry, _Screen

import views.home.upcoming_view as upcoming_mod
from api_client import ApiClient
from views.home.upcoming_view import load_upcoming_filters, save_upcoming_filters


class _Harness(_Screen):
    """A _Screen that keeps the tasks the view hands to page.run_task, unrun.

    The coroutines are run by the test itself, so each one can be inspected
    and driven step by step.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.tasks: dict = {}

    def _run_task(self, fn, *args):
        self.tasks[fn.__name__] = (fn, args)


class _Prefs:
    """In-memory stand-in for ft.SharedPreferences (async get/set)."""

    def __init__(self, store: dict):
        self.store = store

    async def set(self, key, value):
        self.store[key] = value

    async def get(self, key):
        return self.store.get(key)


class _BrokenPrefs:
    async def get(self, key):
        raise RuntimeError("no prefs")

    async def set(self, key, value):
        raise RuntimeError("no prefs")


def _api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.user_id = 7
    return api


class TestSavedFilters:
    def test_saved_filters_come_back_as_they_were_stored(self, monkeypatch):
        store: dict = {}
        monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs(store))
        api = _api()
        asyncio.run(save_upcoming_filters(api, "show", None))
        assert store == {
            "renar.upcoming.filter_type.7": "show",
            "renar.upcoming.filter_status.7": upcoming_mod._ALL_SENTINEL,
        }
        assert asyncio.run(load_upcoming_filters(api)) == ("show", None)

    def test_nothing_saved_loads_as_none(self, monkeypatch):
        monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs({}))
        assert asyncio.run(load_upcoming_filters(_api())) is None

    def test_unreadable_prefs_load_as_none_and_are_logged(self, monkeypatch, caplog):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(load_upcoming_filters(_api())) is None
        assert "could not read saved upcoming filters" in caplog.text

    def test_unsaveable_filters_are_logged_not_raised(self, monkeypatch, caplog):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            asyncio.run(save_upcoming_filters(_api(), "show", None))
        assert "could not save upcoming filters" in caplog.text


class TestLoadSavedFiltersOnOpen:
    def test_the_saved_media_type_is_selected_when_the_screen_opens(self, monkeypatch):
        store = {"renar.upcoming.filter_type.1": "tv_show", "renar.upcoming.filter_status.1": "watching"}
        monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs(store))
        with _Harness() as screen:
            load_saved, _ = screen.tasks["load_and_apply_filters"]
            asyncio.run(load_saved())
            tabs = screen.view.controls[0].content
            assert tabs.selected_index == 2


@pytest.fixture
def quick_transition(monkeypatch):
    monkeypatch.setattr(upcoming_mod, "_FADE_MS", 0)
    monkeypatch.setattr(upcoming_mod, "_HISTORY_SIZE_SETTLE_TIMEOUT_S", 0.01)


def _overlay(apply_fn):
    return _Screen._cell(_Screen._cell(apply_fn, "_show_hide_overlay"), "hide_overlay")


def _load_page(screen: _Harness, entries: list[dict]):
    """Pick the first page, then ask for one older page; returns the insert coroutine and its mutate."""
    screen.pick(1)
    return _load_older(screen, entries)


def _load_older(screen: _Harness, entries: list[dict]):
    """Ask for one older page of an already picked screen; returns the insert coroutine and its mutate."""
    screen.api.upcoming_history.side_effect = [entries]
    screen.load_older()
    apply_fn, (mutate,) = screen.tasks.pop("_apply_history_insert_hidden")
    return apply_fn, mutate


@pytest.mark.usefixtures("quick_transition")
class TestHistoryInsert:
    def test_the_overlay_shows_then_lifts(self):
        with _Harness(initial_limit=0) as screen:
            apply_fn, _mutate = _load_page(screen, [_base_entry(title="Old", date="2025-05-05")])
            show_hide = _Screen._cell(apply_fn, "_show_hide_overlay")
            overlay = _Screen._cell(show_hide, "hide_overlay")
            asyncio.run(show_hide(True))
            assert overlay.visible is True and overlay.opacity == 1
            asyncio.run(show_hide(False))
            assert overlay.visible is False and overlay.opacity == 0

    def test_a_size_change_during_the_insert_scrolls_by_the_growth(self):
        with _Harness(initial_limit=0) as screen:
            apply_fn, mutate = _load_page(screen, [_base_entry(title="Old", date="2025-05-05")])
            history_column = _Screen._cell(mutate, "history_column")
            measured = _Screen._cell(apply_fn, "history_measured")
            items_column = _Screen._cell(apply_fn, "items_column")
            items_column.scroll_to = AsyncMock()
            before = measured["height"]
            settle = _Screen._cell(apply_fn, "history_settle")

            async def grow_once_waiting():
                while settle["event"] is None:
                    await asyncio.sleep(0)
                history_column.on_size_change(SimpleNamespace(height=before + 150.0))

            async def run():
                await asyncio.gather(apply_fn(mutate), grow_once_waiting())

            asyncio.run(run())
            items_column.scroll_to.assert_awaited_once_with(delta=150.0, duration=0)
            assert _Screen._cell(apply_fn, "history")["transition_active"] is False

    def test_a_settle_that_never_comes_is_logged_and_the_overlay_still_lifts(self, caplog):
        with _Harness(initial_limit=0) as screen:
            apply_fn, mutate = _load_page(screen, [_base_entry(title="Old", date="2025-05-05")])
            items_column = _Screen._cell(apply_fn, "items_column")
            items_column.scroll_to = AsyncMock()
            with caplog.at_level(logging.WARNING):
                asyncio.run(apply_fn(mutate))
            items_column.scroll_to.assert_not_awaited()
            assert "size change didn't fire in time" in caplog.text
            assert _overlay(apply_fn).visible is False

    def test_a_failing_insert_is_logged_and_the_list_is_not_left_hidden(self, caplog):
        with _Harness(initial_limit=0) as screen:
            apply_fn, _mutate = _load_page(screen, [_base_entry(title="Old", date="2025-05-05")])

            def broken_mutate():
                raise RuntimeError("insert broke")

            with caplog.at_level(logging.WARNING):
                asyncio.run(apply_fn(broken_mutate))
            assert "history insert failed mid-transition" in caplog.text
            assert _overlay(apply_fn).visible is False
            assert _Screen._cell(apply_fn, "history")["transition_active"] is False


@pytest.mark.usefixtures("quick_transition")
class TestLoadOlderBookkeeping:
    def test_an_older_page_is_inserted_in_ascending_order(self):
        with _Harness(initial_limit=0) as screen:
            apply_fn, mutate = _load_page(
                screen,
                [_base_entry(title="B", date="2025-05-06"), _base_entry(title="A", date="2025-05-05")],
            )
            asyncio.run(apply_fn(mutate))
            assert screen.titles(_Screen._cell(mutate, "history_column").controls) == ["A", "B"]

    def test_a_second_older_page_goes_above_the_first(self):
        with _Harness(initial_limit=0) as screen:
            first_apply, first_mutate = _load_page(screen, [_base_entry(title="Mid", date="2025-05-06")])
            asyncio.run(first_apply(first_mutate))
            second_apply, second_mutate = _load_older(screen, [_base_entry(title="Older", date="2025-05-01")])
            asyncio.run(second_apply(second_mutate))
            column = _Screen._cell(second_mutate, "history_column")
            assert screen.titles(column.controls) == ["Older", "Mid"]

    def test_an_empty_page_starts_no_transition(self):
        with _Harness(initial_limit=0) as screen:
            screen.pick(1)
            screen.api.upcoming_history.side_effect = [[]]
            screen.load_older()
            assert "_apply_history_insert_hidden" not in screen.tasks

    def test_reaching_the_cap_marks_the_history_exhausted(self, monkeypatch):
        monkeypatch.setattr(upcoming_mod, "_MAX_HISTORY_ITEMS", 1)
        with _Harness(initial_limit=0) as screen:
            apply_fn, _mutate = _load_page(screen, [_base_entry(title="Old", date="2025-05-05")])
            assert _Screen._cell(apply_fn, "history")["exhausted"] is True


class TestBackToToday:
    def _go(self, screen: _Harness):
        screen.view.controls[2].controls[2].on_click(None)
        go, _ = screen.tasks["go"]
        return go

    def test_jumps_to_today_when_no_transition_is_running(self):
        with _Harness() as screen:
            go = self._go(screen)
            items_column = _Screen._cell(go, "items_column")
            items_column.scroll_to = AsyncMock()
            asyncio.run(go())
            items_column.scroll_to.assert_awaited_once_with(
                offset=_Screen._cell(go, "today_offset")["px"], duration=300
            )

    def test_waits_for_a_running_transition_before_jumping(self, monkeypatch):
        with _Harness() as screen:
            go = self._go(screen)
            history = _Screen._cell(go, "history")
            history["transition_active"] = True
            items_column = _Screen._cell(go, "items_column")
            items_column.scroll_to = AsyncMock()
            sleeps: list[float] = []

            async def finish_transition_on_first_wait(delay):
                sleeps.append(delay)
                history["transition_active"] = False

            monkeypatch.setattr(upcoming_mod.asyncio, "sleep", finish_transition_on_first_wait)
            asyncio.run(go())
            assert sleeps == [0.05]
            items_column.scroll_to.assert_awaited_once()

    def test_a_failed_jump_is_logged(self, caplog):
        with _Harness() as screen:
            go = self._go(screen)
            items_column = _Screen._cell(go, "items_column")
            items_column.scroll_to = AsyncMock(side_effect=RuntimeError("no scroll"))
            with caplog.at_level(logging.WARNING):
                asyncio.run(go())
            assert "back_to_today scroll_to failed" in caplog.text
