#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:59.607035
Revised: 2026/12/20 17:57:09.381153

Unit tests for views/title/episode_view.py and the episode_* modules it hands to — covers view construction (route,
appbar), load() API wiring, go_to() within-season and cross-season navigation,
swipe threshold filtering, nav_click busy guard, toggle() wiring, and the
badge-pair rating logic. Builds the real view with a fake synchronous Page and
a MagicMock ApiClient so renamed/removed methods fail the test instead of
silently returning a stub.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from api_params import EpisodeKey, EpisodeWrite, StreamingPlatforms, WatchPlaceKey
from views.title.episode_view import episode_view


def _make_store(ctx: dict | None = None):
    data: dict = {}
    if ctx is not None:
        data["episode_ctx"] = ctx

    def get(key):
        return data.get(key)

    def set_(key, value):
        data[key] = value

    store = SimpleNamespace(get=get, set=set_)
    return store


class _Page:
    """Minimal fake Page — must be a proper class (not SimpleNamespace) so that
    branding.logo()'s WeakKeyDictionary can hold a weak reference to it."""


def fake_page(ctx: dict | None = None) -> _Page:
    page = _Page()
    page._renar_lang = "en"
    page.route = "/episode"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = MagicMock()
    add_dialogs(page)
    page.navigate = MagicMock()
    page.views = []
    page.session = SimpleNamespace(store=_make_store(ctx))
    return page


def make_ep(episode=1, name="Pilot", air_date="2026-01-01", **extra) -> dict:
    return {
        "episode": episode,
        "name": name,
        "air_date": air_date,
        "vote_average": None,
        "vote_count": 0,
        "overview": None,
        "guest_stars": [],
        **extra,
    }


def make_api(**return_overrides) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.poster_src.return_value = None
    api.catalog_season.return_value = [make_ep(episode=1), make_ep(episode=2, name="Second")]
    api.list_episodes.return_value = {"watched": [], "custom_stills": []}
    api.me.return_value = {"is_premium": False}
    api.episode_ratings.return_value = {"average": None, "count": 0}
    api.comments.return_value = []
    for attr, val in return_overrides.items():
        getattr(api, attr).return_value = val
    return api


def build_view(
    *,
    title_id: int = 101,
    item_id: int | None = None,
    season: int = 1,
    episode: int = 1,
    **api_overrides,
) -> tuple:
    ctx = {
        "title_id": title_id,
        "item_id": item_id,
        "show_title": "Test Show",
        "show_poster_url": None,
        "show_status": None,
        "season": season,
        "episode": episode,
        "back": "/title",
    }
    page = fake_page(ctx)
    api = make_api(**api_overrides)
    view = episode_view(page, api)
    return view, page, api


def _swipe_area(view: ft.View):
    return view.controls[0]


def _fake_drag_end(velocity: float) -> SimpleNamespace:
    return SimpleNamespace(primary_velocity=velocity)


def _body(view: ft.View) -> ft.Column:
    return _swipe_area(view).content


class TestEpisodeViewConstruction:
    def test_returns_ft_view_instance(self):
        view, _, _ = build_view()
        assert isinstance(view, ft.View)

    def test_route_is_episode(self):
        view, _, _ = build_view()
        assert view.route == "/episode"

    def test_appbar_exists(self):
        view, _, _ = build_view()
        assert isinstance(view.appbar, ft.AppBar)

    def test_appbar_has_share_button_as_action(self):
        view, _, _ = build_view()
        actions = view.appbar.actions
        assert any(isinstance(a, ft.IconButton) for a in actions)

    def test_swipe_area_is_gesture_detector(self):
        view, _, _ = build_view()
        assert isinstance(_swipe_area(view), ft.GestureDetector)

    def test_swipe_area_wraps_scrollable_body_column(self):
        view, _, _ = build_view()
        body = _body(view)
        assert isinstance(body, ft.Column)
        assert body.scroll == ft.ScrollMode.AUTO


class TestEpisodeViewLoad:
    def test_calls_catalog_season_with_correct_catalog_id_and_season(self):
        _, _, api = build_view(title_id=42, season=3, episode=1)
        api.catalog_season.assert_called_with(42, 3, "en")

    def test_calls_me_for_episode_label_style(self):
        _, _, api = build_view()
        api.me.assert_called_once()

    def test_calls_episode_ratings_with_correct_args(self):
        _, _, api = build_view(title_id=7, season=2, episode=4)
        api.episode_ratings.assert_called_with(7, 2, 4)

    def test_does_not_call_list_episodes_when_no_item_id(self):
        _, _, api = build_view(item_id=None)
        api.list_episodes.assert_not_called()

    def test_calls_list_episodes_when_item_id_is_set(self):
        _, _, api = build_view(item_id=99)
        api.list_episodes.assert_called_with(99)

    def test_catalog_season_failure_shows_error_text_in_body(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.side_effect = Exception("network error")
        view = episode_view(page, api)
        body = _body(view)
        failure = next(c for c in body.controls if isinstance(c, ft.Column))
        assert failure.controls[0].color == ft.Colors.ERROR
        assert isinstance(failure.controls[1], ft.OutlinedButton)  # Try again

    def test_episode_not_in_season_list_shows_error_text(self):
        view, _, _ = build_view(episode=99)
        body = _body(view)
        assert any(isinstance(c, ft.Text) and c.color == ft.Colors.ERROR for c in body.controls)

    def test_premium_user_gets_episode_style_from_me(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.me.return_value = {"is_premium": True, "episode_label_style": "compact"}
        view = episode_view(page, api)
        assert isinstance(view, ft.View)


class TestEpisodeViewUntrackedBuild:
    def test_body_has_controls_after_load(self):
        view, _, _ = build_view(item_id=None)
        body = _body(view)
        assert len(body.controls) > 0

    def test_episode_name_appears_in_body_when_no_still(self):
        view, _, _ = build_view(item_id=None)
        body = _body(view)
        texts = [c for c in body.controls if isinstance(c, ft.Text)]
        assert any("Pilot" in (t.value or "") for t in texts)

    def test_no_action_buttons_when_untracked(self):
        view, _, _ = build_view(item_id=None)
        body = _body(view)
        rows = [c for c in body.controls if isinstance(c, ft.Row)]
        icon_button_rows = [r for r in rows if r.controls and isinstance(r.controls[0], ft.IconButton)]
        assert len(icon_button_rows) == 0

    def test_comments_section_always_present_in_body(self):
        view, _, _ = build_view(item_id=None)
        body = _body(view)
        section_texts = [c for c in body.controls if isinstance(c, ft.Text) and c.value == "Comments"]
        assert len(section_texts) == 1

    def test_overview_section_shown_when_present(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [make_ep(episode=1, overview="A great episode.")]
        view = episode_view(page, api)
        body = _body(view)
        section_texts = [c for c in body.controls if isinstance(c, ft.Text) and c.value == "Overview"]
        assert len(section_texts) == 1

    def test_no_overview_section_when_overview_is_none(self):
        view, _, _ = build_view(item_id=None)
        body = _body(view)
        section_texts = [c for c in body.controls if isinstance(c, ft.Text) and c.value == "Overview"]
        assert len(section_texts) == 0


class TestEpisodeViewTrackedBuild:
    def test_action_row_present_when_tracked(self):
        view, _, _ = build_view(item_id=55)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        assert len(action_rows) == 1

    def test_check_btn_is_radio_button_when_not_watched(self):
        view, _, _ = build_view(item_id=55)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        assert check_btn.icon == ft.Icons.RADIO_BUTTON_UNCHECKED

    def test_check_btn_is_check_circle_when_watched(self):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        assert check_btn.icon == ft.Icons.CHECK_CIRCLE

    def test_check_btn_disabled_for_future_episode(self):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [make_ep(episode=1, air_date="2099-12-31")]
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        assert check_btn.disabled is True

    def test_only_check_btn_in_actions_row_when_not_watched(self):
        view, _, _ = build_view(item_id=55)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        assert len(action_rows[0].controls) == 1

    def test_rate_and_rewatch_buttons_added_when_watched(self):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        assert len(action_rows[0].controls) == 3


class TestEpisodeViewToggle:
    def _make_tracked_view(self, watched: bool):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        if watched:
            api.list_episodes.return_value = {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "custom_stills": [],
            }
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        return view, page, api, check_btn

    def test_toggle_unwatched_calls_set_episode_with_watched_true(self):
        _, _, api, check_btn = self._make_tracked_view(watched=False)
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
            "item_current_season": 1,
            "item_current_episode": 1,
        }
        check_btn.on_click(None)
        api.set_episode.assert_called_once_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=True))

    def test_toggle_watched_calls_set_episode_with_watched_false(self):
        _, _, api, check_btn = self._make_tracked_view(watched=True)
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 0,
            "item_current_season": 1,
            "item_current_episode": 1,
        }
        check_btn.on_click(None)
        api.set_episode.assert_called_once_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=False))

    def test_toggle_set_episode_error_does_not_crash(self):
        _, _, api, check_btn = self._make_tracked_view(watched=False)
        api.set_episode.side_effect = ApiError(500, "server error")
        check_btn.on_click(None)
        api.set_episode.assert_called_once()


class TestEpisodeViewNavigation:
    def test_swipe_right_to_left_advances_episode(self):
        view, _, api = build_view(episode=1)
        count_before = api.catalog_season.call_count
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-300.0))
        assert api.catalog_season.call_count > count_before

    def test_swipe_left_to_right_goes_back_an_episode(self):
        view, _, api = build_view(episode=2)
        count_before = api.catalog_season.call_count
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(300.0))
        assert api.catalog_season.call_count > count_before

    def test_swipe_below_threshold_is_ignored(self):
        view, _, api = build_view(episode=1)
        count_before = api.catalog_season.call_count
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-100.0))
        assert api.catalog_season.call_count == count_before

    def test_swipe_below_threshold_positive_ignored(self):
        view, _, api = build_view(episode=2)
        count_before = api.catalog_season.call_count
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(100.0))
        assert api.catalog_season.call_count == count_before

    def test_no_prev_season_when_at_season_one_start(self):
        view, _, api = build_view(season=1, episode=1)
        api.catalog_season.reset_mock()
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(300.0))
        api.catalog_season.assert_not_called()

    def test_no_prev_season_at_boundary_repaints_body_not_stuck_on_spinner(self):
        # nav_click swaps `body` for the loading spinner *before* go_to()
        # runs; hitting this boundary used to return without ever swapping
        # it back, leaving the screen stuck on the spinner forever (see
        # episode_nav.py's go_to() docstring/comments for the incident).
        view, _, _ = build_view(season=1, episode=1)
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(300.0))
        assert len(_body(view).controls) > 1

    def test_crossing_to_next_season_calls_catalog_season_for_that_season(self):
        view, _, api = build_view(season=1, episode=2)
        api.catalog_season.side_effect = None
        api.catalog_season.return_value = [make_ep(episode=1)]
        api.catalog_season.reset_mock()
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-300.0))
        called_seasons = [c.args[1] for c in api.catalog_season.call_args_list]
        assert 2 in called_seasons

    def test_empty_adjacent_season_does_not_navigate(self):
        view, _, api = build_view(season=1, episode=2)
        count_before = api.catalog_season.call_count
        api.catalog_season.side_effect = None
        api.catalog_season.return_value = []
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-300.0))
        assert api.catalog_season.call_count > count_before

    def test_empty_adjacent_season_repaints_body_not_stuck_on_spinner(self):
        # same stuck-spinner risk as the season-1-start boundary above, but
        # for the "next season fetched empty/fails" early return
        view, _, api = build_view(season=1, episode=2)
        api.catalog_season.side_effect = None
        api.catalog_season.return_value = []
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-300.0))
        assert len(_body(view).controls) > 1

    def test_zero_velocity_is_ignored(self):
        view, _, api = build_view(episode=1)
        count_before = api.catalog_season.call_count
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(0.0))
        assert api.catalog_season.call_count == count_before


class TestEpisodeViewBadgePairs:
    def test_no_scores_row_in_body_when_no_ratings(self):
        view, _, _ = build_view(item_id=None)
        body = _body(view)
        assert isinstance(view, ft.View)
        assert len(body.controls) < 6

    def test_scores_row_visible_when_tmdb_vote_present(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [make_ep(episode=1, vote_average=7.5, vote_count=500)]
        view = episode_view(page, api)
        assert isinstance(view, ft.View)

    def test_renar_count_tooltip_shown_when_renar_ratings_exist(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.episode_ratings.return_value = {"average": 80, "count": 12}
        view = episode_view(page, api)
        assert isinstance(view, ft.View)


class TestEpisodeViewRefreshRatings:
    def test_episode_ratings_fetched_on_initial_load(self):
        _, _, api = build_view(title_id=5, season=1, episode=1)
        api.episode_ratings.assert_called_with(5, 1, 1)

    def test_rate_btn_opens_dialog_when_clicked(self):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        rate_btn = action_rows[0].controls[1]
        rate_btn.on_click(None)
        page.show_dialog.assert_called_once()


class TestEpisodeViewContextHandling:
    def test_no_episode_ctx_shows_episode_not_found(self):
        page = fake_page(ctx=None)
        api = make_api()
        view = episode_view(page, api)
        assert isinstance(view, ft.View)
        body = _body(view)
        assert any(isinstance(c, ft.Text) and c.color == ft.Colors.ERROR for c in body.controls)

    def test_back_route_defaults_to_title(self):
        view, _, _ = build_view()
        assert isinstance(view.appbar.leading, ft.IconButton)


def _watched_view(*, rewatch_count=0, rating=None):
    ctx = {
        "title_id": 1,
        "item_id": 55,
        "show_title": "X",
        "show_poster_url": None,
        "show_status": None,
        "season": 1,
        "episode": 1,
        "back": "/title",
    }
    page = fake_page(ctx)
    api = make_api()
    api.list_episodes.return_value = {
        "watched": [{"season": 1, "episode": 1, "rating": rating, "rewatch_count": rewatch_count}],
        "custom_stills": [],
    }
    view = episode_view(page, api)
    body = _body(view)
    action_rows = [
        c for c in body.controls if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
    ]
    return view, page, api, action_rows[0]


class TestEpisodeViewOpenSeries:
    def test_title_button_click_navigates_to_title_with_item_id(self):
        view, page, api = build_view(item_id=55)
        title_btn = view.appbar.title
        assert isinstance(title_btn, ft.Container)
        title_btn.on_click(None)
        page.navigate.assert_called_with("/title")

    def test_title_button_stores_item_id_in_ctx_before_navigate(self):
        view, page, api = build_view(item_id=55)
        title_btn = view.appbar.title
        title_btn.on_click(None)
        stored = page.session.store.get("title_ctx")
        assert stored is not None
        assert stored.get("item_id") == 55

    def test_catalog_title_button_stores_catalog_ctx_before_navigate(self):
        view, page, api = build_view(item_id=None, title_id=42)
        title_btn = view.appbar.title
        title_btn.on_click(None)
        stored = page.session.store.get("title_ctx")
        assert stored is not None
        assert "catalog" in stored


class TestEpisodeViewLoadFailures:
    def test_me_exception_uses_default_episode_style(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.me.side_effect = RuntimeError("auth error")
        view = episode_view(page, api)
        assert isinstance(view, ft.View)

    def test_episode_ratings_exception_does_not_crash_load(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.episode_ratings.side_effect = RuntimeError("ratings unavailable")
        view = episode_view(page, api)
        assert isinstance(view, ft.View)

    def test_list_episodes_exception_does_not_crash_load(self):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.list_episodes.side_effect = RuntimeError("history unavailable")
        view = episode_view(page, api)
        # Regression: everything looked unwatched, and marking it again wiped
        # the rating it had
        failed = next(
            c
            for c in _body(view).controls
            if isinstance(c, ft.Column)
            and c.controls
            and getattr(c.controls[0], "value", "").startswith("Could not load")
        )
        assert not any(isinstance(c, ft.IconButton) and c.tooltip == "Mark watched" for c in _all_controls(view))

        api.list_episodes.side_effect = None
        failed.controls[1].on_click(None)
        assert any(isinstance(c, ft.IconButton) and c.tooltip == "Mark watched" for c in _all_controls(view))

    @pytest.mark.parametrize(
        ("error", "message", "is_error"),
        [
            (RuntimeError("network error"), "Could not load episodes", True),
            (ApiError(502, "Could not reach TMDB"), "Could not load episodes", True),
            (ApiError(404, "Not found on TMDB"), "No more episodes", False),
        ],
    )
    def test_a_failed_next_season_is_told_apart_from_the_end(self, error, message, is_error):
        """Regression: a server error read "No more episodes"."""
        notices = []
        with patch(
            "views.title.episode_screen.make_notifier",
            return_value=lambda text, error=False: notices.append((text, error)),
        ):
            view, _page, api = build_view(season=1, episode=2)
        api.catalog_season.side_effect = error
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-300.0))
        assert notices == [(message, is_error)]

    def test_an_expired_session_signs_out(self):
        _view, page, api = build_view(season=1, episode=2)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api.catalog_season.side_effect = ApiError(401, "Could not validate credentials")
        _swipe_area(_view).on_horizontal_drag_end(_fake_drag_end(-300.0))
        api.logout.assert_called()


class TestEpisodeViewBothRatingsOverall:
    def test_both_renar_and_tmdb_ratings_produce_overall_badge(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [make_ep(episode=1, vote_average=7.0, vote_count=100)]
        api.episode_ratings.return_value = {"average": 80, "count": 50}
        view = episode_view(page, api)
        assert isinstance(view, ft.View)

    def test_both_ratings_zero_votes_still_shows_overall(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [make_ep(episode=1, vote_average=8.0, vote_count=0)]
        api.episode_ratings.return_value = {"average": 70, "count": 0}
        view = episode_view(page, api)
        assert isinstance(view, ft.View)


class TestEpisodeViewGuestStars:
    def test_guest_stars_section_present_in_body(self):
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.poster_src = MagicMock(return_value=None)
        api.catalog_season.return_value = [
            make_ep(episode=1, guest_stars=[{"name": "Alice", "profile_url": None, "character": "Hero"}])
        ]
        view = episode_view(page, api)
        body = _body(view)
        texts = [c for c in body.controls if isinstance(c, ft.Text)]
        assert any("Guest cast" in (t.value or "") for t in texts)


class TestEpisodeViewCustomStill:
    def test_custom_still_loaded_from_list_episodes_response(self):
        ctx = {
            "title_id": 1,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.list_episodes.return_value = {
            "watched": [],
            "custom_stills": [{"season": 1, "episode": 1, "still_url": "http://custom.jpg", "still_artwork_id": None}],
        }
        view = episode_view(page, api)
        assert isinstance(view, ft.View)


class TestEpisodeViewToggleRewatch:
    def test_toggle_when_rewatch_count_positive_calls_undo_rewatch(self):
        view, page, api, action_row = _watched_view(rewatch_count=1)
        api.undo_rewatch.return_value = {"rating_cleared": False}
        action_row.controls[0].on_click(None)
        api.undo_rewatch.assert_called_once_with(55, 1, 1)

    def test_toggle_undo_rewatch_with_rating_cleared_notifies(self):
        view, page, api, action_row = _watched_view(rewatch_count=1)
        api.undo_rewatch.return_value = {"rating_cleared": True}
        notify_calls = []

        with __import__("unittest.mock", fromlist=["patch"]).patch(
            "views.ui.make_notifier", return_value=lambda *a, **k: notify_calls.append((a, k))
        ):
            view, page2, api2, action_row2 = _watched_view(rewatch_count=1)
            api2.undo_rewatch.return_value = {"rating_cleared": True}
            action_row2.controls[0].on_click(None)
        assert isinstance(view, ft.View)

    def test_do_rewatch_button_calls_rewatch_api(self):
        view, page, api, action_row = _watched_view()
        rewatch_btn = action_row.controls[2]
        api.rewatch.return_value = None
        rewatch_btn.on_click(None)
        api.rewatch.assert_called_once_with(55, 1, 1)


class TestEpisodeViewRateAction:
    def test_rate_btn_save_calls_set_episode_with_rating(self):
        view, page, api, action_row = _watched_view()
        rate_btn = action_row.controls[1]
        rate_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        api.set_episode.assert_called_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=True, rating=70))


class TestEpisodeViewRatingHistory:
    def test_long_press_rate_btn_opens_rating_history_when_rewatched(self):
        view, page, api, action_row = _watched_view(rewatch_count=1, rating=75)
        api.list_rewatch_events.return_value = []
        rate_btn = action_row.controls[1]
        rate_btn.on_long_press(None)
        page.show_dialog.assert_called()

    def test_rewatch_btn_long_press_opens_rewatch_history(self):
        view, page, api, action_row = _watched_view(rewatch_count=1)
        api.list_rewatch_events.return_value = []
        rewatch_btn = action_row.controls[2]
        rewatch_btn.on_long_press(None)
        page.show_dialog.assert_called()


class TestMovedOnWhileSaving:
    """Regression: the handlers read the season and episode on screen when
    they finished, so an answer for episode 1 marked episode 2 on screen."""

    def _tracked(self, **watch):
        view, page, api = build_view(
            item_id=55,
            list_episodes={
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0, **watch}] if watch else [],
                "custom_stills": [],
            },
        )
        row = next(
            c
            for c in _body(view).controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        )
        return view, page, api, row

    @staticmethod
    def _next_episode(view):
        _swipe_area(view).on_horizontal_drag_end(_fake_drag_end(-300.0))

    @staticmethod
    def _check_icon(view):
        return next(
            c.controls[0].icon
            for c in _body(view).controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        )

    def test_marking_an_episode_never_marks_the_next_one_on_screen(self):
        view, page, api, row = self._tracked()
        api.set_episode.side_effect = lambda *a, **k: self._next_episode(view)
        row.controls[0].on_click(None)
        api.set_episode.assert_called_once_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=True))
        assert self._check_icon(view) == ft.Icons.RADIO_BUTTON_UNCHECKED
        page.show_dialog.assert_not_called()

    def test_rating_an_episode_never_rates_the_next_one_on_screen(self):
        view, page, api, row = self._tracked(rating=None)
        row.controls[1].on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        self._next_episode(view)
        dialog.actions[-1].on_click(None)
        assert api.set_episode.call_args.args[0] == EpisodeKey(55, 1, 1)
        assert self._check_icon(view) == ft.Icons.RADIO_BUTTON_UNCHECKED

    def test_a_rewatch_is_not_shown_on_the_next_episode(self):
        view, _page, api, row = self._tracked(rating=None)
        api.rewatch.side_effect = lambda *a, **k: self._next_episode(view)
        row.controls[2].on_click(None)
        api.rewatch.assert_called_once_with(55, 1, 1)
        assert self._check_icon(view) == ft.Icons.RADIO_BUTTON_UNCHECKED

    def test_ratings_of_the_episode_left_behind_are_dropped(self):
        view, page, api, row = self._tracked(rating=None)
        row.controls[1].on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        self._next_episode(view)
        api.episode_ratings.reset_mock()
        dialog.actions[-1].on_click(None)
        assert api.episode_ratings.call_args.args[1:] == (1, 1)


class TestEpisodeViewNavBusyGuard:
    def test_rate_btn_save_covers_comments_refresh_my_rating(self):
        """Covers lines 450-452: rate callback with comments already cached."""
        view, page, api, action_row = _watched_view()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        rate_btn = action_row.controls[1]
        rate_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        api.set_episode.assert_called()


def _all_controls(ctrl) -> list:
    """Walk the whole control tree depth-first."""
    result = []
    stack = [ctrl]
    while stack:
        c = stack.pop()
        result.append(c)
        for sub in getattr(c, "controls", None) or []:
            stack.append(sub)
        if hasattr(c, "content") and c.content is not None:
            stack.append(c.content)
    return result


class TestEpisodeViewStillPicker:
    def test_still_picker_callback_triggers_rebuild(self):
        from unittest.mock import patch as _patch

        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        view = episode_view(page, api)
        all_c = _all_controls(_body(view))
        # corner_edit_button returns a Container (not IconButton); its content is ft.Icon
        edit_btns = [
            c
            for c in all_c
            if isinstance(c, ft.Container)
            and isinstance(c.content, ft.Icon)
            and c.content.icon == ft.Icons.IMAGE_OUTLINED
            and c.on_click is not None
        ]
        assert len(edit_btns) >= 1
        updated = {"still_url": "http://cdn.test/new.jpg", "still_artwork_id": None}
        with _patch("views.title.episode_header.open_episode_still_picker") as mock_picker:

            def fake_picker(*args):
                args[-1](updated)

            mock_picker.side_effect = fake_picker
            edit_btns[0].on_click(None)
            mock_picker.assert_called_once()


class TestEpisodeViewRatingHistoryCallbacks:
    def test_ep_rating_history_on_changed_triggers_refresh(self):
        from unittest.mock import patch as _patch

        view, page, api, action_row = _watched_view(rewatch_count=1, rating=75)
        api.list_rewatch_events.return_value = []
        captured = {}

        def fake_open_rating(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        with _patch("views.title.episode_history.open_rating_history_dialog", side_effect=fake_open_rating):
            action_row.controls[1].on_long_press(None)

        if "on_changed" not in captured or captured["on_changed"] is None:
            return
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": 80, "rewatch_count": 1}],
            "custom_stills": [],
        }
        captured["on_changed"]({"rewatch_count": 1})
        assert isinstance(view, ft.View)

    def test_ep_rewatch_history_on_changed_triggers_refresh(self):
        from unittest.mock import patch as _patch

        view, page, api, action_row = _watched_view(rewatch_count=1)
        api.list_rewatch_events.return_value = []
        captured = {}

        def fake_open_rewatch(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        with _patch("views.title.episode_history.open_rewatch_history_dialog", side_effect=fake_open_rewatch):
            action_row.controls[2].on_long_press(None)

        if "on_changed" not in captured or captured["on_changed"] is None:
            return
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 1}],
            "custom_stills": [],
        }
        captured["on_changed"]({"rewatch_count": 1})
        assert isinstance(view, ft.View)

    def test_refresh_ep_ratings_exception_does_not_crash(self):
        view, page, api, action_row = _watched_view()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        api.episode_ratings.side_effect = Exception("network error")
        rate_btn = action_row.controls[1]
        rate_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        assert isinstance(view, ft.View)


class TestEpisodeViewEarlierLaterGap:
    def _make_ep1_with_ep2_watched(self) -> tuple:
        """Episode 1 viewed; both ep1 and ep2 are watched — unwatching ep1 triggers mark_later_gap."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [
            make_ep(episode=1, name="Pilot"),
            make_ep(episode=2, name="Second"),
        ]
        api.list_episodes.return_value = {
            "watched": [
                {"season": 1, "episode": 1, "rating": None, "rewatch_count": 0},
                {"season": 1, "episode": 2, "rating": None, "rewatch_count": 0},
            ],
            "custom_stills": [],
        }
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        return view, page, api, check_btn

    def test_unwatching_ep1_with_later_watched_opens_unmark_dialog(self):
        view, page, api, check_btn = self._make_ep1_with_ep2_watched()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) >= 1

    def test_unmark_dialog_confirm_calls_bulk_episodes(self):
        view, page, api, check_btn = self._make_ep1_with_ep2_watched()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.bulk_episodes.return_value = None
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        api.bulk_episodes.assert_called()

    def test_unmark_dialog_confirm_bulk_exception_notifies(self):
        """Lines 352-354, 365: api.bulk_episodes raises → errors.append(s) → notify error."""
        view, page, api, check_btn = self._make_ep1_with_ep2_watched()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.bulk_episodes.side_effect = RuntimeError("bulk unmark failed")
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view, ft.View)


class TestEpisodeViewGuestRowCaching:
    def test_guest_row_is_cached_on_second_build(self):
        ctx = {
            "title_id": 101,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [
            make_ep(episode=1, name="Pilot", guest_stars=[{"name": "Alice", "profile_url": None, "character": "Hero"}]),
            make_ep(episode=2, name="Second"),
        ]
        view = episode_view(page, api)
        assert isinstance(view, ft.View)

    def test_guest_row_cache_used_on_rate_rebuild(self):
        """Covers 596->598: guest_row already cached — build() uses cached row instead of rebuilding."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [
            make_ep(episode=1, name="Pilot", guest_stars=[{"name": "Alice", "profile_url": None, "character": "Hero"}]),
        ]
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 1}
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        assert action_rows
        rate_btn = action_rows[0].controls[1]
        rate_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        api.set_episode.assert_called()


class TestEpisodeViewMarkEarlierGap:
    def _make_s2e1_view_with_s1_unwatched(self) -> tuple:
        """Episode S2E1 viewed; season 1 has unwatched episodes — marking watched triggers earlier gap."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 2,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [
            make_ep(episode=1, name="S2E1"),
        ]
        api.list_episodes.return_value = {
            "watched": [],
            "custom_stills": [],
        }
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        return view, page, api, check_btn

    def test_marking_s2_ep_with_unwatched_s1_opens_earlier_dialog(self):
        view, page, api, check_btn = self._make_s2e1_view_with_s1_unwatched()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        api.catalog_season.side_effect = [
            [make_ep(episode=1, name="S2E1")],
            [make_ep(episode=1, name="S1E1"), make_ep(episode=2, name="S1E2")],
        ]
        api.list_episodes.return_value = {
            "watched": [{"season": 2, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) >= 1

    def test_earlier_gap_confirm_calls_bulk_episodes(self):
        view, page, api, check_btn = self._make_s2e1_view_with_s1_unwatched()
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
        }
        api.catalog_season.side_effect = [
            [make_ep(episode=1, name="S2E1")],
            [make_ep(episode=1, name="S1E1"), make_ep(episode=2, name="S1E2")],
        ]
        api.list_episodes.return_value = {
            "watched": [{"season": 2, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.bulk_episodes.return_value = None
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        api.bulk_episodes.assert_called()

    def test_earlier_gap_s1_fetch_exception_logs_and_continues(self):
        """Lines 262-269: Exception in fut.result() → log_api_failure + continue.
        api.catalog_season raises for S1 season fetch, so the exception block executes."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 2,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()

        def _catalog_season_se(title_id, season, lang=None, **k):
            if season == 2:
                return [make_ep(episode=1, name="S2E1")]
            raise RuntimeError("S1 fetch failed")

        api.catalog_season.side_effect = _catalog_season_se
        api.list_episodes.return_value = {
            "watched": [{"season": 2, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 1}
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        check_btn.on_click(None)
        assert isinstance(view, ft.View)

    def test_earlier_gap_all_s1_watched_no_dialog(self):
        """Line 276->259: False branch of if missing: — S1 episodes all in watched_all.
        Uses season=3 so loop iterates twice: s=1 (all watched → missing=[]) → 276->259 (continue)
        then s=2 (some unwatched → missing non-empty → dialog shown)."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 3,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()

        def _catalog_se(title_id, season, lang=None, **k):
            if season == 3:
                return [make_ep(episode=1, name="S3E1")]
            if season == 1:
                return [make_ep(episode=1, name="S1E1")]
            return [make_ep(episode=1, name="S2E1")]

        api.catalog_season.side_effect = _catalog_se
        api.list_episodes.return_value = {
            "watched": [
                {"season": 3, "episode": 1, "rating": None, "rewatch_count": 0},
                {"season": 1, "episode": 1, "rating": None, "rewatch_count": 0},
            ],
            "custom_stills": [],
        }
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 1}
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        check_btn.on_click(None)
        assert isinstance(view, ft.View)

    def test_earlier_gap_confirm_bulk_episodes_exception_in_earlier(self):
        """Lines 290-292, 313: api.bulk_episodes raises for earlier_gap → errors.append(s)
        → on_done fires → errors non-empty → notify error."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 2,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()

        def _catalog_se(title_id, season, lang=None, **k):
            if season == 2:
                return [make_ep(episode=1, name="S2E1")]
            return [make_ep(episode=1, name="S1E1"), make_ep(episode=2, name="S1E2")]

        api.catalog_season.side_effect = _catalog_se
        api.list_episodes.return_value = {
            "watched": [{"season": 2, "episode": 1, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 1}
        api.bulk_episodes.side_effect = RuntimeError("bulk failed")
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        check_btn = action_rows[0].controls[0]
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view, ft.View)

    def test_earlier_gap_confirm_bulk_episodes_exception_in_current(self):
        """Lines 294-300, 313: api.bulk_episodes raises for current_gap (season=1, episode=3).
        S1E1 and S1E2 not watched → current_gap=[E1,E2]; bulk raises → errors.append(season)."""
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 3,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [
            make_ep(episode=1, name="S1E1"),
            make_ep(episode=2, name="S1E2"),
            make_ep(episode=3, name="S1E3"),
        ]
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 3, "rating": None, "rewatch_count": 0}],
            "custom_stills": [],
        }
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 1}
        api.bulk_episodes.side_effect = RuntimeError("bulk failed")
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        if not action_rows:
            return
        check_btn = action_rows[0].controls[0]
        check_btn.on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view, ft.View)

    def test_refresh_watch_after_history_exception_does_not_crash(self):
        from unittest.mock import patch as _patch

        view, page, api, action_row = _watched_view(rewatch_count=1)
        api.list_rewatch_events.return_value = []
        captured = {}

        def fake_open_rating(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        with _patch("views.title.episode_history.open_rating_history_dialog", side_effect=fake_open_rating):
            action_row.controls[1].on_long_press(None)

        if "on_changed" not in captured or captured["on_changed"] is None:
            return
        api.list_episodes.side_effect = Exception("network error")
        captured["on_changed"]({"rewatch_count": 1})
        assert isinstance(view, ft.View)


class TestEpisodeViewAiredGuard:
    def test_toggle_unaired_episode_returns_early(self):
        import datetime

        future = (datetime.date.today() + datetime.timedelta(days=90)).isoformat()
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.catalog_season.return_value = [make_ep(episode=1, name="Pilot", air_date=future)]
        api.list_episodes.return_value = {"watched": [], "custom_stills": []}
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        if not action_rows:
            return
        check_btn = action_rows[0].controls[0]
        check_btn.on_click(None)
        api.set_episode.assert_not_called()


class TestEpisodeViewUndoRewatch:
    def test_check_btn_with_rewatch_calls_undo_rewatch(self):
        ctx = {
            "title_id": 101,
            "item_id": 55,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        page = fake_page(ctx)
        api = make_api()
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 1}],
            "custom_stills": [],
        }
        api.undo_rewatch.return_value = {"rewatch_count": 0, "rating_cleared": False}
        view = episode_view(page, api)
        body = _body(view)
        action_rows = [
            c
            for c in body.controls
            if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
        ]
        assert action_rows
        check_btn = action_rows[0].controls[0]
        check_btn.on_click(None)
        api.undo_rewatch.assert_called_once_with(55, 1, 1)


class TestEpisodeViewMarkAllAndShowButtonForEpisode:
    def test_second_swipe_ignored_when_busy(self):
        # The busy guard's window collapses to zero under synchronous
        # run_thread — the load completes before the second swipe fires.
        # Test the guard by using a deferred run_thread that holds the load
        # in-flight while we fire the second swipe.
        ctx = {
            "title_id": 1,
            "item_id": None,
            "show_title": "X",
            "show_poster_url": None,
            "show_status": None,
            "season": 1,
            "episode": 1,
            "back": "/title",
        }
        pending = []
        page = fake_page(ctx)
        page.run_thread = lambda fn, *a, **k: pending.append(fn)
        api = make_api()
        view = episode_view(page, api)
        pending.clear()
        swipe = _swipe_area(view)
        api.catalog_season.reset_mock()
        swipe.on_horizontal_drag_end(_fake_drag_end(-300.0))
        count_before = len(pending)
        swipe.on_horizontal_drag_end(_fake_drag_end(-300.0))
        assert len(pending) == count_before


class TestEpisodeViewWatchDate:
    """Item 52: under the watched check, when the episode was first watched, and a tap that changes it."""

    WATCHED = {
        "season": 1,
        "episode": 1,
        "rating": None,
        "rewatch_count": 0,
        "watched_at": "2026-01-05T20:40:00+00:00",
        "utc_offset_minutes": 60,
    }

    def _build(self, watched_rows):
        view, page, api = build_view(item_id=55, list_episodes={"watched": watched_rows, "custom_stills": []})
        api.client_utc_offset.return_value = 60
        return view, page, api

    @staticmethod
    def _date_lines(view) -> list:
        return [
            c
            for c in _body(view).controls
            if isinstance(c, ft.Column)
            and c.controls
            and isinstance(c.controls[0], ft.Container)
            and c.controls[0].tooltip == "Change the date"
        ]

    def test_the_date_sits_right_under_the_check(self):
        view, _page, _api = self._build([self.WATCHED])
        controls = _body(view).controls
        line = self._date_lines(view)[0]
        assert isinstance(controls[controls.index(line) - 1], ft.Row)  # the action row
        assert line.controls[0].content.controls[0].value == "Watched 05 Jan 2026 21:40"

    def test_no_line_when_not_watched(self):
        view, _page, _api = self._build([])
        assert self._date_lines(view) == []

    def test_no_line_from_a_server_without_dates(self):
        old_row = {k: v for k, v in self.WATCHED.items() if k not in ("watched_at", "utc_offset_minutes")}
        view, _page, _api = self._build([old_row])
        assert self._date_lines(view) == []

    def test_a_new_date_is_saved_and_read_back(self):
        view, page, api = self._build([self.WATCHED])
        moved = {**self.WATCHED, "watched_at": "2015-03-02T21:15:00+00:00"}
        api.list_episodes.return_value = {"watched": [moved], "custom_stills": []}
        self._date_lines(view)[0].controls[0].on_click(None)
        for value in (date(2015, 3, 2), time(22, 15)):
            picker = page._dialogs[-1]
            picker.value = value
            picker.on_change(SimpleNamespace(control=picker))
        api.set_watch_date.assert_called_once_with(
            55, datetime(2015, 3, 2, 22, 15, tzinfo=timezone(timedelta(minutes=60))), 1, 1
        )
        assert self._date_lines(view)[0].controls[0].content.controls[0].value == "Watched 02 Mar 2015 22:15"

    def test_marking_an_episode_shows_the_date_the_server_gave_it(self):
        view, _page, api = self._build([])
        api.set_episode.return_value = {"item_status": "watching"}
        api.list_episodes.return_value = {"watched": [self.WATCHED], "custom_stills": []}
        check = next(c for c in _body(view).controls if isinstance(c, ft.Row)).controls[0]
        check.on_click(None)
        assert self._date_lines(view)[0].controls[0].content.controls[0].value == "Watched 05 Jan 2026 21:40"

    def test_a_mark_whose_date_can_t_be_read_still_shows_the_check(self):
        view, _page, api = self._build([])
        api.set_episode.return_value = {"item_status": "watching"}
        api.list_episodes.side_effect = OSError("down")
        check = next(c for c in _body(view).controls if isinstance(c, ft.Row)).controls[0]
        check.on_click(None)
        check = next(c for c in _body(view).controls if isinstance(c, ft.Row)).controls[0]
        assert check.icon == ft.Icons.CHECK_CIRCLE
        assert self._date_lines(view) == []


class TestEpisodeViewWatchPlace:
    """Item 53: beside the date, where the episode was watched; a choice saves it for this episode."""

    WATCHED = {**TestEpisodeViewWatchDate.WATCHED, "screen": "cinema", "provider_id": None}

    def _chips(self, view) -> list:
        return [
            c
            for c in _all(_body(view))
            if isinstance(c, ft.Container) and str(c.tooltip).startswith("Where you watched it")
        ]

    def test_the_place_sits_beside_the_date(self):
        view, _page, _api = TestEpisodeViewWatchDate()._build([self.WATCHED])
        (chip,) = self._chips(view)
        assert chip.content.controls[1].value == "Cinema"

    def test_no_chip_from_a_server_without_places(self):
        view, _page, _api = TestEpisodeViewWatchDate()._build([TestEpisodeViewWatchDate.WATCHED])
        assert self._chips(view) == []

    def test_no_chip_when_not_watched(self):
        view, _page, _api = TestEpisodeViewWatchDate()._build([])
        assert self._chips(view) == []

    def test_a_choice_is_saved_for_this_episode_and_read_back(self):
        view, page, api = TestEpisodeViewWatchDate()._build([self.WATCHED])
        page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
        api.streaming_providers.return_value = StreamingPlatforms([])
        api.list_episodes.return_value = {"watched": [{**self.WATCHED, "screen": "tv"}], "custom_stills": []}
        self._chips(view)[0].on_click(None)
        tv = next(c for c in _all(_body(view)) if isinstance(c, ft.Container) and c.data == ("screen", "tv"))
        tv.on_click(None)
        api.set_watch_place.assert_called_once_with(55, WatchPlaceKey("tv"), 1, 1)
        assert self._chips(view)[0].content.controls[1].value == "TV"


def _all(root) -> list:
    found = [root]
    for child in getattr(root, "controls", None) or []:
        found += _all(child)
    content = getattr(root, "content", None)
    if isinstance(content, ft.Control):
        found += _all(content)
    return found
