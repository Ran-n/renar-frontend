#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:49:30.744728
Revised: 2026/12/20 22:41:28.347705

Unit tests for views/title/watch_place_marks.py (item 53): the place of a
watch row, every place's name, the services' order and search, fetching them
once per session, and the diary's mark.
"""

from pathlib import Path
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest

from api_client import ApiClient
from api_params import StreamingPlatforms, WatchPlaceKey
from views.title.watch_place_marks import (
    OWN_PLATFORMS,
    diary_place_mark,
    known_providers,
    matching_services,
    ordered_services,
    place_name,
    place_of,
    service_mark,
    service_name,
    session_providers,
)

ASSETS = Path(__file__).resolve().parents[1] / "src" / "renar_frontend" / "assets"
PROVIDERS = [
    {"id": 8, "name": "Netflix", "logo_url": "https://image.tmdb.org/t/p/w92/netflix.jpg"},
    {"id": 337, "name": "Disney Plus", "logo_url": None},
    {"id": 119, "name": "Amazon Prime Video", "logo_url": "https://image.tmdb.org/t/p/w92/prime.jpg"},
]
PIRATED = {"id": 1_000_004, "name": "Pirated", "logo_url": None, "own": "pirated"}
JELLYFIN = {"id": 1_000_005, "name": "Jellyfin", "logo_url": None, "own": "jellyfin"}


def make_api(providers=PROVIDERS) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.side_effect = lambda url, size=None: url
    if isinstance(providers, Exception):
        api.streaming_providers.side_effect = providers
    elif isinstance(providers, StreamingPlatforms):
        api.streaming_providers.return_value = providers
    else:
        api.streaming_providers.return_value = StreamingPlatforms(providers)
    return api


class TestMarks:
    def test_a_row_from_an_older_server_has_no_place(self):
        assert place_of(None) is None
        assert place_of({"season": 1, "episode": 1}) is None

    def test_a_row_gives_its_screen_and_platform(self):
        assert place_of({"screen": None}) == WatchPlaceKey()
        assert place_of({"screen": "tv", "provider_id": 8}) == WatchPlaceKey("tv", 8)

    @pytest.mark.parametrize(
        ("where", "name"),
        [
            (WatchPlaceKey(), "Where?"),
            (WatchPlaceKey("cinema"), "Cinema"),
            (WatchPlaceKey("tv"), "TV"),
            (WatchPlaceKey("computer"), "Computer"),
            (WatchPlaceKey("tablet"), "Tablet"),
            (WatchPlaceKey("phone"), "Phone"),
            (WatchPlaceKey("a screen of a newer server"), "Where?"),
            (WatchPlaceKey(None, 8), "Netflix"),
            (WatchPlaceKey("tv", 8), "Netflix · TV"),
            (WatchPlaceKey("tv", 999), "Streaming · TV"),
        ],
    )
    def test_every_place_has_its_name(self, where, name):
        assert place_name(where, PROVIDERS, str) == name

    def test_a_platform_is_named_streaming_until_the_list_is_known(self):
        assert place_name(WatchPlaceKey(None, 8), None, str) == "Streaming"

    def test_our_own_names_are_translated_and_a_product_s_is_not(self):
        assert service_name(PIRATED, {"Pirated": "Pirata"}.get) == "Pirata"
        assert service_name(JELLYFIN, lambda text: pytest.fail(f"{text} was translated")) == "Jellyfin"

    def test_a_platform_without_a_logo_gets_its_own_mark(self):
        assert service_mark(make_api(), PIRATED, 36).icon == ft.Icons.SAILING_OUTLINED
        assert service_mark(make_api(), JELLYFIN, 36).src == "platforms/jellyfin.svg"
        assert service_mark(make_api(), PROVIDERS[1], 36).icon == ft.Icons.SMART_DISPLAY_OUTLINED

    def test_every_picture_a_platform_names_is_in_the_assets(self):
        pictures = [icon for icon, _label in OWN_PLATFORMS.values() if isinstance(icon, str)]
        assert pictures
        assert all((ASSETS / picture).is_file() for picture in pictures)

    def test_services_used_before_come_first_then_the_server_s_order(self):
        assert [p["id"] for p in ordered_services(PROVIDERS, [119, 555], str)] == [119, 8, 337]

    @pytest.mark.parametrize(("query", "ids"), [("prime", [119]), ("  NET ", [8]), ("", [8, 337, 119]), ("zzz", [])])
    def test_search_finds_names_in_any_case(self, query, ids):
        assert [p["id"] for p in matching_services(ordered_services(PROVIDERS, [], str), query, str)] == ids

    def test_search_finds_our_own_names_as_they_are_shown(self):
        assert matching_services([PIRATED], "pirata", {"Pirated": "Pirata"}.get) == [PIRATED]

    @pytest.mark.parametrize(("first", "kept"), [([], 9), ([119], 119), ([9, 119], 9)])
    def test_a_service_the_catalog_lists_twice_shows_once_and_the_chosen_one_is_kept(self, first, kept):
        """Regression: "Amazon Prime Video" stood twice in the picker, side by side."""
        twice = [{"id": 9, "name": "Amazon Prime Video", "logo_url": None}, *PROVIDERS]
        ids = [p["id"] for p in ordered_services(twice, first, str)]
        assert kept in ids and len({9, 119} & set(ids)) == 1

    def test_a_service_listed_twice_and_tapped_takes_its_name_s_place_without_moving(self):
        """Regression: the tapped id of a twice-listed name had no tile, so nothing showed as chosen."""
        twice = [{"id": 9, "name": "Amazon Prime Video", "logo_url": None}, *PROVIDERS]
        ids = [p["id"] for p in ordered_services(twice, [], str, chosen=119)]
        assert ids == [119, 8, 337]

    def test_the_services_are_fetched_once_per_session(self):
        api = make_api()
        assert known_providers(api) is None
        assert session_providers(api) == PROVIDERS
        assert session_providers(api) == PROVIDERS
        api.streaming_providers.assert_called_once()

    def test_a_list_from_the_servers_stored_copy_is_not_kept(self):
        """The catalog was down: the next opening asks again instead of showing only the stored ones all session."""
        api = make_api(StreamingPlatforms([PROVIDERS[0], PIRATED, JELLYFIN], complete=False))
        assert session_providers(api) == [PROVIDERS[0], PIRATED, JELLYFIN]
        assert known_providers(api) is None
        api.streaming_providers.return_value = StreamingPlatforms([*PROVIDERS, PIRATED])
        assert session_providers(api) == [*PROVIDERS, PIRATED]
        assert known_providers(api) == [*PROVIDERS, PIRATED]

    def test_a_failed_fetch_is_not_kept(self):
        api = make_api(httpx.ConnectError("down"))
        with pytest.raises(httpx.ConnectError):
            session_providers(api)
        api.streaming_providers.side_effect = None
        api.streaming_providers.return_value = StreamingPlatforms(PROVIDERS)
        assert session_providers(api) == PROVIDERS

    def test_the_diary_shows_a_logo_with_its_name(self):
        mark = diary_place_mark(make_api(), {"screen": None, "provider_id": 8}, PROVIDERS, str)
        assert mark.tooltip == "Netflix"
        (logo,) = mark.content.controls
        assert logo.shadow is not None  # the hairline halo keeps a dark logo's edge

    def test_the_diary_shows_the_platform_and_then_the_screen(self):
        mark = diary_place_mark(make_api(), {"screen": "tv", "provider_id": 8}, PROVIDERS, str)
        assert mark.tooltip == "Netflix · TV"
        assert mark.content.controls[1].icon == ft.Icons.TV

    def test_the_diary_shows_a_screen_s_icon(self):
        mark = diary_place_mark(make_api(), {"screen": "cinema", "provider_id": None}, None, str)
        (icon,) = mark.content.controls
        assert (mark.tooltip, icon.icon) == ("Cinema", ft.Icons.THEATERS)

    def test_the_diary_shows_nothing_when_not_said_or_unknown(self):
        assert diary_place_mark(make_api(), {"screen": None}, PROVIDERS, str) is None
        assert diary_place_mark(make_api(), {"watched_at": "2026-01-01T00:00:00Z"}, PROVIDERS, str) is None
