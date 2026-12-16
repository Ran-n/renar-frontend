#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:13.683445
Revised: 2026/12/14 04:43:13.458547

Unit tests for views/stats/ranking_view.py.
Covers the _format_value pure function directly, and the full view-construction
path for the happy path, the premium-locked (403) path, and network errors.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_social import route_to_navigate

from api_client import ApiClient, ApiError
from views.stats.ranking_view import _format_value, ranking_view
from views.stats.stats_shared import format_watch_time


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


def make_api(ranking=None, error=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    if error is not None:
        api.stats_ranking.side_effect = error
    else:
        api.stats_ranking.return_value = ranking
    return api


def _content(view: ft.View) -> ft.Column:
    return view.controls[0]


def _texts(controls) -> list[ft.Text]:
    """The Texts of `controls`, looking inside the error line's column."""
    found: list[ft.Text] = []
    for control in controls:
        if isinstance(control, ft.Text):
            found.append(control)
        elif isinstance(control, ft.Column):
            found.extend(_texts(control.controls))
    return found


SINGLE_METRIC_RANKING = {
    "rank": 5,
    "total_users": 100,
    "value": 3000,
    "unit": "minutes",
    "label": "Watch time",
    "metrics": [{"key": "watch_time", "label": "Watch time"}],
    "metric": "watch_time",
}

MULTI_METRIC_RANKING = {
    **SINGLE_METRIC_RANKING,
    "metrics": [
        {"key": "watch_time", "label": "Watch time"},
        {"key": "episodes", "label": "Episodes"},
    ],
}


class TestFormatValue:
    def test_minutes_unit_delegates_to_format_watch_time(self):
        def identity(s):
            return s

        assert _format_value(3000, "minutes", identity) == format_watch_time(3000, identity)

    def test_non_minutes_unit_returns_string_of_value(self):
        assert _format_value(42, "episodes", lambda s: s) == "42"

    def test_zero_minutes_returns_zero_formatted(self):
        assert _format_value(0, "minutes", lambda s: s) == "0m"

    def test_non_minutes_zero_returns_zero_string(self):
        assert _format_value(0, "count", lambda s: s) == "0"


class TestRankingViewRoute:
    def test_view_has_correct_route(self):
        view = ranking_view(fake_page(), make_api(SINGLE_METRIC_RANKING))
        assert view.route == "/stats/ranking"

    def test_appbar_title_is_ranking(self):
        view = ranking_view(fake_page(), make_api(SINGLE_METRIC_RANKING))
        assert view.appbar.title.value == "Ranking"

    def test_back_button_navigates_to_stats(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = ranking_view(page, make_api(SINGLE_METRIC_RANKING))
        view.appbar.leading.on_click(None)
        assert navigated == ["/stats"]


class TestRankingViewHappyPath:
    def test_single_metric_renders_rank_card_without_tabs(self):
        view = ranking_view(fake_page(), make_api(SINGLE_METRIC_RANKING))
        controls = _content(view).controls
        assert not any(isinstance(c, ft.Tabs) for c in controls)
        assert any(isinstance(c, ft.Container) for c in controls)

    def test_multiple_metrics_renders_tabs(self):
        view = ranking_view(fake_page(), make_api(MULTI_METRIC_RANKING))
        controls = _content(view).controls
        tabs = [c for c in controls if isinstance(c, ft.Tabs)]
        assert len(tabs) == 1

    def test_multiple_metrics_tab_count_matches_metrics(self):
        view = ranking_view(fake_page(), make_api(MULTI_METRIC_RANKING))
        tabs = next(c for c in _content(view).controls if isinstance(c, ft.Tabs))
        assert tabs.length == 2
        assert [tab.label for tab in tabs.content.tabs] == [m["label"] for m in MULTI_METRIC_RANKING["metrics"]]

    def test_picking_a_tab_loads_that_metric(self):
        api = make_api(MULTI_METRIC_RANKING)
        view = ranking_view(fake_page(), api)
        tabs = next(c for c in _content(view).controls if isinstance(c, ft.Tabs))
        tabs.selected_index = 1
        tabs.on_change(SimpleNamespace(control=tabs))
        api.stats_ranking.assert_called_with(MULTI_METRIC_RANKING["metrics"][1]["key"])

    def test_an_older_tab_answering_late_is_dropped(self):
        page = fake_page()
        api = make_api(MULTI_METRIC_RANKING)
        view = ranking_view(page, api)
        tabs = next(c for c in _content(view).controls if isinstance(c, ft.Tabs))

        def slow(metric):
            api.stats_ranking.side_effect = lambda m: MULTI_METRIC_RANKING
            tabs.on_change(SimpleNamespace(control=tabs))
            return {**MULTI_METRIC_RANKING, "rank": 987}

        api.stats_ranking.side_effect = slow
        tabs.on_change(SimpleNamespace(control=tabs))
        assert "#987" not in str(_content(view).controls[-1].content.controls)

    def test_the_metric_is_named_in_the_users_language(self):
        page = fake_page()
        page._renar_lang = "gl"
        view = ranking_view(page, make_api({**SINGLE_METRIC_RANKING, "label": "Total watch time"}))
        label = _content(view).controls[0].content.controls[0].value
        assert label == "Tempo total de visionado"

    def test_multiple_metrics_selected_tab_index_matches_current_metric(self):
        view = ranking_view(fake_page(), make_api(MULTI_METRIC_RANKING))
        tabs = next(c for c in _content(view).controls if isinstance(c, ft.Tabs))
        assert tabs.selected_index == 0

    def test_api_stats_ranking_called_once_on_load(self):
        api = make_api(SINGLE_METRIC_RANKING)
        ranking_view(fake_page(), api)
        api.stats_ranking.assert_called_once_with(None)

    def test_rank_card_container_is_primary_container_bgcolor(self):
        view = ranking_view(fake_page(), make_api(SINGLE_METRIC_RANKING))
        containers = [c for c in _content(view).controls if isinstance(c, ft.Container)]
        rank_card = containers[0]
        assert rank_card.bgcolor == ft.Colors.PRIMARY_CONTAINER


class TestRankingViewErrorPaths:
    def test_403_renders_premium_locked_card_not_error_text(self):
        view = ranking_view(fake_page(), make_api(error=ApiError(403, "Forbidden")))
        controls = _content(view).controls
        texts = _texts(controls)
        assert not any("Could not load" in t.value for t in texts)
        assert any(isinstance(c, ft.Container) for c in controls)

    def test_403_locked_card_navigates_to_premium_on_click(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = ranking_view(page, make_api(error=ApiError(403, "Forbidden")))
        container = next(c for c in _content(view).controls if isinstance(c, ft.Container))
        container.on_click(None)
        assert "/premium" in navigated

    def test_other_api_error_shows_error_text(self):
        view = ranking_view(fake_page(), make_api(error=ApiError(500, "Server error")))
        controls = _content(view).controls
        texts = _texts(controls)
        assert any("Could not load ranking" in t.value for t in texts)

    def test_unexpected_exception_shows_error_text(self):
        view = ranking_view(fake_page(), make_api(error=RuntimeError("boom")))
        controls = _content(view).controls
        texts = _texts(controls)
        assert any("Could not load ranking" in t.value for t in texts)

    def test_401_error_calls_logout_and_returns(self):
        """Line 130: handle_401(page, api, err) returns True for 401 → logout called, no error text."""
        api = make_api(error=ApiError(401, "Unauthorized"))
        ranking_view(fake_page(), api)
        api.logout.assert_called_once()


class TestFailedLoadKeepsTheTabs:
    def test_a_failed_tab_keeps_the_strip_and_its_retry_reloads_that_metric(self):
        api = make_api()
        api.stats_ranking.side_effect = [MULTI_METRIC_RANKING, ApiError(500, "Server error"), MULTI_METRIC_RANKING]
        view = ranking_view(fake_page(), api)
        _content(view).controls[0].on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        content = _content(view)
        assert isinstance(content.controls[0], ft.Tabs)
        assert content.controls[0].selected_index == 1  # the tab the user picked
        error_line = content.controls[1]
        assert any("Could not load ranking" in t.value for t in _texts([error_line]))
        error_line.controls[1].on_click(None)  # "Try again"
        assert api.stats_ranking.call_count == 3
        assert isinstance(_content(view).controls[0], ft.Tabs)
