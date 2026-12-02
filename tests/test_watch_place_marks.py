#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:49:30.744728
Revised: 2026/12/01 11:00:37.667660

Unit tests for views/title/watch_place_marks.py (item 53): the place of a
watch row, every place's name, the services' order and search, fetching them
once per session, and the diary's mark.
"""

from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest

from api_client import ApiClient
from api_params import WatchPlaceKey
from views.title.watch_place_marks import (
    diary_place_mark,
    known_providers,
    ordered_services,
    place_name,
    place_of,
    session_providers,
)

PROVIDERS = [
    {"id": 8, "name": "Netflix", "logo_url": "https://image.tmdb.org/t/p/w92/netflix.jpg"},
    {"id": 337, "name": "Disney Plus", "logo_url": None},
    {"id": 119, "name": "Amazon Prime Video", "logo_url": "https://image.tmdb.org/t/p/w92/prime.jpg"},
]


def make_api(providers=PROVIDERS) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.side_effect = lambda url, size=None: url
    if isinstance(providers, Exception):
        api.streaming_providers.side_effect = providers
    else:
        api.streaming_providers.return_value = providers
    return api


class TestMarks:
    def test_a_row_from_an_older_server_has_no_place(self):
        assert place_of(None) is None
        assert place_of({"season": 1, "episode": 1}) is None

    def test_a_row_gives_its_place(self):
        assert place_of({"place": None}) == WatchPlaceKey()
        assert place_of({"place": "streaming", "provider_id": 8}) == WatchPlaceKey("streaming", 8)

    @pytest.mark.parametrize(
        ("where", "name"),
        [
            (WatchPlaceKey(), "Where?"),
            (WatchPlaceKey("cinema"), "Cinema"),
            (WatchPlaceKey("tv"), "TV"),
            (WatchPlaceKey("disc"), "Disc"),
            (WatchPlaceKey("file"), "File"),
            (WatchPlaceKey("other"), "Other"),
            (WatchPlaceKey("streaming", 8), "Netflix"),
            (WatchPlaceKey("streaming", 999), "Streaming"),
        ],
    )
    def test_every_place_has_its_name(self, where, name):
        assert place_name(where, PROVIDERS, str) == name

    def test_a_service_is_named_streaming_until_the_list_is_known(self):
        assert place_name(WatchPlaceKey("streaming", 8), None, str) == "Streaming"

    def test_a_streaming_place_needs_its_service_and_only_it_has_one(self):
        with pytest.raises(ValueError):
            WatchPlaceKey("streaming")
        with pytest.raises(ValueError):
            WatchPlaceKey("cinema", 8)

    def test_services_used_before_come_first_then_the_server_s_order(self):
        assert [p["id"] for p in ordered_services(PROVIDERS, [119, 555])] == [119, 8, 337]

    @pytest.mark.parametrize(("query", "ids"), [("prime", [119]), ("  NET ", [8]), ("", [8, 337, 119]), ("zzz", [])])
    def test_search_finds_names_in_any_case(self, query, ids):
        assert [p["id"] for p in ordered_services(PROVIDERS, [], query)] == ids

    def test_the_services_are_fetched_once_per_session(self):
        api = make_api()
        assert known_providers(api) is None
        assert session_providers(api) == PROVIDERS
        assert session_providers(api) == PROVIDERS
        api.streaming_providers.assert_called_once()

    def test_a_failed_fetch_is_not_kept(self):
        api = make_api(httpx.ConnectError("down"))
        with pytest.raises(httpx.ConnectError):
            session_providers(api)
        api.streaming_providers.side_effect = None
        api.streaming_providers.return_value = PROVIDERS
        assert session_providers(api) == PROVIDERS

    def test_the_diary_shows_a_logo_with_its_name(self):
        api = make_api()
        mark = diary_place_mark(api, {"place": "streaming", "provider_id": 8}, PROVIDERS, str)
        assert mark.tooltip == "Netflix"
        assert mark.content.shadow is not None  # the hairline halo keeps a dark logo's edge

    def test_the_diary_shows_a_place_s_icon(self):
        mark = diary_place_mark(make_api(), {"place": "cinema", "provider_id": None}, None, str)
        assert (mark.tooltip, mark.content.icon) == ("Cinema", ft.Icons.THEATERS)

    def test_the_diary_shows_nothing_when_not_said_or_unknown(self):
        assert diary_place_mark(make_api(), {"place": None}, PROVIDERS, str) is None
        assert diary_place_mark(make_api(), {"watched_at": "2026-01-01T00:00:00Z"}, PROVIDERS, str) is None
