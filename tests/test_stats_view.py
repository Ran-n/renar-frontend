#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:13.773908
Revised: 2026/12/14 19:19:17.037982

Unit tests for views/stats/stats_view.py.
Tests the two module-level pure(-ish) helpers _fill_rank_badge and _ranking_row
directly, and the full view-construction path via the real stats_view() function.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
from tests_support_authenticator import button, texts

from api_client import ApiClient, ApiError
from i18n import tr
from views.stats import stats_view as sview
from views.stats.stats_view import _fill_rank_badge, _ranking_row, stats_view


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.show_dialog = lambda d: None
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    return page


def make_api(stats=None, ranking=None, ranking_error=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.cache_get.return_value = None
    api.stats.return_value = stats
    api.cache_set_changed.return_value = True
    api.image_src.return_value = None
    if ranking_error is not None:
        api.stats_ranking.side_effect = ranking_error
    else:
        api.stats_ranking.return_value = ranking
    return api


def _content(view: ft.View) -> ft.Column:
    return view.controls[0]


MINIMAL_STATS = {
    "total_watch_minutes": 125,
    "film_minutes": 60,
    "tv_minutes": 65,
    "films_watched": 10,
    "episodes_watched": 20,
    "shows_completed": 3,
    "shows_watching": 5,
    "episodes_last_7_days": 2,
    "current_streak_days": 7,
    "most_watched_shows": [{"title": "Show A", "episodes": 10, "minutes": 240}],
    "rating_distribution": {"61-70": 3},
    "avg_rating": "65.0",
    "top_genres": [{"genre": "Drama", "count": 15}],
}

MINIMAL_RANKING = {
    "rank": 5,
    "total_users": 100,
    "value": 3000,
    "unit": "minutes",
    "label": "Watch time",
    "metrics": [{"key": "watch_time", "label": "Watch time"}],
    "metric": "watch_time",
}


class TestFillRankBadge:
    def test_none_ranking_sets_lock_icon(self):
        badge = ft.Container()
        _fill_rank_badge(badge, None, lambda s: s, lambda e: None)
        assert isinstance(badge.content, ft.Icon)
        assert badge.content.icon == ft.Icons.LOCK

    def test_none_ranking_sets_premium_tooltip(self):
        badge = ft.Container()
        _fill_rank_badge(badge, None, lambda s: s, lambda e: None)
        assert "Premium" in badge.tooltip

    def test_none_ranking_makes_badge_visible(self):
        badge = ft.Container(visible=False)
        _fill_rank_badge(badge, None, lambda s: s, lambda e: None)
        assert badge.visible is True

    def test_ranked_sets_row_content_with_rank_number(self):
        badge = ft.Container()
        r = {"rank": 7, "total_users": 100}
        _fill_rank_badge(badge, r, lambda s: s, lambda e: None)
        assert isinstance(badge.content, ft.Row)
        texts = [c for c in badge.content.controls if isinstance(c, ft.Text)]
        assert any("7" in t.value for t in texts)

    def test_ranked_clears_click_handler_and_tooltip(self):
        badge = ft.Container()
        _fill_rank_badge(badge, {"rank": 3, "total_users": 100}, lambda s: s, lambda e: None)
        assert badge.on_click is None
        assert badge.tooltip is None

    def test_ranked_makes_badge_visible(self):
        badge = ft.Container(visible=False)
        _fill_rank_badge(badge, {"rank": 3, "total_users": 100}, lambda s: s, lambda e: None)
        assert badge.visible is True

    def test_a_rank_past_the_last_place_shows_as_the_last(self):
        """Regression: an unconfirmed viewer's badge said "#101" while the ranking row said "#100 of 100"."""
        badge = ft.Container()
        _fill_rank_badge(badge, {"rank": 101, "total_users": 100}, lambda s: s, lambda e: None)
        texts = [c.value for c in badge.content.controls if isinstance(c, ft.Text)]
        assert texts == ["#100"]


class TestRankingRow:
    def _acc(self) -> dict:
        from branding.themes import accents

        return accents(fake_page())

    def test_none_ranking_returns_locked_container(self):
        row = _ranking_row(None, lambda s: s, self._acc(), lambda e: None, lambda e: None)
        assert isinstance(row, ft.Container)
        assert row.ink is True

    def test_none_ranking_container_navigates_to_premium(self):
        navigated = []
        row = _ranking_row(None, lambda s: s, self._acc(), lambda e: navigated.append("/premium"), lambda e: None)
        row.on_click(None)
        assert "/premium" in navigated

    def test_ranked_returns_a_container_with_rank_info_in_subtitle(self):
        r = {"rank": 5, "total_users": 100, "label": "Watch time"}
        row = _ranking_row(r, lambda s: s, self._acc(), lambda e: None, lambda e: None)
        assert isinstance(row, ft.Container)
        row_content = row.content
        assert isinstance(row_content, ft.Row)
        col = next(c for c in row_content.controls if isinstance(c, ft.Column))
        subtitle_text = col.controls[1].value
        assert "#5" in subtitle_text
        assert "100" in subtitle_text


class TestStatsViewRoute:
    def test_view_has_correct_route(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        assert view.route == "/stats"

    def test_appbar_title_is_stats(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        assert view.appbar.title.value == "Stats"

    def test_navigation_bar_is_present(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        assert view.navigation_bar is not None


class TestStatsViewFill:
    def test_none_stats_shows_error_text(self):
        view = stats_view(fake_page(), make_api(stats=None, ranking_error=ApiError(403, "Forbidden")))
        controls = _content(view).controls
        assert any(isinstance(c, ft.Text) and c.color == ft.Colors.ERROR for c in controls)

    def test_hero_watch_time_card_is_first_control(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        controls = _content(view).controls
        assert isinstance(controls[0], ft.Container)
        assert controls[0].bgcolor == ft.Colors.PRIMARY_CONTAINER

    def test_overview_section_header_present(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        texts = [c for c in _content(view).controls if isinstance(c, ft.Text)]
        assert any("Overview" in t.value for t in texts)

    def test_explore_section_header_present(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        texts = [c for c in _content(view).controls if isinstance(c, ft.Text)]
        assert any("Explore" in t.value for t in texts)

    def test_api_stats_called_once(self):
        api = make_api(stats=MINIMAL_STATS, ranking_error=ApiError(403, "Forbidden"))
        stats_view(fake_page(), api)
        api.stats.assert_called_once()

    def test_ranking_slot_made_visible_after_successful_ranking(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking=MINIMAL_RANKING))
        controls = _content(view).controls
        ranking_slot = controls[1]
        assert isinstance(ranking_slot, ft.Container)
        assert ranking_slot.visible is True

    def test_403_ranking_still_shows_locked_teaser_in_slot(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking_error=ApiError(403, "Forbidden")))
        controls = _content(view).controls
        ranking_slot = controls[1]
        assert isinstance(ranking_slot, ft.Container)
        assert ranking_slot.visible is True

    def test_ranking_fetch_exception_skips_slot_update(self):
        view = stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking_error=RuntimeError("network down")))
        controls = _content(view).controls
        ranking_slot = controls[1]
        assert isinstance(ranking_slot, ft.Container)
        assert ranking_slot.visible is False

    def test_no_genres_shows_no_genres_yet_subtitle_in_genres_row(self):
        stats = {**MINIMAL_STATS, "top_genres": []}
        view = stats_view(fake_page(), make_api(stats=stats, ranking_error=ApiError(403, "x")))
        nav_rows = [c for c in _content(view).controls if isinstance(c, ft.Container) and c.ink]
        genre_row = nav_rows[-1]
        col = next(c for c in genre_row.content.controls if isinstance(c, ft.Column))
        subtitle = col.controls[1].value
        assert "No genres yet" in subtitle

    def test_no_shows_shows_fallback_subtitle_in_shows_row(self):
        stats = {**MINIMAL_STATS, "most_watched_shows": []}
        view = stats_view(fake_page(), make_api(stats=stats, ranking_error=ApiError(403, "x")))
        nav_rows = [c for c in _content(view).controls if isinstance(c, ft.Container) and c.ink]
        shows_row = nav_rows[-3]
        col = next(c for c in shows_row.content.controls if isinstance(c, ft.Column))
        subtitle = col.controls[1].value
        assert "No shows watched yet" in subtitle


class TestDiaryLink:
    def test_explore_section_opens_with_the_diary_row(self):
        """The Diary row is the first link under Explore and goes to
        /stats/diary."""
        page = fake_page()
        visited = []
        page.navigate = visited.append
        view = stats_view(page, make_api(stats=MINIMAL_STATS, ranking_error=ApiError(403, "x")))
        nav_rows = [c for c in _content(view).controls if isinstance(c, ft.Container) and c.ink]
        diary_row = nav_rows[-5]
        col = next(c for c in diary_row.content.controls if isinstance(c, ft.Column))
        assert [t.value for t in col.controls] == ["Diary", "Everything you watched, day by day"]
        diary_row.on_click(None)
        assert visited == ["/stats/diary"]


class TestRankingFailures:
    def test_a_failed_ranking_is_logged(self, caplog):
        """Regression: a server error on the ranking left no trace."""
        with caplog.at_level("WARNING"):
            stats_view(fake_page(), make_api(stats=MINIMAL_STATS, ranking_error=ApiError(500, "boom")))
        assert "ranking fetch failed" in caplog.text

    def test_an_expired_session_signs_out(self):
        api = make_api(stats=MINIMAL_STATS, ranking_error=ApiError(401, "Could not validate credentials"))
        with patch.object(sview, "handle_401") as handle:
            stats_view(fake_page(), api)
        assert handle.call_args.args[1] is api


class TestFailedLoadAndPartialAnswers:
    def test_a_failed_load_offers_try_again_that_loads_the_stats(self):
        api = make_api(stats=None, ranking=MINIMAL_RANKING)
        view = stats_view(fake_page(), api)
        assert "Could not load stats" in texts(view)
        api.stats.return_value = MINIMAL_STATS
        button(view, "Try again").on_click(None)
        assert "Could not load stats" not in texts(view)
        assert "Films watched" in texts(view)

    def test_an_answer_missing_a_count_still_fills_the_page(self):
        partial = {key: value for key, value in MINIMAL_STATS.items() if key != "films_watched"}
        view = stats_view(fake_page(), make_api(stats=partial, ranking=MINIMAL_RANKING))
        assert "Overview" in texts(view)


class TestRankingLabelIsTranslated:
    def test_the_ranking_label_is_said_in_the_users_language(self):
        from branding.themes import accents

        page = fake_page()
        page._renar_lang = "gl"
        r = {"rank": 5, "total_users": 100, "label": "Total watch time"}
        row = _ranking_row(r, tr(page), accents(page), lambda e: None, lambda e: None)
        column = next(c for c in row.content.controls if isinstance(c, ft.Column))
        assert column.controls[0].value == "Tempo total de visionado"
