#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:49:16.342937
Revised: 2026/12/20 23:11:36.696967

Unit tests for views/title/watch_place.py and watch_place_platforms.py (item 53):
the chip's look, the screens and platforms opening in the page, both set one
after the other, the chosen ones cleared, the platforms' order, search and
"Show more", a failed load and its retry, a failed save, and taps during a save.
Fake Page (threads and tasks inline, dialogs recorded), a MagicMock ApiClient
and in-memory preferences.
"""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from api_params import StreamingPlatforms, WatchPlaceKey
from views.title import watch_place_prefs as prefs_module
from views.title.watch_place import WatchPlaceChip, date_and_place
from views.title.watch_place_marks import session_providers

NOT_SAID = WatchPlaceKey()
OWN = [
    {"id": 1_000_004, "name": "Pirated", "logo_url": None, "own": "pirated"},
    {"id": 1_000_005, "name": "Jellyfin", "logo_url": None, "own": "jellyfin"},
]
OWN_NAMES = ["Jellyfin", "Pirated"]  # in the picker's order, not the server's
PROVIDERS = [
    {"id": 8, "name": "Netflix", "logo_url": "https://image.tmdb.org/t/p/w92/netflix.jpg"},
    {"id": 337, "name": "Disney Plus", "logo_url": None},
    {"id": 119, "name": "Amazon Prime Video", "logo_url": "https://image.tmdb.org/t/p/w92/prime.jpg"},
    *OWN,
]


class _MemoryPrefs:
    store: dict = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value):
        self.store[key] = value


@pytest.fixture(autouse=True)
def memory_prefs(monkeypatch):
    _MemoryPrefs.store = {}
    monkeypatch.setattr(prefs_module.ft, "SharedPreferences", _MemoryPrefs)
    return _MemoryPrefs.store


def fake_page(lang: str = "en") -> SimpleNamespace:
    page = SimpleNamespace(route="/title", _renar_lang=lang, theme_mode=ft.ThemeMode.DARK)
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    page.navigate = lambda route: None
    add_dialogs(page)
    return page


def make_api(providers=PROVIDERS) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.user_id = 7
    api.poster_src.side_effect = lambda url, size=None: url
    if isinstance(providers, Exception):
        api.streaming_providers.side_effect = providers
    else:
        api.streaming_providers.return_value = StreamingPlatforms(providers)
    return api


def build(where=NOT_SAID, *, api=None, save=None, lang="en"):
    page = fake_page(lang)
    api = api or make_api()
    save = save or MagicMock(return_value={})
    return page, WatchPlaceChip(page, api, where, save=save), save


def opened(where=NOT_SAID, **kwargs):
    page, chip, save = build(where, **kwargs)
    chip.toggle()
    return page, chip, save


def chip_label(chip: WatchPlaceChip) -> str:
    return chip.chip.content.controls[1].value


def tiles(chip: WatchPlaceChip) -> dict:
    """Every choice on screen by its key, in order."""
    found = {}

    def walk(control):
        if isinstance(control, ft.Container) and isinstance(control.data, tuple):
            found[control.data] = control
        content = getattr(control, "content", None)
        for child in [*(getattr(control, "controls", None) or []), content]:
            if isinstance(child, ft.Control):
                walk(child)

    walk(chip.panel)
    return found


def platforms(chip: WatchPlaceChip) -> list[str]:
    return [t.tooltip for key, t in tiles(chip).items() if key[0] == "platform"]


def chosen(chip: WatchPlaceChip) -> list[tuple]:
    return [key for key, t in tiles(chip).items() if t.bgcolor == ft.Colors.PRIMARY_CONTAINER]


def tap(chip: WatchPlaceChip, *key) -> None:
    tiles(chip)[key].on_click(None)


def show_more(chip: WatchPlaceChip) -> list:
    return [c for c in chip.platforms.results.controls if isinstance(c, ft.TextButton)]


class TestChip:
    def test_empty_says_where(self):
        _page, chip, _save = build()
        assert chip_label(chip) == "Where?"
        assert chip.chip.tooltip == "Where you watched it"
        assert chip.panel.visible is False

    def test_a_screen_shows_its_icon_and_name(self):
        _page, chip, _save = build(WatchPlaceKey("tablet"))
        assert chip_label(chip) == "Tablet"
        assert chip.chip.content.controls[0].icon == ft.Icons.TABLET_ANDROID

    def test_a_platform_and_a_screen_show_together(self):
        api = make_api()
        session_providers(api)
        _page, chip, _save = build(WatchPlaceKey("tv", 8), api=api)
        assert chip_label(chip) == "Netflix"
        assert chip.chip.content.controls[2].icon == ft.Icons.TV
        assert chip.chip.tooltip == "Where you watched it: Netflix · TV"

    def test_a_platform_not_known_yet_is_named_without_opening(self):
        """Regression: after a restart the chip said "Streaming" until the choices were opened."""
        _page, chip, _save = build(WatchPlaceKey(None, 8))
        assert chip_label(chip) == "Netflix"

    def test_while_the_platforms_can_t_be_had_the_chip_says_streaming(self, caplog):
        _page, chip, _save = build(WatchPlaceKey(None, 8), api=make_api(httpx.ConnectError("down")))
        assert chip_label(chip) == "Streaming"
        assert "could not name the watch's platform" in caplog.text

    def test_a_chip_without_a_platform_fetches_nothing(self):
        api = make_api()
        build(WatchPlaceKey("tv"), api=api)
        api.streaming_providers.assert_not_called()

    def test_in_the_user_s_language(self):
        _page, chip, _save = build(WatchPlaceKey("cinema"), lang="es")
        assert chip_label(chip) == "Cine"


class TestChoices:
    def test_a_tap_opens_them_in_the_page(self):
        page, chip, _save = opened()
        assert chip.panel.visible is True
        assert page._dialogs == []  # no dialog
        assert [t.tooltip for key, t in tiles(chip).items() if key[0] == "screen"] == [
            "TV",
            "Computer",
            "Tablet",
            "Phone",
            "Cinema",
        ]
        assert platforms(chip) == ["Netflix", "Disney Plus", "Amazon Prime Video", *OWN_NAMES]
        chip.toggle()
        assert chip.panel.visible is False

    def test_platforms_used_before_on_this_device_come_first(self, memory_prefs):
        memory_prefs["renar.watch_places.7"] = "[1000005, 119]"
        _page, chip, _save = opened()
        assert platforms(chip)[:3] == ["Jellyfin", "Amazon Prime Video", "Netflix"]
        assert platforms(chip).count("Jellyfin") == 1

    def test_the_chosen_one_comes_before_those(self, memory_prefs):
        memory_prefs["renar.watch_places.7"] = "[119]"
        _page, chip, _save = opened(WatchPlaceKey(None, 337))
        assert platforms(chip)[:2] == ["Disney Plus", "Amazon Prime Video"]

    def test_an_unreadable_preference_still_lists_them(self, memory_prefs):
        memory_prefs["renar.watch_places.7"] = "{broken"
        _page, chip, _save = opened()
        assert platforms(chip)[0] == "Netflix"

    def test_search_narrows_them(self):
        _page, chip, _save = opened()
        for query, found in [("disney", ["Disney Plus"]), ("jelly", ["Jellyfin"]), ("zzz", [])]:
            chip.platforms.search.value = query
            chip.platforms.search.on_change(None)
            assert platforms(chip) == found
        assert chip.platforms.results.controls[0].value == "No matches found"

    def test_two_rows_at_first_and_the_rest_on_demand(self):
        many = [{"id": n, "name": f"Service {n:02}", "logo_url": None, "own": None} for n in range(1, 41)]
        _page, chip, _save = opened(api=make_api([*many, *OWN]))
        assert platforms(chip) == [s["name"] for s in many[:8]] + OWN_NAMES
        show_more(chip)[0].on_click(None)
        assert len(platforms(chip)) == 32 + len(OWN)
        show_more(chip)[0].on_click(None)
        assert platforms(chip) == [s["name"] for s in many] + OWN_NAMES
        assert show_more(chip) == []

    def test_a_failed_load_says_so_and_the_screens_still_work(self, caplog):
        with caplog.at_level(logging.WARNING):
            _page, chip, save = opened(api=make_api(httpx.ConnectError("down")))
        row = chip.platforms.results.controls[0]
        assert row.controls[0].value == "Could not load the services"
        assert row.controls[1].content == "Try again"
        tap(chip, "screen", "cinema")
        save.assert_called_once_with(WatchPlaceKey("cinema"))

    def test_try_again_loads_them(self):
        api = make_api(httpx.ConnectError("down"))
        _page, chip, _save = opened(api=api)
        api.streaming_providers.side_effect = None
        api.streaming_providers.return_value = StreamingPlatforms(PROVIDERS)
        chip.platforms.results.controls[0].controls[1].on_click(None)
        assert platforms(chip)[0] == "Netflix"


class TestSaving:
    def test_a_platform_and_a_screen_are_set_one_after_the_other(self, memory_prefs):
        """Regression: choosing TV undid Prime Video, and the choices closed after the first tap."""
        _page, chip, save = opened()
        tap(chip, "platform", 119)
        tap(chip, "screen", "tv")
        assert [call.args[0] for call in save.call_args_list] == [WatchPlaceKey(None, 119), WatchPlaceKey("tv", 119)]
        assert chosen(chip) == [("screen", "tv"), ("platform", 119)]
        assert chip.panel.visible is True
        assert memory_prefs["renar.watch_places.7"] == "[119]"

    def test_a_tap_moves_no_tile(self):
        _page, chip, _save = opened()
        before = list(tiles(chip))
        tap(chip, "platform", 1_000_004)
        assert list(tiles(chip)) == before

    def test_a_tap_restyles_the_same_tiles_instead_of_drawing_new_ones(self):
        """Regression: on a phone, a platform tapped right after a screen was lost, the tiles being drawn anew."""
        _page, chip, _save = opened()
        before = tiles(chip)
        tap(chip, "screen", "tv")
        tap(chip, "platform", 8)
        after = tiles(chip)
        assert all(after[key] is each for key, each in before.items())
        assert chosen(chip) == [("screen", "tv"), ("platform", 8)]

    def test_a_chosen_one_tapped_again_clears_only_itself(self):
        _page, chip, save = opened(WatchPlaceKey("tv", 8))
        tap(chip, "screen", "tv")
        save.assert_called_once_with(WatchPlaceKey(None, 8))
        tap(chip, "platform", 8)
        save.assert_called_with(WatchPlaceKey())
        assert chip_label(chip) == "Where?"

    def test_a_failed_save_puts_the_old_place_back_and_says_so(self):
        page, chip, _save = opened(
            WatchPlaceKey("tv"), save=MagicMock(side_effect=ApiError(422, "Unknown streaming service"))
        )
        tap(chip, "screen", "cinema")
        assert page._dialogs[-1].content.value == "Could not save where you watched it — please try again."
        assert chip_label(chip) == "TV"
        assert chosen(chip) == [("screen", "tv")]

    def test_no_connection_says_so(self):
        page, chip, _save = opened(save=MagicMock(side_effect=httpx.ConnectError("down")))
        tap(chip, "screen", "cinema")
        assert page._dialogs[-1].content.value == "Cannot reach server"

    def test_a_failure_after_leaving_the_screen_shows_no_toast(self):
        page, chip, save = opened()

        def leave(_where):
            page.route = "/explore"
            raise httpx.ConnectError("down")

        save.side_effect = leave
        tap(chip, "screen", "cinema")
        assert page._dialogs == []

    def test_taps_during_a_save_show_at_once_and_only_the_last_is_sent_after_it(self):
        page, chip, save = opened()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        tap(chip, "screen", "cinema")
        tap(chip, "screen", "phone")
        tap(chip, "platform", 8)
        assert chosen(chip) == [("screen", "phone"), ("platform", 8)]
        assert len(pending) == 1
        while pending:
            pending.pop(0)()
        assert [call.args[0] for call in save.call_args_list] == [WatchPlaceKey("cinema"), WatchPlaceKey("phone", 8)]

    def test_a_failed_save_drops_the_taps_made_during_it_and_sends_nothing_more(self):
        page, chip, save = opened(WatchPlaceKey("tv"))
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        save.side_effect = httpx.ConnectError("down")
        tap(chip, "screen", "cinema")
        tap(chip, "platform", 8)
        pending.pop(0)()
        assert pending == [] and save.call_count == 1
        assert chosen(chip) == [("screen", "tv")]

    def test_after_the_queued_save_ends_the_next_tap_is_sent_at_once(self):
        page, chip, save = opened()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        tap(chip, "screen", "cinema")
        tap(chip, "screen", "phone")
        while pending:
            pending.pop(0)()
        tap(chip, "platform", 8)
        assert len(pending) == 1  # nothing still marked in flight: the tap is not left waiting
        pending.pop(0)()
        assert save.call_args.args[0] == WatchPlaceKey("phone", 8)


class TestLayout:
    def test_the_chip_sits_beside_the_date_or_whole_under_it_and_the_choices_under_both(self):
        _page, chip, _save = build()
        date_line = ft.Text("Watched …")
        (column,) = date_and_place(date_line, chip)
        row, panel = column.controls
        assert row.controls == [date_line, chip.chip]
        assert row.wrap is True
        assert not any(c.expand for c in row.controls)  # an expanding child of a wrapping row draws a grey box
        assert panel is chip.panel

    def test_without_a_place_only_the_date(self):
        date_line = ft.Text("Watched …")
        assert date_and_place(date_line, None) == [date_line]
        assert date_and_place(None, None) == []
