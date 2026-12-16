#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:45.184916
Revised: 2026/12/14 01:57:03.995643

Tests for the configurable library page size: the stored preference
(views/library/page_size.py), the Library paging with it, and the Profile
tile that edits it. Premium only: a free account always pages by the
default, whatever is stored.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests_support_library import pages_as_asked

from api_client import ApiClient
from views.library import page_size as page_size_module
from views.library.library_view import library_view
from views.library.page_size import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZES,
    effective_page_size,
    load_page_size,
    save_page_size,
)
from views.profile.profile_view import profile_view


class _MemoryPrefs:
    store: dict = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value):
        self.store[key] = value


@pytest.fixture(autouse=True)
def memory_prefs(monkeypatch):
    _MemoryPrefs.store = {}
    monkeypatch.setattr(ft, "SharedPreferences", _MemoryPrefs)
    return _MemoryPrefs.store


def _api(user_id: int | None = 7) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.token = None  # the offline copy of the account has its own tests
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = user_id
    return api


class TestEffectivePageSize:
    def test_default_is_60_and_offered(self):
        assert DEFAULT_PAGE_SIZE == 60
        assert DEFAULT_PAGE_SIZE in PAGE_SIZES

    def test_premium_uses_the_saved_size(self):
        assert effective_page_size(120, premium=True) == 120

    def test_free_account_ignores_the_saved_size(self):
        assert effective_page_size(120, premium=False) == DEFAULT_PAGE_SIZE

    def test_nothing_saved_is_the_default(self):
        assert effective_page_size(None, premium=True) == DEFAULT_PAGE_SIZE

    @pytest.mark.property
    @given(saved=st.one_of(st.none(), st.integers(-10, 5000)), premium=st.booleans())
    def test_result_is_always_an_offered_size(self, saved, premium):
        """Whatever is stored, the Library never pages by a size that
        isn't on the list (so never 0, negative or over the server cap)."""
        size = effective_page_size(saved, premium)
        assert size in PAGE_SIZES
        if not premium or saved not in PAGE_SIZES:
            assert size == DEFAULT_PAGE_SIZE


class TestStorage:
    def test_round_trip_per_account(self, memory_prefs):
        assert asyncio.run(save_page_size(_api(7), 120)) is True
        assert memory_prefs == {"renar.library.page_size.7": "120"}
        assert asyncio.run(load_page_size(_api(7))) == 120
        assert asyncio.run(load_page_size(_api(8))) is None

    def test_no_account_id_uses_the_bare_key(self, memory_prefs):
        asyncio.run(save_page_size(_api(None), 30))
        assert memory_prefs == {"renar.library.page_size": "30"}

    @pytest.mark.parametrize("raw", [None, "", "many", "45", "0", "-60", "100000"])
    def test_junk_or_unoffered_values_load_as_none(self, memory_prefs, raw):
        memory_prefs["renar.library.page_size.7"] = raw
        assert asyncio.run(load_page_size(_api(7))) is None

    def test_broken_store_is_logged_not_raised(self, monkeypatch, caplog):
        class _Broken:
            async def get(self, key):
                raise RuntimeError("no prefs")

            async def set(self, key, value):
                raise RuntimeError("no prefs")

        monkeypatch.setattr(page_size_module.ft, "SharedPreferences", _Broken)
        with caplog.at_level("WARNING"):
            assert asyncio.run(load_page_size(_api())) is None
            assert asyncio.run(save_page_size(_api(), 120)) is False
        assert "could not read the saved library page size" in caplog.text
        assert "could not save the library page size" in caplog.text


# ---------- Library paging ----------


def _library_page() -> SimpleNamespace:
    session: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.width = 480
    page.height = 850
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    page.session = SimpleNamespace(store=SimpleNamespace(set=session.__setitem__, get=session.get))
    page.navigate = lambda route: None
    page.show_dialog = lambda d: None
    return page


def _item(i: int) -> dict:
    return {
        "id": i,
        "media_type": "film",
        "title": f"Film {i}",
        "display_title": f"Film {i}",
        "original_title": None,
        "status": "watching",
        "is_favorite": False,
        "poster_url": None,
        "episodes_watched": None,
        "total_episodes": None,
        "show_status": None,
        "url": None,
        "title_id": 900 + i,
        "rating": None,
        "year": 1995,
        "backdrop_url": None,
    }


PREMIUM_ME = {"is_premium": True}
FREE_ME = {"is_premium": False}


def _open_library(me: dict, items: list[dict]):
    api = MagicMock(spec=ApiClient)
    api.token = None  # the offline copy of the account has its own tests
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = 7
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.me.return_value = me
    api.list_media.return_value = items
    api.unread_count.return_value = 0
    api.poster_src.return_value = None
    captured = {}

    # Size reason: over the limits until BACKLOG B63 splits it.
    def capture(pg, col, shown, row_fn, **kwargs):
        captured["load_more"] = kwargs.get("load_more")

    with (
        patch("views.library.library_view.fill_chunked", side_effect=capture),
        patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
    ):
        library_view(_library_page(), api)
    return api, captured


def _reopen(api: MagicMock):
    """Open the library again on an already configured ``api``."""
    captured = {}

    # Size reason: over the limits until BACKLOG B63 splits it.
    def capture(pg, col, shown, row_fn, **kwargs):
        captured["load_more"] = kwargs.get("load_more")

    with (
        patch("views.library.library_view.fill_chunked", side_effect=capture),
        patch("views.lazy_list._commit", lambda pg, mutate: mutate()),
    ):
        library_view(_library_page(), api)
    return api, captured


class TestLibraryPaging:
    def test_default_page_size_without_a_saved_value(self):
        api, _ = _open_library(PREMIUM_ME, items=[])
        assert api.list_media.call_args.args[0].limit == 60

    def test_premium_account_pages_by_the_saved_size(self, memory_prefs):
        memory_prefs["renar.library.page_size.7"] = "120"
        api, _ = _open_library(PREMIUM_ME, items=[])
        assert api.list_media.call_args.args[0].limit == 120

    def test_free_account_pages_by_the_default_whatever_is_saved(self, memory_prefs):
        """A size saved while premium is ignored once premium lapses."""
        memory_prefs["renar.library.page_size.7"] = "240"
        api, _ = _open_library(FREE_ME, items=[])
        assert api.list_media.call_args.args[0].limit == 60

    def test_another_accounts_size_is_not_used(self, memory_prefs):
        memory_prefs["renar.library.page_size.8"] = "240"
        api, _ = _open_library(PREMIUM_ME, items=[])
        assert api.list_media.call_args.args[0].limit == 60

    def test_a_full_page_of_the_chosen_size_means_more_to_fetch(self, memory_prefs):
        """ "Has more" follows the chosen size: 30 items are a full page at
        size 30 (more to load, and the next fetch starts at offset 30)..."""
        memory_prefs["renar.library.page_size.7"] = "30"
        api, captured = _open_library(PREMIUM_ME, items=[_item(i) for i in range(30)])
        assert captured["load_more"] is not None
        api.list_media.return_value = []
        captured["load_more"]()
        assert api.list_media.call_args.args[0].offset == 30
        assert api.list_media.call_args.args[0].limit == 30

    def test_the_same_items_are_a_short_page_at_a_bigger_size(self, memory_prefs):
        """...and a short, final page at size 120 (nothing more to load)."""
        memory_prefs["renar.library.page_size.7"] = "120"
        _api_, captured = _open_library(PREMIUM_ME, items=[_item(i) for i in range(30)])
        assert captured["load_more"] is None


class TestServerPageCap:
    """The server caps a page by plan and says so in X-Page-Size; "more" follows
    that size, so an app that still thinks it is premium keeps paging."""

    def test_a_page_capped_below_the_asked_size_still_means_more(self, memory_prefs):
        memory_prefs["renar.library.page_size.7"] = "240"
        api, captured = _open_library(PREMIUM_ME, items=[])
        api.list_media_page.side_effect = None
        api.list_media_page.return_value = ([_item(i) for i in range(60)], 60)
        api, captured = _reopen(api)
        assert captured["load_more"] is not None
        api.list_media_page.return_value = ([_item(i) for i in range(60, 70)], 60)
        more = captured["load_more"]()
        assert len(more) == 10
        assert api.list_media_page.call_args.args[0].offset == 60
        assert api.list_media_page.call_args.args[0].limit == 240

    def test_a_page_shorter_than_the_allowed_size_is_the_last(self, memory_prefs):
        memory_prefs["renar.library.page_size.7"] = "240"
        api, _ = _open_library(PREMIUM_ME, items=[])
        api.list_media_page.side_effect = None
        api.list_media_page.return_value = ([_item(i) for i in range(59)], 60)
        _api, captured = _reopen(api)
        assert captured["load_more"] is None


# ---------- Profile tile ----------


_USER = {
    "id": 7,
    "username": "testuser",
    "email": "test@example.com",
    "is_premium": False,
    "avatar": None,
    "ring_color": None,
    "name_color": None,
    "background": None,
    "badge": None,
    "home_on_launch": True,
    "home_hero_enabled": True,
    "show_original_titles": False,
    "deletion_requested_at": None,
    "email_confirmation_bypassed": False,
}


def _profile_page() -> SimpleNamespace:
    session: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.tasks = []

    def run_task(fn, *a, **k):
        # only this feature's coroutines are driven; the view's other async
        # work (scroll restore, secure storage) needs a live Flutter runtime
        if getattr(fn, "__name__", "") in ("restore", "persist"):
            asyncio.run(fn(*a, **k))

    page.run_task = run_task
    page.navigated = []
    page.navigate = page.navigated.append
    page.dialogs = []
    page.show_dialog = page.dialogs.append
    page.views = []
    page.session = SimpleNamespace(store=SimpleNamespace(set=session.__setitem__, get=session.get))
    return page


def _open_profile(me: dict):
    api = MagicMock(spec=ApiClient)
    api.token = None  # the offline copy of the account has its own tests
    api.list_media_page.side_effect = pages_as_asked(api)
    api.user_id = 7
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src.return_value = None
    api.me.return_value = _USER | me
    api.stats.return_value = {"total_items": 1, "total_watch_minutes": 1}
    api.get_user.return_value = {"followers": 0, "following": 0}
    api.server_info.return_value = {"version": "0.20.0"}
    page = _profile_page()
    notify = MagicMock()
    with patch("views.profile.profile_view.make_notifier", return_value=notify):
        view = profile_view(page, api)
    return view, page, notify


def _tiles(control, found=None) -> list[ft.ListTile]:
    found = [] if found is None else found
    if isinstance(control, ft.ListTile):
        found.append(control)
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        _tiles(content, found)
    for child in getattr(control, "controls", None) or []:
        _tiles(child, found)
    return found


def _page_size_tile(view) -> ft.ListTile:
    return next(t for t in _tiles(view.controls[0]) if getattr(t.title, "value", None) == "Library page size")


class TestProfileTile:
    def test_premium_tile_offers_every_size_and_shows_the_default(self):
        view, _page, _notify = _open_profile(PREMIUM_ME)
        tile = _page_size_tile(view)
        assert [o.key for o in tile.trailing.options] == ["30", "60", "120", "240"]
        assert tile.trailing.value == "60"
        assert tile.trailing.disabled is False
        assert tile.on_click is None
        assert tile.subtitle.value == "Items loaded at a time while you scroll your library."

    def test_premium_tile_shows_the_saved_size(self, memory_prefs):
        memory_prefs["renar.library.page_size.7"] = "240"
        view, *_ = _open_profile(PREMIUM_ME)
        assert _page_size_tile(view).trailing.value == "240"

    def test_choosing_a_size_saves_it(self, memory_prefs):
        view, _page, notify = _open_profile(PREMIUM_ME)
        dropdown = _page_size_tile(view).trailing
        dropdown.value = "120"
        dropdown.on_select(SimpleNamespace(control=dropdown))
        assert memory_prefs["renar.library.page_size.7"] == "120"
        notify.assert_not_called()

    def test_failed_save_is_reported(self, monkeypatch):
        view, _page, notify = _open_profile(PREMIUM_ME)

        class _Broken:
            async def set(self, key, value):
                raise RuntimeError("disk full")

        monkeypatch.setattr(page_size_module.ft, "SharedPreferences", _Broken)
        dropdown = _page_size_tile(view).trailing
        dropdown.value = "120"
        dropdown.on_select(SimpleNamespace(control=dropdown))
        notify.assert_called_once_with("Could not save this setting", error=True)

    def test_failed_save_puts_the_dropdown_back_on_the_size_in_force(self, memory_prefs, monkeypatch):
        """Regression: after a refused save the dropdown kept showing the
        size that was never stored, so it disagreed with what the Library
        actually pages by."""
        memory_prefs["renar.library.page_size.7"] = "240"
        view, _page, notify = _open_profile(PREMIUM_ME)
        dropdown = _page_size_tile(view).trailing
        assert dropdown.value == "240"

        class _Broken:
            async def set(self, key, value):
                raise RuntimeError("disk full")

        monkeypatch.setattr(page_size_module.ft, "SharedPreferences", _Broken)
        dropdown.value = "30"
        dropdown.on_select(SimpleNamespace(control=dropdown))
        assert dropdown.value == "240"
        notify.assert_called_once_with("Could not save this setting", error=True)

    def test_a_saved_choice_becomes_the_size_a_later_failure_falls_back_to(self, memory_prefs, monkeypatch):
        view, _page, _notify = _open_profile(PREMIUM_ME)
        dropdown = _page_size_tile(view).trailing
        dropdown.value = "120"
        dropdown.on_select(SimpleNamespace(control=dropdown))

        class _Broken:
            async def set(self, key, value):
                raise RuntimeError("disk full")

        monkeypatch.setattr(page_size_module.ft, "SharedPreferences", _Broken)
        dropdown.value = "30"
        dropdown.on_select(SimpleNamespace(control=dropdown))
        assert dropdown.value == "120"

    def test_free_tile_is_greyed_out_and_leads_to_premium(self, memory_prefs):
        """A free account sees the default in a disabled dropdown (even
        with a bigger size stored from a premium period) and tapping the
        tile opens the premium page."""
        memory_prefs["renar.library.page_size.7"] = "240"
        view, page, _notify = _open_profile(FREE_ME)
        tile = _page_size_tile(view)
        assert tile.trailing.disabled is True
        assert tile.trailing.value == "60"
        assert tile.subtitle.value == "Choose how many items load at a time with Premium"
        tile.on_click(None)
        assert page.navigated == ["/premium"]
