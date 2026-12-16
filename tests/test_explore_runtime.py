#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/14 17:33:03.457888

Explore's runtime pieces, run for real: the saved filters (an in-memory
SharedPreferences), adding a title through the default no-button path, and a
catalog load that a newer load overtakes before it can paint.
"""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import httpx
from test_explore_view import _card_with_button, fake_page, make_result

from api_client import ApiClient
from views.home.explore_view import (
    MEDIA_TYPE_TAB_INDEX,
    _filter_keys,
    explore_view,
    load_explore_filters,
    save_explore_filters,
)


class _Prefs:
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
    api.user_id = 3
    return api


def _cell(fn, name):
    return fn.__closure__[fn.__code__.co_freevars.index(name)].cell_contents


def _texts(control) -> list[str]:
    found = [control.value] if isinstance(control, ft.Text) else []
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            found.extend(_texts(child))
    return found


class TestSavedExploreFilters:
    def test_saved_filters_come_back_as_they_were_stored(self, monkeypatch):
        store: dict = {}
        monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs(store))
        api = _api()
        asyncio.run(save_explore_filters(api, "film", "popular"))
        assert sorted(store.values()) == ["film", "popular"]
        assert asyncio.run(load_explore_filters(api)) == ("film", "popular")

    def test_nothing_saved_loads_as_nothing(self, monkeypatch):
        monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs({}))
        assert asyncio.run(load_explore_filters(_api())) == (None, None)

    def test_unreadable_prefs_load_as_defaults_and_are_logged(self, monkeypatch, caplog):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(load_explore_filters(_api())) == (None, None)
        assert "could not read saved explore filters" in caplog.text

    def test_unsaveable_filters_are_logged_not_raised(self, monkeypatch, caplog):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            asyncio.run(save_explore_filters(_api(), "film", "popular"))
        assert "could not save explore filters" in caplog.text


class TestAddWithoutAButton:
    """add_item() is also callable with no button (its default); the title is
    still added, and the failure is still reported."""

    def test_the_title_is_added_and_the_user_told(self):
        _card, add_btn, _view, api, page = _card_with_button()
        dialogs: list = []
        page.show_dialog = dialogs.append
        add_item = _cell(add_btn.on_click, "add_item")
        add_item(make_result(title_id=777, media_type="film"))
        api.create_media.assert_called_once()
        assert api.create_media.call_args.args[0]["title"] == "Heat"
        assert dialogs[-1].content.value == 'Added "Heat" to your library'
        assert dialogs[-1].bgcolor != ft.Colors.ERROR

    def test_a_failed_add_is_reported_as_an_error(self):
        _card, add_btn, _view, api, page = _card_with_button()
        dialogs: list = []
        page.show_dialog = dialogs.append
        api.create_media.side_effect = httpx.ConnectError("down")
        add_item = _cell(add_btn.on_click, "add_item")
        add_item(make_result(title_id=777, media_type="film"))
        assert dialogs[-1].bgcolor == ft.Colors.ERROR


class TestSupersededCatalogLoad:
    def test_a_load_overtaken_by_a_newer_one_paints_nothing(self):
        api = _api()
        api.cache_get.return_value = None
        api.cache_set_changed.return_value = True
        api.image_src = MagicMock(return_value=None)
        api.poster_src = MagicMock(return_value=None)
        api.list_media_keys.return_value = []
        api.title_ratings_batch.return_value = {}
        page = fake_page()
        page.show_dialog = lambda d: None
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        tabs = {}
        calls: list = []

        def trending(*args, **kwargs):
            calls.append(args)
            if len(calls) == 1:
                # while this load is still fetching, the user picks again
                tabs["control"].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
                return [make_result(title="Outer")]
            return [make_result(title="Newer")]

        api.catalog_trending.side_effect = trending
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            tabs["control"] = view.controls[1]
            view.controls[1].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        texts = _texts(view.controls[5])
        assert any(text.startswith("Newer") for text in texts)
        assert not any(text.startswith("Outer") for text in texts)
        assert len(calls) == 2


def _open_explore(monkeypatch, saved: dict, ctx: dict | None = None):
    """Build Explore with `saved` in its preferences; returns the load_and_apply_filters task."""
    monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs(saved))
    session = {"explore_ctx": ctx}
    tasks: list = []
    page = fake_page()
    page.session = SimpleNamespace(store=SimpleNamespace(get=session.get, set=session.__setitem__))
    page.run_task = lambda fn, *a, **k: tasks.append(fn)
    page.run_thread = lambda fn, *a, **k: None
    api = _api()
    api.image_src = MagicMock(return_value=None)
    api.poster_src = MagicMock(return_value=None)
    explore_view(page, api)
    return next(fn for fn in tasks if fn.__name__ == "load_and_apply_filters")


class TestSavedFiltersOnOpen:
    def test_the_saved_tab_and_feed_are_restored_before_the_first_fetch(self, monkeypatch):
        type_key, feed_key = _filter_keys(3)
        load_saved = _open_explore(monkeypatch, {type_key: "film", feed_key: "popular"})
        asyncio.run(load_saved())
        assert _cell(load_saved, "type_tabs").selected_index == MEDIA_TYPE_TAB_INDEX["film"]
        assert _cell(load_saved, "feed_selector").selected == ["popular"]
        state = _cell(load_saved, "state")
        assert (state["media_type"], state["feed"]) == ("film", "popular")

    def test_unknown_saved_values_fall_back_to_all_and_trending(self, monkeypatch):
        type_key, feed_key = _filter_keys(3)
        load_saved = _open_explore(monkeypatch, {type_key: "bogus", feed_key: "nope"})
        asyncio.run(load_saved())
        assert _cell(load_saved, "type_tabs").selected_index == MEDIA_TYPE_TAB_INDEX["all"]
        assert _cell(load_saved, "feed_selector").selected == ["trending"]
        state = _cell(load_saved, "state")
        assert (state["media_type"], state["feed"]) == ("all", "trending")

    def test_a_library_hand_off_wins_over_the_saved_filters(self, monkeypatch):
        type_key, feed_key = _filter_keys(3)
        saved = {type_key: "film", feed_key: "popular"}
        load_saved = _open_explore(monkeypatch, saved, ctx={"media_type": "tv_show"})
        asyncio.run(load_saved())
        assert _cell(load_saved, "type_tabs").selected_index == MEDIA_TYPE_TAB_INDEX["tv_show"]
        assert _cell(load_saved, "state")["media_type"] == "tv_show"
        assert _cell(load_saved, "feed_selector").selected != ["popular"]


class TestTabSwitchDuringALoad:
    """A load that started on one tab but is still fetching when the reader moves to another tab must not write its
    results under its own (old) cache key: that key would then serve the old tab's list with the new tab's results."""

    def test_the_overtaken_load_never_caches_under_its_own_key(self):
        api, page = _api_and_page()
        tabs = {}

        def switch_tab_to(index: int) -> None:
            tabs["control"].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=index)))

        def cache_get(key):
            if key.startswith("explore:film:") and not tabs.get("switched"):
                tabs["switched"] = True  # the reader moves to TV while the film load is still on its way
                switch_tab_to(MEDIA_TYPE_TAB_INDEX["tv_show"])
            return None

        api.cache_get.side_effect = cache_get
        api.catalog_trending.side_effect = _titled_by_type
        api.catalog_popular.side_effect = _titled_by_type
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = explore_view(page, api)
            tabs["control"] = view.controls[1]
            switch_tab_to(MEDIA_TYPE_TAB_INDEX["film"])
        written = {call.args[0]: call.args[1] for call in api.cache_set_changed.call_args_list}
        assert [c.args[0] for c in api.catalog_trending.call_args_list] == ["tv_show", "film"]  # film asked for as film
        assert not any(key.startswith("explore:film:") for key in written)
        tv_keys = [key for key in written if key.startswith("explore:tv_show:")]
        assert [r["title"] for r in written[tv_keys[0]]] == ["Show"]


def _titled_by_type(media_type, **_kwargs) -> list[dict]:
    return [make_result(title="Film" if media_type == "film" else "Show")]


def _api_and_page():
    """An ApiClient double that caches nothing yet, and a page whose threads run inline."""
    api = _api()
    api.cache_set_changed.return_value = True
    api.image_src = MagicMock(return_value=None)
    api.poster_src = MagicMock(return_value=None)
    api.list_media_keys.return_value = []
    api.title_ratings_batch.return_value = {}
    page = fake_page()
    page.show_dialog = lambda d: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return api, page
