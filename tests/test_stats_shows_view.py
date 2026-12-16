#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:13.412384
Revised: 2026/12/14 04:43:17.771792

Unit tests for views/stats/stats_shows_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from tests_support_social import route_to_navigate

from api_client import ApiClient
from views.stats.stats_shows_view import stats_shows_view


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


def _make_show(title: str = "Show A", episodes: int = 12, minutes: int = 288) -> dict:
    return {"title": title, "episodes": episodes, "minutes": minutes, "poster_url": None}


class TestStatsShowsViewRoute:
    def test_view_has_correct_route(self):
        view = stats_shows_view(fake_page(), make_api({"most_watched_shows": []}))
        assert view.route == "/stats/shows"

    def test_appbar_title_is_most_watched_shows(self):
        view = stats_shows_view(fake_page(), make_api({"most_watched_shows": []}))
        assert view.appbar.title.value == "Most watched shows"

    def test_back_button_navigates_to_stats(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = stats_shows_view(page, make_api({"most_watched_shows": []}))
        view.appbar.leading.on_click(None)
        assert navigated == ["/stats"]


class TestStatsShowsViewFill:
    def test_empty_shows_list_renders_no_shows_yet_message(self):
        view = stats_shows_view(fake_page(), make_api({"most_watched_shows": []}))
        text = _content(view).controls[0]
        assert isinstance(text, ft.Text)
        assert "No shows watched yet" in text.value

    def test_missing_shows_key_renders_empty_state(self):
        view = stats_shows_view(fake_page(), make_api({}))
        text = _content(view).controls[0]
        assert "No shows watched yet" in text.value

    def test_none_stats_shows_error_text(self):
        view = stats_shows_view(fake_page(), make_api(None))
        text = _content(view).controls[0].controls[0]
        assert text.color == ft.Colors.ERROR

    def test_one_show_renders_one_container(self):
        stats = {"most_watched_shows": [_make_show("Breaking Bad")]}
        view = stats_shows_view(fake_page(), make_api(stats))
        assert len(_content(view).controls) == 1

    def test_three_shows_render_three_containers(self):
        stats = {"most_watched_shows": [_make_show(f"Show {i}") for i in range(3)]}
        view = stats_shows_view(fake_page(), make_api(stats))
        assert len(_content(view).controls) == 3

    def test_first_show_rank_label_is_hash_one(self):
        stats = {"most_watched_shows": [_make_show("Top Show")]}
        view = stats_shows_view(fake_page(), make_api(stats))
        container = _content(view).controls[0]
        rank_text = container.content.controls[0]
        assert rank_text.value == "#1"

    def test_fourth_show_gets_on_surface_variant_color(self):
        stats = {"most_watched_shows": [_make_show(f"Show {i}") for i in range(4)]}
        view = stats_shows_view(fake_page(), make_api(stats))
        container = _content(view).controls[3]
        rank_text = container.content.controls[0]
        assert rank_text.color == ft.Colors.ON_SURFACE_VARIANT

    def test_show_title_appears_in_column(self):
        stats = {"most_watched_shows": [_make_show("My Favourite Show")]}
        view = stats_shows_view(fake_page(), make_api(stats))
        container = _content(view).controls[0]
        title_col = container.content.controls[2]
        assert title_col.controls[0].value == "My Favourite Show"

    def test_api_stats_called_once(self):
        api = make_api({"most_watched_shows": []})
        stats_shows_view(fake_page(), api)
        api.stats.assert_called_once()


@pytest.mark.parametrize(("episodes", "text"), [(1, "1 episode · 4h 48m"), (2, "2 episodes · 4h 48m")])
def test_one_episode_is_singular(episodes, text):
    """Regression: "1 episodes"."""
    stats = {"most_watched_shows": [_make_show(episodes=episodes)]}
    row = _content(stats_shows_view(fake_page(), make_api(stats))).controls[0].content
    assert row.controls[2].controls[1].value == text


class TestMedalColours:
    def test_the_top_three_ranks_take_the_text_shade_of_their_accent(self):
        stats = {"most_watched_shows": [_make_show(f"Show {i}") for i in range(3)]}
        with patch("views.stats.stats_shows_view.text_accent", side_effect=lambda page, key: f"text-{key}"):
            view = stats_shows_view(fake_page(), make_api(stats))
        colours = [row.content.controls[0].color for row in _content(view).controls]
        assert colours == ["text-yellow", "text-gray", "text-orange"]
