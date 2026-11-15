#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:45.520832
Revised: 2026/11/14 00:22:45.520832

Tests for the "my rating on share cards" option: the stored preference and
the badge choice (share_prefs.py), share_title_card honouring it, the three
call sites handing over the viewer's own rating, and the Profile switch.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from hypothesis import given
from hypothesis import strategies as st

import share
import share_prefs
from api_client import ApiClient
from share_prefs import OWN_SOURCE, load_share_own_rating, pick_share_rating, save_share_own_rating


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
    api.user_id = user_id
    return api


class TestPickShareRating:
    def test_default_is_the_aggregate(self):
        assert pick_share_rating(90, 74, "renar", use_own=False) == (74, "renar")

    def test_own_rating_when_asked_and_rated(self):
        assert pick_share_rating(90, 74, "renar", use_own=True) == (90, OWN_SOURCE)

    def test_unrated_falls_back_to_the_aggregate(self):
        """Asking for your own rating on something you haven't rated still
        gives a badge, not an empty one."""
        assert pick_share_rating(None, 74, "tmdb", use_own=True) == (74, "tmdb")

    def test_nothing_at_all_is_an_empty_badge(self):
        assert pick_share_rating(None, None, None, use_own=True) == (None, None)

    def test_own_source_has_no_glyph(self):
        """The viewer's grade carries no Renar/TMDB mark: those mean the
        sources' averages."""
        import share_image

        assert share_image._source_glyph(OWN_SOURCE, 20) is None

    @pytest.mark.property
    @given(
        own=st.one_of(st.none(), st.integers(1, 100)),
        aggregate=st.one_of(st.none(), st.integers(1, 100)),
        use_own=st.booleans(),
    )
    def test_never_invents_a_rating(self, own, aggregate, use_own):
        rating, source = pick_share_rating(own, aggregate, "renar" if aggregate else None, use_own)
        assert rating in (own, aggregate)
        if source == OWN_SOURCE:
            assert use_own
            assert rating == own
            assert own is not None


class TestStorage:
    def test_defaults_to_off(self):
        assert asyncio.run(load_share_own_rating(_api())) is False

    def test_round_trip_per_account(self, memory_prefs):
        assert asyncio.run(save_share_own_rating(_api(7), True)) is True
        assert memory_prefs == {"renar.share.own_rating.7": True}
        assert asyncio.run(load_share_own_rating(_api(7))) is True
        assert asyncio.run(load_share_own_rating(_api(8))) is False
        asyncio.run(save_share_own_rating(_api(7), False))
        assert asyncio.run(load_share_own_rating(_api(7))) is False

    def test_broken_store_is_logged_and_means_off(self, monkeypatch, caplog):
        class _Broken:
            async def get(self, key):
                raise RuntimeError("no prefs")

            async def set(self, key, value):
                raise RuntimeError("no prefs")

        monkeypatch.setattr(share_prefs.ft, "SharedPreferences", _Broken)
        with caplog.at_level("WARNING"):
            assert asyncio.run(load_share_own_rating(_api())) is False
            assert asyncio.run(save_share_own_rating(_api(), True)) is False
        assert "could not read the share-card rating preference" in caplog.text
        assert "could not save the share-card rating preference" in caplog.text


def _share_page() -> MagicMock:
    """Runs threads and tasks inline. A thread started from inside a task
    is held until that task's loop has finished, the way a real worker
    thread runs beside the page's loop rather than inside it."""
    page = MagicMock()
    pending: list = []
    in_task = [False]

    def run_thread(fn, *a):
        if in_task[0]:
            pending.append((fn, a))
        else:
            fn(*a)

    def run_task(fn, *a):
        in_task[0] = True
        try:
            asyncio.run(fn(*a))
        finally:
            in_task[0] = False
        while pending:
            held, args = pending.pop(0)
            held(*args)

    page.run_thread.side_effect = run_thread
    page.run_task.side_effect = run_task
    return page


def _share(tmp_path, **kwargs) -> dict:
    """Run share_title_card and return the kwargs build_title_card got."""
    card = tmp_path / "card.png"
    card.write_bytes(b"png")
    sheet = MagicMock()
    sheet.share_files = AsyncMock(return_value=None)
    with (
        patch.object(share, "tr", side_effect=lambda page: lambda s: s),
        patch.object(share, "make_notifier", return_value=MagicMock()),
        patch.object(share.share_image, "build_title_card", return_value=card) as build,
        patch.object(share.ft, "Share", return_value=sheet),
    ):
        share.share_title_card(_share_page(), _api(), title="Heat", poster_url=None, **kwargs)
    build.assert_called_once()
    return build.call_args[1]


class TestShareTitleCard:
    def test_without_own_rating_the_aggregate_is_used_and_no_pref_is_read(self, tmp_path, memory_prefs):
        memory_prefs["renar.share.own_rating.7"] = True
        built = _share(tmp_path, rating=74, rating_source="renar")
        assert (built["rating"], built["rating_source"]) == (74, "renar")

    def test_preference_off_keeps_the_aggregate(self, tmp_path):
        built = _share(tmp_path, rating=74, rating_source="renar", own_rating=90)
        assert (built["rating"], built["rating_source"]) == (74, "renar")

    def test_preference_on_puts_the_own_rating_on_the_card(self, tmp_path, memory_prefs):
        memory_prefs["renar.share.own_rating.7"] = True
        built = _share(tmp_path, rating=74, rating_source="renar", own_rating=90)
        assert (built["rating"], built["rating_source"]) == (90, OWN_SOURCE)

    def test_preference_on_with_no_aggregate_still_shows_the_own_rating(self, tmp_path, memory_prefs):
        """The library row has no aggregate at all: the own rating alone."""
        memory_prefs["renar.share.own_rating.7"] = True
        built = _share(tmp_path, own_rating=55)
        assert (built["rating"], built["rating_source"]) == (55, OWN_SOURCE)

    def test_own_rating_card_really_draws_that_number(self, tmp_path, memory_prefs):
        """End to end through Pillow: the card built with the own rating
        differs from the aggregate one only around the badge."""
        from PIL import Image, ImageChops

        import share_image

        api = MagicMock()
        api.poster_src.return_value = None
        share_image.init(str(tmp_path))
        try:
            aggregate = Image.open(
                share_image.build_title_card(api, title="Heat", poster_url=None, rating=74, rating_source="renar")
            ).convert("RGB")
            own = Image.open(
                share_image.build_title_card(api, title="Heat", poster_url=None, rating=90, rating_source=OWN_SOURCE)
            ).convert("RGB")
        finally:
            share_image._cache_dir = None
        left, _top, _right, bottom = ImageChops.difference(aggregate, own).getbbox()
        assert left > aggregate.width // 2
        assert bottom < aggregate.height // 2


class TestCallSites:
    def test_title_page_hands_over_the_current_own_rating(self):
        from tests_support_title import build_title_share

        share_call = build_title_share(rating=83)
        assert share_call.kwargs["own_rating"] == 83

    def test_title_page_unrated_hands_over_none(self):
        from tests_support_title import build_title_share

        assert build_title_share(rating=None).kwargs["own_rating"] is None

    def test_episode_page_hands_over_the_episode_rating(self):
        from tests_support_title import build_episode_share

        assert build_episode_share(rating=66).kwargs["own_rating"] == 66

    def test_episode_page_unwatched_hands_over_none(self):
        from tests_support_title import build_episode_share

        assert build_episode_share(rating=None, watched=False).kwargs["own_rating"] is None

    def test_library_card_hands_over_the_item_rating(self):
        from tests_support_title import build_library_share

        assert build_library_share(rating=71).kwargs["own_rating"] == 71


def _profile_switch(memory_prefs_value=None):
    from test_library_page_size import _open_profile, _tiles

    if memory_prefs_value is not None:
        _MemoryPrefs.store["renar.share.own_rating.7"] = memory_prefs_value
    view, page, notify = _open_profile(premium=False)
    tile = next(t for t in _tiles(view.controls[0]) if getattr(t.title, "value", None) == "My rating on share cards")
    return tile, notify


class TestProfileSwitch:
    def test_off_by_default_for_any_account(self):
        tile, _notify = _profile_switch()
        assert tile.trailing.value is False
        assert tile.subtitle.value == "Share images show your own rating instead of the community average."

    def test_shows_the_saved_choice(self):
        tile, _notify = _profile_switch(True)
        assert tile.trailing.value is True

    def test_toggling_saves(self, memory_prefs):
        tile, notify = _profile_switch()
        tile.trailing.value = True
        tile.trailing.on_change(SimpleNamespace(control=tile.trailing))
        assert memory_prefs["renar.share.own_rating.7"] is True
        notify.assert_not_called()

    def test_failed_save_reverts_the_switch_and_reports(self, monkeypatch):
        tile, notify = _profile_switch()

        class _Broken:
            async def set(self, key, value):
                raise RuntimeError("disk full")

        monkeypatch.setattr(share_prefs.ft, "SharedPreferences", _Broken)
        tile.trailing.value = True
        tile.trailing.on_change(SimpleNamespace(control=tile.trailing))
        assert tile.trailing.value is False
        notify.assert_called_once_with("Could not save this setting", error=True)
