#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:49:16.342937
Revised: 2026/12/14 17:33:03.490276

Unit tests for views/title/watch_place.py (item 53): the chip's look for each
place, opening the choices in the page, each choice saved, the chosen one
cleared, the services' order and search, a failed load and its retry, a
failed save, a double tap, and an older server. Fake Page (threads and tasks
inline, dialogs recorded), a MagicMock ApiClient and in-memory preferences.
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
from api_params import WatchPlaceKey
from views.title import watch_place_prefs as prefs_module
from views.title.watch_place import WatchPlaceChip, date_and_place
from views.title.watch_place_marks import session_providers

NOT_SAID = WatchPlaceKey()
PROVIDERS = [
    {"id": 8, "name": "Netflix", "logo_url": "https://image.tmdb.org/t/p/w92/netflix.jpg"},
    {"id": 337, "name": "Disney Plus", "logo_url": None},
    {"id": 119, "name": "Amazon Prime Video", "logo_url": "https://image.tmdb.org/t/p/w92/prime.jpg"},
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
        api.streaming_providers.return_value = providers
    return api


def build(where=NOT_SAID, *, api=None, save=None, lang="en"):
    page = fake_page(lang)
    api = api or make_api()
    save = save or MagicMock(return_value={})
    on_saved = MagicMock()
    chip = WatchPlaceChip(page, api, where, save, on_saved)
    return page, api, chip, save, on_saved


def chip_label(chip: WatchPlaceChip) -> str:
    return chip.chip.content.controls[1].value


def place_buttons(chip: WatchPlaceChip) -> list:
    return chip.panel.content.controls[0].controls


def service_buttons(chip: WatchPlaceChip) -> list:
    return [c for c in chip.panel.content.controls[2].controls if isinstance(c, ft.Container)]


def labels(buttons) -> list[str]:
    return [b.content.controls[1].value for b in buttons]


class TestChip:
    def test_empty_says_where(self):
        _page, _api, chip, _save, _saved = build()
        assert chip_label(chip) == "Where?"
        assert chip.chip.tooltip == "Where you watched it"
        assert chip.panel.visible is False

    def test_a_place_shows_its_icon_and_name(self):
        _page, _api, chip, _save, _saved = build(WatchPlaceKey("disc"))
        assert chip_label(chip) == "Disc"
        assert chip.chip.content.controls[0].icon == ft.Icons.ALBUM

    def test_a_service_shows_its_logo_once_the_list_is_known(self):
        api = make_api()
        session_providers(api)
        _page, _api, chip, _save, _saved = build(WatchPlaceKey("streaming", 8), api=api)
        assert chip_label(chip) == "Netflix"

    def test_in_the_user_s_language(self):
        _page, _api, chip, _save, _saved = build(WatchPlaceKey("cinema"), lang="es")
        assert chip_label(chip) == "Cine"

    def test_a_tap_opens_the_choices_in_the_page(self):
        page, api, chip, _save, _saved = build()
        chip.toggle()
        assert chip.panel.visible is True
        assert page._dialogs == []  # no dialog
        assert labels(place_buttons(chip)) == ["Cinema", "TV", "Disc", "File", "Other"]
        assert labels(service_buttons(chip)) == ["Netflix", "Disney Plus", "Amazon Prime Video"]
        chip.toggle()
        assert chip.panel.visible is False

    def test_services_used_before_on_this_device_come_first(self, memory_prefs):
        memory_prefs["renar.watch_places.7"] = "[119]"
        _page, _api, chip, _save, _saved = build()
        chip.toggle()
        assert labels(service_buttons(chip))[0] == "Amazon Prime Video"

    def test_an_unreadable_preference_still_lists_the_services(self, memory_prefs):
        memory_prefs["renar.watch_places.7"] = "{broken"
        _page, _api, chip, _save, _saved = build()
        chip.toggle()
        assert labels(service_buttons(chip)) == ["Netflix", "Disney Plus", "Amazon Prime Video"]

    def test_search_narrows_the_services(self):
        _page, _api, chip, _save, _saved = build()
        chip.toggle()
        chip.panel.content.controls[1].value = "disney"
        chip.panel.content.controls[1].on_change(None)
        assert labels(service_buttons(chip)) == ["Disney Plus"]

    @pytest.mark.parametrize("index", range(5))
    def test_each_place_is_saved(self, index):
        _page, _api, chip, save, on_saved = build()
        chip.toggle()
        place_buttons(chip)[index].on_click(None)
        expected = WatchPlaceKey(["cinema", "tv", "disc", "file", "other"][index])
        save.assert_called_once_with(expected)
        on_saved.assert_called_once()

    def test_a_service_is_saved_and_remembered(self, memory_prefs):
        _page, _api, chip, save, _saved = build()
        chip.toggle()
        service_buttons(chip)[2].on_click(None)
        save.assert_called_once_with(WatchPlaceKey("streaming", 119))
        assert memory_prefs["renar.watch_places.7"] == "[119]"

    def test_the_chosen_one_tapped_again_clears_it(self):
        _page, _api, chip, save, _saved = build(WatchPlaceKey("tv"))
        chip.toggle()
        chosen = place_buttons(chip)[1]
        assert chosen.bgcolor == ft.Colors.PRIMARY_CONTAINER
        chosen.on_click(None)
        save.assert_called_once_with(WatchPlaceKey())

    def test_a_failed_load_says_so_and_the_places_still_work(self, caplog):
        page, api, chip, save, _saved = build(api=make_api(httpx.ConnectError("down")))
        with caplog.at_level(logging.WARNING):
            chip.toggle()
        row = chip.panel.content.controls[2].controls[0]
        assert row.controls[0].value == "Could not load the services"
        assert row.controls[1].content == "Try again"
        place_buttons(chip)[0].on_click(None)
        save.assert_called_once_with(WatchPlaceKey("cinema"))

    def test_try_again_loads_the_services(self):
        api = make_api(httpx.ConnectError("down"))
        _page, _api, chip, _save, _saved = build(api=api)
        chip.toggle()
        api.streaming_providers.side_effect = None
        api.streaming_providers.return_value = PROVIDERS
        chip.panel.content.controls[2].controls[0].controls[1].on_click(None)
        assert labels(service_buttons(chip)) == ["Netflix", "Disney Plus", "Amazon Prime Video"]

    def test_an_older_server_without_the_list_still_offers_the_places(self):
        _page, _api, chip, _save, _saved = build(api=make_api(ApiError(404, "Not Found")))
        chip.toggle()
        assert labels(place_buttons(chip)) == ["Cinema", "TV", "Disc", "File", "Other"]

    def test_a_failed_save_keeps_the_old_place_and_says_so(self):
        page, _api, chip, _save, on_saved = build(
            WatchPlaceKey("tv"), save=MagicMock(side_effect=ApiError(422, "Unknown streaming service"))
        )
        chip.toggle()
        place_buttons(chip)[0].on_click(None)
        assert page._dialogs[-1].content.value == "Could not save where you watched it — please try again."
        assert chip_label(chip) == "TV"
        assert chip.panel.disabled is False and chip.panel.opacity == 1.0
        on_saved.assert_not_called()

    def test_no_connection_says_so(self):
        page, _api, chip, _save, _saved = build(save=MagicMock(side_effect=httpx.ConnectError("down")))
        chip.toggle()
        place_buttons(chip)[0].on_click(None)
        assert page._dialogs[-1].content.value == "Cannot reach server"

    def test_while_saving_the_choices_are_greyed_out_and_a_second_tap_sends_nothing(self):
        page, _api, chip, save, _saved = build()
        chip.toggle()
        pending = []
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        place_buttons(chip)[0].on_click(None)
        assert chip.panel.disabled is True
        assert chip.panel.opacity == pytest.approx(0.4)
        place_buttons(chip)[1].on_click(None)
        chip.toggle()  # the chip doesn't close the choices meanwhile either
        assert chip.panel.visible is True
        while pending:
            pending.pop(0)()
        save.assert_called_once_with(WatchPlaceKey("cinema"))


class TestLayout:
    def test_the_chip_sits_beside_the_date_and_the_choices_under_both(self):
        _page, _api, chip, _save, _saved = build()
        date_line = ft.Text("Watched …")
        (column,) = date_and_place(date_line, chip)
        row, panel = column.controls
        assert row.controls[0].content is date_line
        assert row.controls[0].expand and row.controls[0].expand_loose  # the date gives way at 360 px
        assert row.controls[1] is chip.chip
        assert panel is chip.panel

    def test_without_a_place_only_the_date(self):
        date_line = ft.Text("Watched …")
        assert date_and_place(date_line, None) == [date_line]
        assert date_and_place(None, None) == []
