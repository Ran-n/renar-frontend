#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:13.590881
Revised: 2026/12/14 04:43:14.033979

Unit tests for views/stats/stats_activity_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_social import route_to_navigate

from api_client import ApiClient
from i18n.translations import TRANSLATIONS
from views.stats.stats_activity_view import WEEKDAY_SHORT, WEEKDAYS, stats_activity_view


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


MINIMAL_STATS = {
    "episodes_last_7_days": 3,
    "episodes_last_30_days": 12,
    "current_streak_days": 5,
    "longest_streak_days": 14,
}


class TestStatsActivityViewRoute:
    def test_view_has_correct_route(self):
        view = stats_activity_view(fake_page(), make_api(MINIMAL_STATS))
        assert view.route == "/stats/activity"

    def test_appbar_title_is_activity(self):
        view = stats_activity_view(fake_page(), make_api(MINIMAL_STATS))
        assert view.appbar.title.value == "Activity"

    def test_back_button_navigates_to_stats(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = stats_activity_view(page, make_api(MINIMAL_STATS))
        view.appbar.leading.on_click(None)
        assert navigated == ["/stats"]


class TestStatsActivityViewFill:
    def test_none_stats_shows_error_text(self):
        view = stats_activity_view(fake_page(), make_api(None))
        text = _content(view).controls[0].controls[0]
        assert text.color == ft.Colors.ERROR

    def test_two_stat_card_rows_rendered_for_episodes_and_streaks(self):
        view = stats_activity_view(fake_page(), make_api(MINIMAL_STATS))
        rows = [c for c in _content(view).controls if isinstance(c, ft.Row)]
        assert len(rows) >= 2

    def test_with_most_active_day_shows_text(self):
        stats = {**MINIMAL_STATS, "most_active_day": "Saturday"}
        view = stats_activity_view(fake_page(), make_api(stats))
        texts = [c for c in _content(view).controls if isinstance(c, ft.Text)]
        values = [t.value for t in texts]
        assert any("Saturday" in v for v in values)

    def test_without_most_active_day_no_day_text_shown(self):
        view = stats_activity_view(fake_page(), make_api(MINIMAL_STATS))
        texts = [c for c in _content(view).controls if isinstance(c, ft.Text)]
        values = [t.value for t in texts]
        assert all("Most active day" not in v for v in values)

    def test_with_activity_by_weekday_renders_bar_chart_header(self):
        stats = {**MINIMAL_STATS, "activity_by_weekday": {"Monday": 5, "Friday": 10}}
        view = stats_activity_view(fake_page(), make_api(stats))
        texts = [c for c in _content(view).controls if isinstance(c, ft.Text)]
        assert any("By day of week" in t.value for t in texts)

    def test_with_activity_by_weekday_renders_seven_bars(self):
        stats = {**MINIMAL_STATS, "activity_by_weekday": {"Monday": 5, "Friday": 10}}
        view = stats_activity_view(fake_page(), make_api(stats))
        bar_cols = [c for c in _content(view).controls if isinstance(c, ft.Column)]
        assert len(bar_cols) == 1
        assert len(bar_cols[0].controls) == 7

    def test_without_activity_by_weekday_no_bar_column(self):
        view = stats_activity_view(fake_page(), make_api(MINIMAL_STATS))
        bar_cols = [c for c in _content(view).controls if isinstance(c, ft.Column)]
        assert len(bar_cols) == 0

    def test_weekdays_and_short_labels_are_paired_correctly(self):
        assert len(WEEKDAYS) == 7
        assert len(WEEKDAY_SHORT) == 7
        assert WEEKDAYS[0] == "Monday" and WEEKDAY_SHORT[0] == "Mon"
        assert WEEKDAYS[6] == "Sunday" and WEEKDAY_SHORT[6] == "Sun"

    def test_zero_count_weekday_bar_gets_outline_color(self):
        stats = {**MINIMAL_STATS, "activity_by_weekday": {"Friday": 10}}
        view = stats_activity_view(fake_page(), make_api(stats))
        bar_col = next(c for c in _content(view).controls if isinstance(c, ft.Column))
        monday_row = bar_col.controls[0]
        bar_rect = monday_row.controls[1]
        assert bar_rect.bgcolor == ft.Colors.OUTLINE

    def test_nonzero_count_weekday_bar_gets_primary_color(self):
        stats = {**MINIMAL_STATS, "activity_by_weekday": {"Friday": 10}}
        view = stats_activity_view(fake_page(), make_api(stats))
        bar_col = next(c for c in _content(view).controls if isinstance(c, ft.Column))
        friday_row = bar_col.controls[4]
        bar_rect = friday_row.controls[1]
        assert bar_rect.bgcolor == ft.Colors.PRIMARY


def test_days_and_streaks_are_in_the_users_language():
    """Regression: weekday names and the streak's "d" were always English."""
    page = fake_page()
    page._renar_lang = "pt"
    stats = {**MINIMAL_STATS, "most_active_day": "Friday", "activity_by_weekday": {"Friday": 3}}
    controls = _content(stats_activity_view(page, make_api(stats))).controls
    assert any(isinstance(c, ft.Text) and "sexta-feira" in c.value for c in controls)
    assert [row.controls[0].value for row in controls[-1].controls] == ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def test_every_weekday_the_server_names_is_translated():
    for lang, table in TRANSLATIONS.items():
        missing = {*WEEKDAYS, *WEEKDAY_SHORT} - set(table)
        assert not missing, f"[{lang}] {missing}"


def test_the_activity_page_asks_for_stats_on_the_device_s_clock():
    """Item 51: the streaks and weekdays shown here are counted on the user's clock."""
    api = make_api(MINIMAL_STATS)
    api.client_utc_offset.return_value = 120
    stats_activity_view(fake_page(), api)
    api.stats.assert_called_with(utc_offset=120)
