#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:03:52.130841
Revised: 2026/12/14 04:43:14.564148

Unit tests for views/stats/stats_genres_view.py.
Builds the real view with a synchronous fake Page and a spec'd MagicMock
ApiClient so renamed/removed methods fail loudly rather than silently returning
a fresh Mock.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_social import route_to_navigate

from api_client import ApiClient
from views.stats.stats_genres_view import stats_genres_view


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    route_to_navigate(page)
    page.navigate = lambda route: None
    page.views = []
    page.show_dialog = lambda d: None
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    return page


def make_api(stats=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.cache_get.return_value = None
    api.stats.return_value = stats
    api.cache_set_changed.return_value = True
    api.image_src.return_value = None
    return api


def _content(view: ft.View) -> ft.Column:
    return view.controls[0]


class TestStatsGenresViewRoute:
    def test_view_has_correct_route(self):
        view = stats_genres_view(fake_page(), make_api({"top_genres": []}))
        assert view.route == "/stats/genres"

    def test_appbar_title_is_genres(self):
        view = stats_genres_view(fake_page(), make_api({"top_genres": []}))
        assert view.appbar.title.value == "Genres"

    def test_back_button_navigates_to_stats(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = stats_genres_view(page, make_api({"top_genres": []}))
        view.appbar.leading.on_click(None)
        assert navigated == ["/stats"]


class TestStatsGenresViewFill:
    def test_populated_genres_renders_a_chip_row(self):
        stats = {"top_genres": [{"genre": "Drama", "count": 15}, {"genre": "Comedy", "count": 8}]}
        view = stats_genres_view(fake_page(), make_api(stats))
        content = _content(view)
        assert isinstance(content.controls[0], ft.Row)

    def test_chip_count_matches_genre_list_length(self):
        stats = {"top_genres": [{"genre": "Drama", "count": 15}, {"genre": "Comedy", "count": 8}]}
        view = stats_genres_view(fake_page(), make_api(stats))
        chip_row = _content(view).controls[0]
        assert len(chip_row.controls) == 2

    def test_chip_label_includes_genre_and_count(self):
        stats = {"top_genres": [{"genre": "Drama", "count": 15}]}
        view = stats_genres_view(fake_page(), make_api(stats))
        chip_row = _content(view).controls[0]
        chip_label = chip_row.controls[0].content.value
        assert "Drama" in chip_label
        assert "15" in chip_label

    def test_empty_top_genres_shows_no_genres_yet_message(self):
        stats = {"top_genres": []}
        view = stats_genres_view(fake_page(), make_api(stats))
        text = _content(view).controls[0]
        assert isinstance(text, ft.Text)
        assert "No genres yet" in text.value

    def test_missing_top_genres_key_shows_empty_state(self):
        stats = {}
        view = stats_genres_view(fake_page(), make_api(stats))
        text = _content(view).controls[0]
        assert isinstance(text, ft.Text)
        assert "No genres yet" in text.value

    def test_none_stats_shows_error_text(self):
        view = stats_genres_view(fake_page(), make_api(None))
        text = _content(view).controls[0].controls[0]
        assert isinstance(text, ft.Text)
        assert text.color == ft.Colors.ERROR

    def test_api_stats_is_called_once(self):
        api = make_api({"top_genres": []})
        stats_genres_view(fake_page(), api)
        api.stats.assert_called_once()
