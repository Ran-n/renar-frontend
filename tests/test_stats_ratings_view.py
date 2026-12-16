#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:13.502147
Revised: 2026/12/14 04:43:16.524824

Unit tests for views/stats/stats_ratings_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_social import route_to_navigate

from api_client import ApiClient
from views.stats.stats_ratings_view import stats_ratings_view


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


class TestStatsRatingsViewRoute:
    def test_view_has_correct_route(self):
        view = stats_ratings_view(fake_page(), make_api({"rating_distribution": {}, "avg_rating": None}))
        assert view.route == "/stats/ratings"

    def test_appbar_title_is_ratings(self):
        view = stats_ratings_view(fake_page(), make_api({"rating_distribution": {}, "avg_rating": None}))
        assert view.appbar.title.value == "Ratings"

    def test_back_button_navigates_to_stats(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = stats_ratings_view(page, make_api({"rating_distribution": {}, "avg_rating": None}))
        view.appbar.leading.on_click(None)
        assert navigated == ["/stats"]


class TestStatsRatingsViewFill:
    def test_none_stats_shows_error_text(self):
        view = stats_ratings_view(fake_page(), make_api(None))
        text = _content(view).controls[0].controls[0]
        assert text.color == ft.Colors.ERROR

    def test_stat_card_row_is_first_control_when_stats_present(self):
        stats = {"rating_distribution": {}, "avg_rating": None}
        view = stats_ratings_view(fake_page(), make_api(stats))
        row = _content(view).controls[0]
        assert isinstance(row, ft.Row)
        assert len(row.controls) == 2

    def test_avg_rating_shown_as_dash_when_none(self):
        stats = {"rating_distribution": {}, "avg_rating": None}
        view = stats_ratings_view(fake_page(), make_api(stats))
        avg_card = _content(view).controls[0].controls[0]
        value_text = avg_card.content.controls[1]
        assert value_text.value == "—"

    def test_avg_rating_shown_as_value_when_present(self):
        stats = {"rating_distribution": {"61-70": 3}, "avg_rating": "65.0"}
        view = stats_ratings_view(fake_page(), make_api(stats))
        avg_card = _content(view).controls[0].controls[0]
        value_text = avg_card.content.controls[1]
        assert value_text.value == "65.0"

    def test_total_rated_card_shows_sum_of_distribution(self):
        stats = {"rating_distribution": {"61-70": 3, "81-90": 5}, "avg_rating": None}
        view = stats_ratings_view(fake_page(), make_api(stats))
        total_card = _content(view).controls[0].controls[1]
        value_text = total_card.content.controls[1]
        assert value_text.value == "8"

    def test_empty_distribution_shows_no_ratings_yet(self):
        stats = {"rating_distribution": {}, "avg_rating": None}
        view = stats_ratings_view(fake_page(), make_api(stats))
        controls = _content(view).controls
        texts = [c for c in controls if isinstance(c, ft.Text)]
        assert any("No ratings yet" in t.value for t in texts)

    def test_populated_distribution_renders_bar_column(self):
        stats = {"rating_distribution": {"61-70": 3, "81-90": 5}, "avg_rating": "72.0"}
        view = stats_ratings_view(fake_page(), make_api(stats))
        controls = _content(view).controls
        bar_columns = [c for c in controls if isinstance(c, ft.Column)]
        assert len(bar_columns) == 1

    def test_distribution_bar_column_has_ten_rows(self):
        stats = {"rating_distribution": {"61-70": 3, "81-90": 5}, "avg_rating": "72.0"}
        view = stats_ratings_view(fake_page(), make_api(stats))
        controls = _content(view).controls
        bar_col = next(c for c in controls if isinstance(c, ft.Column))
        assert len(bar_col.controls) == 10

    def test_zero_count_buckets_get_outline_color_bar(self):
        stats = {"rating_distribution": {"81-90": 5}, "avg_rating": "85.0"}
        view = stats_ratings_view(fake_page(), make_api(stats))
        bar_col = next(c for c in _content(view).controls if isinstance(c, ft.Column))
        first_row = bar_col.controls[0]
        bar_rect = first_row.controls[1]
        assert bar_rect.bgcolor == ft.Colors.OUTLINE

    def test_nonzero_count_bucket_gets_primary_color_bar(self):
        stats = {"rating_distribution": {"1-10": 2}, "avg_rating": "5.0"}
        view = stats_ratings_view(fake_page(), make_api(stats))
        bar_col = next(c for c in _content(view).controls if isinstance(c, ft.Column))
        first_row = bar_col.controls[0]
        bar_rect = first_row.controls[1]
        assert bar_rect.bgcolor == ft.Colors.PRIMARY
