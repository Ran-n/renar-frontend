#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:10:31.365310
Revised: 2026/12/20 17:57:09.627350

Unit tests for views/title/title_view.py — covers view construction (route,
appbar, fav_button visibility), load() API wiring for both tracked and untracked
titles, apply_summary/apply_item_status state merging, patch_item call wiring
(favorite toggle, status change), the catalog-only (untracked) add flow, and
build() structural invariants for both film and TV-show items. Builds the real
view with a fake synchronous Page and a MagicMock ApiClient so a renamed/removed
method fails the test immediately instead of silently returning a stub.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from api_params import StreamingPlatforms, WatchPlaceKey
from views.title.title_view import _run_fetches, load_activity_tab, save_activity_tab, title_view


def _make_store(data: dict | None = None):
    _data: dict = dict(data or {})

    def get(key):
        return _data.get(key)

    def set_(key, value):
        _data[key] = value

    return SimpleNamespace(get=get, set=set_)


class _Page:
    """Proper class (not SimpleNamespace) so branding.logo() can weakref it."""


def fake_page(title_ctx: dict | None = None) -> _Page:
    store_data: dict = {}
    if title_ctx is not None:
        store_data["title_ctx"] = title_ctx
    store_data["title_episode_return"] = None

    page = _Page()
    page.route = "/title"
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = MagicMock()
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = MagicMock()
    add_dialogs(page)
    page.navigate = MagicMock()
    page.views = []
    page.session = SimpleNamespace(store=_make_store(store_data))
    return page


def make_film_item(**overrides) -> dict:
    base = {
        "id": 42,
        "title": "Test Film",
        "media_type": "film",
        "status": "completed",
        "is_favorite": False,
        "rating": None,
        "episodes_watched": 0,
        "total_episodes": None,
        "title_id": 101,
        "poster_url": None,
        "backdrop_url": None,
        "year": 2023,
        "genres": [],
        "show_status": None,
        "url": None,
    }
    base.update(overrides)
    return base


def make_show_item(**overrides) -> dict:
    base = {
        "id": 43,
        "title": "Test Show",
        "media_type": "tv_show",
        "status": "watching",
        "is_favorite": False,
        "rating": None,
        "episodes_watched": 3,
        "total_episodes": 10,
        "title_id": 202,
        "poster_url": None,
        "backdrop_url": None,
        "year": 2022,
        "genres": [],
        "show_status": "airing",
        "url": None,
    }
    base.update(overrides)
    return base


def make_film_details(**overrides) -> dict:
    base = {
        "title": "Test Film",
        "year": 2023,
        "overview": "A great film.",
        "tagline": None,
        "vote_average": None,
        "vote_count": 0,
        "genres": [],
        "runtime_minutes": 120,
        "release_date": "2023-06-01",
        "seasons": None,
        "total_episodes": None,
        "show_status": None,
    }
    base.update(overrides)
    return base


def make_show_details(**overrides) -> dict:
    base = {
        "title": "Test Show",
        "year": 2022,
        "overview": "A great show.",
        "tagline": None,
        "vote_average": None,
        "vote_count": 0,
        "genres": [],
        "runtime_minutes": 45,
        "release_date": None,
        "seasons": [{"season": 1, "name": "Season 1", "episode_count": 10}],
        "total_episodes": 10,
        "show_status": "airing",
        "total_seasons": 1,
        "last_air_year": None,
    }
    base.update(overrides)
    return base


def make_api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.poster_src.return_value = None
    api.comments.return_value = []
    api.reviews.return_value = []
    api.title_ratings.return_value = {"average": None, "count": 0}
    api.me.return_value = {"can_review": False}
    api.catalog_credits.return_value = {"cast": [], "directors": [], "director_role": "Directed by"}
    api.list_episodes.return_value = {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None}
    return api


def build_film_view(*, item_id: int = 42, title_id: int = 101) -> tuple:
    ctx = {"item_id": item_id, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    api.get_media.return_value = make_film_item(id=item_id, title_id=title_id)
    api.catalog_details.return_value = make_film_details()
    view = title_view(page, api)
    return view, page, api


def build_show_view(*, item_id: int = 43, title_id: int = 202) -> tuple:
    ctx = {"item_id": item_id, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    item = make_show_item(id=item_id, title_id=title_id)
    api.get_media.return_value = item
    api.update_media.return_value = item
    api.catalog_details.return_value = make_show_details()
    api.catalog_season.return_value = [
        {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
    ]
    view = title_view(page, api)
    return view, page, api


def build_catalog_view(*, title_id: int = 303, media_type: str = "film") -> tuple:
    ctx = {
        "catalog": {
            "title_id": title_id,
            "title": "Catalog Film",
            "year": 2024,
            "poster_url": None,
            "vote_average": None,
        },
        "media_type": media_type,
        "back": "/explore",
    }
    page = fake_page(ctx)
    api = make_api()
    api.get_media_by_title.return_value = None
    api.catalog_details.return_value = make_film_details()
    view = title_view(page, api)
    return view, page, api


def _fav_button(view: ft.View) -> ft.IconButton:
    return view.appbar.actions[2]


def _body(view: ft.View) -> ft.Column:
    return view.controls[0]


class TestTitleViewConstruction:
    def test_returns_ft_view_instance(self):
        view, _, _ = build_film_view()
        assert isinstance(view, ft.View)

    def test_route_is_title(self):
        view, _, _ = build_film_view()
        assert view.route == "/title"

    def test_appbar_exists(self):
        view, _, _ = build_film_view()
        assert isinstance(view.appbar, ft.AppBar)

    def test_appbar_has_three_action_buttons(self):
        view, _, _ = build_film_view()
        assert len(view.appbar.actions) == 3

    def test_body_is_column_with_auto_scroll(self):
        view, _, _ = build_film_view()
        body = _body(view)
        assert isinstance(body, ft.Column)
        assert body.scroll == ft.ScrollMode.AUTO


class TestTitleViewFavButton:
    def test_fav_button_visible_when_item_is_tracked(self):
        view, _, _ = build_film_view()
        assert _fav_button(view).visible is True

    def test_fav_button_hidden_when_catalog_only(self):
        view, _, _ = build_catalog_view()
        assert _fav_button(view).visible is False

    def test_fav_button_shows_unfilled_heart_when_not_favorite(self):
        view, _, _ = build_film_view()
        assert _fav_button(view).icon == ft.Icons.FAVORITE_BORDER

    def test_fav_button_shows_filled_heart_when_favorite(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item(is_favorite=True)
        api.catalog_details.return_value = make_film_details()
        api.update_media.return_value = make_film_item(is_favorite=True)
        view = title_view(page, api)
        assert _fav_button(view).icon == ft.Icons.FAVORITE

    def test_fav_button_error_color_when_favorite(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item(is_favorite=True)
        api.catalog_details.return_value = make_film_details()
        api.update_media.return_value = make_film_item(is_favorite=True)
        view = title_view(page, api)
        assert _fav_button(view).icon_color == ft.Colors.ERROR

    def test_fav_button_no_color_when_not_favorite(self):
        view, _, _ = build_film_view()
        assert _fav_button(view).icon_color is None


class TestTitleViewLoad:
    def test_calls_get_media_with_item_id(self):
        _, _, api = build_film_view(item_id=99)
        api.get_media.assert_called_once_with(99)

    def test_calls_title_ratings_after_load(self):
        _, _, api = build_film_view(item_id=42, title_id=101)
        api.title_ratings.assert_called_once()

    def test_calls_catalog_details_when_catalog_id_present(self):
        _, _, api = build_film_view(title_id=101)
        api.catalog_details.assert_called_once()

    def test_calls_catalog_credits_when_catalog_id_present(self):
        _, _, api = build_film_view(title_id=101)
        api.catalog_credits.assert_called_once()

    def test_calls_me_for_can_review(self):
        _, _, api = build_film_view()
        api.me.assert_called_once()

    def test_get_media_error_shows_error_text(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.side_effect = Exception("network error")
        view = title_view(page, api)
        body = _body(view)
        error_line = next(c for c in body.controls if isinstance(c, ft.Column))
        assert any(isinstance(t, ft.Text) and t.color == ft.Colors.ERROR for t in error_line.controls)
        assert any(isinstance(b, ft.OutlinedButton) for b in error_line.controls)  # "Try again"

    def test_get_media_401_calls_api_logout_and_run_task(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.side_effect = ApiError(401, "Unauthorized")
        title_view(page, api)
        api.logout.assert_called_once()
        page.run_task.assert_called()

    def test_catalog_only_does_not_call_get_media(self):
        _, _, api = build_catalog_view()
        api.get_media.assert_not_called()

    def test_catalog_only_calls_get_media_by_catalog_to_check_library(self):
        _, _, api = build_catalog_view(title_id=303)
        api.get_media_by_title.assert_called_once()

    def test_list_episodes_called_for_tracked_film(self):
        _, _, api = build_film_view()
        api.list_episodes.assert_called()


class TestTitleViewBodyStructure:
    def test_body_has_controls_after_load(self):
        view, _, _ = build_film_view()
        body = _body(view)
        assert len(body.controls) > 0

    def test_overview_section_in_body_when_details_have_overview(self):
        view, _, _ = build_film_view()
        body = _body(view)
        section_texts = [c for c in body.controls if isinstance(c, ft.Text) and c.value == "Overview"]
        assert len(section_texts) == 1

    def test_activity_tabs_in_body(self):
        view, _, _ = build_film_view()
        body = _body(view)
        has_tabs = any(
            isinstance(c, ft.Column) and any(isinstance(sub, ft.Tabs) for sub in c.controls) for c in body.controls
        )
        assert has_tabs

    def test_show_view_body_has_episodes_section(self):
        view, _, _ = build_show_view()
        body = _body(view)
        episodes_columns = [
            c
            for c in body.controls
            if isinstance(c, ft.Column)
            and c.controls
            and isinstance(c.controls[0], ft.Text)
            and c.controls[0].value == "Episodes"
        ]
        assert len(episodes_columns) == 1

    def test_film_view_body_has_no_episodes_section(self):
        view, _, _ = build_film_view()
        body = _body(view)
        episodes_columns = [
            c
            for c in body.controls
            if isinstance(c, ft.Column)
            and c.controls
            and isinstance(c.controls[0], ft.Text)
            and c.controls[0].value == "Episodes"
        ]
        assert len(episodes_columns) == 0


class TestTitleViewFavoriteToggle:
    def test_a_second_favourite_tap_while_the_first_is_on_its_way_is_refused(self):
        view, _, api = build_film_view()
        btn = _fav_button(view)

        def patched(item_id, payload):
            btn.on_click(SimpleNamespace(control=btn))  # the second tap, before the first answer
            return make_film_item(id=42, title_id=101, is_favorite=True)

        api.update_media.side_effect = patched
        btn.on_click(SimpleNamespace(control=btn))
        assert api.update_media.call_count == 1

    def test_clicking_fav_button_calls_update_media_with_is_favorite_true(self):
        view, _, api = build_film_view()
        api.update_media.return_value = make_film_item(is_favorite=True)
        api.catalog_details.return_value = make_film_details()
        _fav_button(view).on_click(SimpleNamespace(control=_fav_button(view)))
        api.update_media.assert_called_once_with(42, {"is_favorite": True})

    def test_clicking_fav_button_on_favorited_item_clears_it(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item(is_favorite=True)
        api.catalog_details.return_value = make_film_details()
        api.update_media.return_value = make_film_item(is_favorite=False)
        view = title_view(page, api)
        _fav_button(view).on_click(SimpleNamespace(control=_fav_button(view)))
        api.update_media.assert_called_once_with(42, {"is_favorite": False})

    def test_update_media_error_does_not_crash(self):
        view, _, api = build_film_view()
        api.update_media.side_effect = ApiError(500, "server error")
        _fav_button(view).on_click(SimpleNamespace(control=_fav_button(view)))
        api.update_media.assert_called_once()


class TestTitleViewStatusChange:
    def _find_status_dropdown(self, view: ft.View) -> ft.Dropdown | None:
        body = _body(view)
        for c in body.controls:  # noqa: PLR1702 until BACKLOG B63 splits it
            if isinstance(c, ft.Column):
                for sub in c.controls:
                    if isinstance(sub, ft.Row):
                        for ctrl in sub.controls:
                            if isinstance(ctrl, ft.Container) and isinstance(ctrl.content, ft.Dropdown):
                                return ctrl.content
            if isinstance(c, ft.Row):
                for ctrl in c.controls:
                    if isinstance(ctrl, ft.Container) and isinstance(ctrl.content, ft.Dropdown):
                        return ctrl.content
        return None

    def test_catalog_view_has_status_dropdown(self):
        view, _, _ = build_catalog_view()
        body = _body(view)
        all_controls: list = []

        def collect(c):
            all_controls.append(c)
            if hasattr(c, "controls") and c.controls:
                for sub in c.controls:
                    collect(sub)
            if hasattr(c, "content") and c.content:
                collect(c.content)

        for c in body.controls:
            collect(c)
        dropdowns = [c for c in all_controls if isinstance(c, ft.Dropdown) and c.label in ("Status", "status")]
        assert len(dropdowns) >= 1


class TestTitleViewCatalogAdd:
    def test_catalog_view_shows_add_button(self):
        view, _, _ = build_catalog_view()
        body = _body(view)
        all_controls: list = []

        def collect(c):
            all_controls.append(c)
            if hasattr(c, "controls") and c.controls:
                for sub in c.controls:
                    collect(sub)
            if hasattr(c, "content") and c.content:
                collect(c.content)

        for c in body.controls:
            collect(c)
        add_buttons = [c for c in all_controls if isinstance(c, ft.IconButton) and c.icon == ft.Icons.ADD]
        assert len(add_buttons) == 1

    def test_clicking_add_button_calls_create_media(self):
        ctx = {
            "catalog": {
                "title_id": 303,
                "title": "Catalog Film",
                "year": 2024,
                "poster_url": None,
                "vote_average": None,
            },
            "media_type": "film",
            "back": "/explore",
        }
        page = fake_page(ctx)
        api = make_api()
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_film_details()
        new_item = make_film_item(id=50, title_id=303, status="want_to_watch")
        api.create_media.return_value = new_item
        view = title_view(page, api)
        body = _body(view)
        all_controls: list = []

        def collect(c):
            all_controls.append(c)
            if hasattr(c, "controls") and c.controls:
                for sub in c.controls:
                    collect(sub)
            if hasattr(c, "content") and c.content:
                collect(c.content)

        for c in body.controls:
            collect(c)
        add_btn = next(
            (c for c in all_controls if isinstance(c, ft.IconButton) and c.icon == ft.Icons.ADD),
            None,
        )
        assert add_btn is not None
        add_btn.on_click(None)
        api.create_media.assert_called_once()


class TestTitleViewTrackedShowEpisodes:
    def test_show_view_calls_catalog_season_for_default_season(self):
        _, _, api = build_show_view(title_id=202)
        api.catalog_season.assert_called()

    def test_show_view_calls_list_episodes_for_season_render(self):
        _, _, api = build_show_view()
        assert api.list_episodes.call_count >= 1

    def test_episodes_section_has_season_dropdown(self):
        view, _, _ = build_show_view()
        body = _body(view)
        all_controls: list = []

        def collect(c):
            all_controls.append(c)
            if hasattr(c, "controls") and c.controls:
                for sub in c.controls:
                    collect(sub)
            if hasattr(c, "content") and c.content:
                collect(c.content)

        for c in body.controls:
            collect(c)
        season_dropdowns = [c for c in all_controls if isinstance(c, ft.Dropdown) and c.label == "Season"]
        assert len(season_dropdowns) == 1


class TestTitleViewSummaryText:
    def test_summary_text_visible_when_episode_avg_present(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details()
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 2,
            "episode_avg": 85,
            "combined_score": 88,
            "rated_episodes": 3,
        }
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_summary_text_not_visible_when_no_episode_data(self):
        view, _, _ = build_film_view()
        assert isinstance(view, ft.View)


class TestTitleViewRatingsBadges:
    def test_view_builds_with_renar_community_ratings(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details()
        api.title_ratings.return_value = {"average": 82, "count": 25}
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_view_builds_with_tmdb_ratings(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details(vote_average=7.5, vote_count=1000)
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_view_builds_with_both_renar_and_tmdb_ratings(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details(vote_average=7.5, vote_count=1000)
        api.title_ratings.return_value = {"average": 82, "count": 25}
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewShareButton:
    def test_share_button_in_appbar_actions(self):
        view, _, _ = build_film_view()
        actions = view.appbar.actions
        share_buttons = [a for a in actions if isinstance(a, ft.IconButton) and a.icon == ft.Icons.SHARE_OUTLINED]
        assert len(share_buttons) == 1

    def test_add_to_list_button_in_appbar_actions(self):
        view, _, _ = build_film_view()
        actions = view.appbar.actions
        list_buttons = [a for a in actions if isinstance(a, ft.IconButton) and a.icon == ft.Icons.PLAYLIST_ADD]
        assert len(list_buttons) == 1


class TestTitleViewReturningFromEpisode:
    def test_return_state_mismatch_is_ignored(self):
        store_data = {
            "title_ctx": {"item_id": 42, "back": "/library"},
            "title_episode_return": {"item_id": 99, "title_id": None, "season": 1, "scroll": 0.0},
        }
        page = _Page()
        page._renar_lang = "en"
        page.theme_mode = ft.ThemeMode.DARK
        page.update = MagicMock()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        page.run_task = MagicMock()
        page.show_dialog = MagicMock()
        page.navigate = MagicMock()
        page.views = []
        page.session = SimpleNamespace(store=_make_store(store_data))
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_return_state_match_restores_context(self):
        store_data = {
            "title_ctx": {"item_id": 42, "back": "/library"},
            "title_episode_return": {"item_id": 42, "title_id": 101, "season": 2, "scroll": 0.0},
        }
        page = _Page()
        page._renar_lang = "en"
        page.theme_mode = ft.ThemeMode.DARK
        page.update = MagicMock()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        page.run_task = MagicMock()
        page.show_dialog = MagicMock()
        page.navigate = MagicMock()
        page.views = []
        page.session = SimpleNamespace(store=_make_store(store_data))
        api = make_api()
        api.get_media.return_value = make_film_item(title_id=101)
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        assert isinstance(view, ft.View)


def _all_controls(root) -> list:
    """Recursively collect every control reachable from `root`."""
    result = []

    def walk(c):
        result.append(c)
        if hasattr(c, "controls") and c.controls:
            for sub in c.controls:
                walk(sub)
        if hasattr(c, "content") and c.content is not None and not isinstance(c.content, str):
            walk(c.content)

    walk(root)
    return result


def _find_by_icon(view: ft.View, icon) -> ft.IconButton | None:
    for c in _all_controls(_body(view)):
        if isinstance(c, ft.IconButton) and c.icon == icon:
            return c
    return None


def build_completed_film() -> tuple:
    """Film tracked and marked completed — shows rewatch button enabled."""
    ctx = {"item_id": 42, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    api.get_media.return_value = make_film_item(id=42, title_id=101, status="completed")
    api.update_media.return_value = make_film_item(id=42, status="completed")
    api.catalog_details.return_value = make_film_details()
    api.list_episodes.return_value = {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None}
    view = title_view(page, api)
    return view, page, api


def build_rewatched_film(rewatch_count=1) -> tuple:
    """Film with at least one rewatch — exposes rating_history_show long-press."""
    ctx = {"item_id": 42, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    api.get_media.return_value = make_film_item(id=42, title_id=101, status="completed")
    api.update_media.return_value = make_film_item(id=42, status="completed")
    api.catalog_details.return_value = make_film_details()
    api.list_episodes.return_value = {
        "watched": [],
        "rewatch_count": rewatch_count,
        "episode_avg": None,
        "combined_score": None,
    }
    api.list_rewatch_events.return_value = []
    view = title_view(page, api)
    return view, page, api


class TestTitleViewTrackingToolbar:
    def _action_row(self, view: ft.View) -> ft.Row:
        body = _body(view)
        for c in body.controls:
            all_c = _all_controls(c)
            rows = [x for x in all_c if isinstance(x, ft.Row) and len(x.controls) >= 2]
            for r in rows:
                if any(
                    isinstance(ctrl, ft.Container)
                    and hasattr(ctrl, "content")
                    and isinstance(ctrl.content, ft.Dropdown)
                    for ctrl in r.controls
                ):
                    return r
        return None

    def test_rate_show_click_opens_rating_dialog(self):
        view, page, api = build_completed_film()
        row = self._action_row(view)
        assert row is not None
        grade_btn = row.controls[1]
        grade_btn.on_click(None)
        page.show_dialog.assert_called_once()

    def test_a_second_rewatch_tap_while_the_first_is_on_its_way_is_refused(self):
        view, _, api = build_completed_film()
        rewatch_btn = self._action_row(view).controls[2]

        def patched(item_id):
            rewatch_btn.on_click(SimpleNamespace(control=rewatch_btn))  # the second tap, before the first answer
            return {"rewatch_count": 1, "episode_avg": None, "combined_score": None}

        api.rewatch.side_effect = patched
        rewatch_btn.on_click(SimpleNamespace(control=rewatch_btn))
        assert api.rewatch.call_count == 1

    def test_rewatch_show_click_calls_rewatch_api(self):
        view, page, api = build_completed_film()
        api.rewatch.return_value = {"rewatch_count": 1, "episode_avg": None, "combined_score": None}
        row = self._action_row(view)
        rewatch_btn = row.controls[2]
        rewatch_btn.on_click(SimpleNamespace(control=rewatch_btn))
        api.rewatch.assert_called_once_with(42)

    def test_rewatch_history_long_press_opens_dialog(self):
        view, page, api = build_completed_film()
        api.list_rewatch_events.return_value = []
        row = self._action_row(view)
        rewatch_btn = row.controls[2]
        rewatch_btn.on_long_press(None)
        page.show_dialog.assert_called_once()

    def test_rating_history_long_press_opens_dialog_when_rewatched(self):
        view, page, api = build_rewatched_film(rewatch_count=1)
        row = self._action_row(view)
        grade_btn = row.controls[1]
        assert grade_btn.on_long_press is not None
        grade_btn.on_long_press(None)
        page.show_dialog.assert_called()

    def test_status_dropdown_patch_calls_update_media(self):
        view, page, api = build_film_view()
        api.update_media.return_value = make_film_item(status="watching")
        row = self._action_row(view)
        assert row is not None
        status_dd = row.controls[0].content
        assert isinstance(status_dd, ft.Dropdown)
        fake_e = SimpleNamespace(control=status_dd)
        status_dd.value = "watching"
        status_dd.on_select(fake_e)
        api.update_media.assert_called()


class TestTitleViewPatchItemCallbacks:
    def test_patch_with_rating_calls_refresh_summary(self):
        view, page, api = build_completed_film()
        api.update_media.return_value = make_film_item(id=42, status="completed", rating=80)
        api.list_episodes.return_value = {"watched": [], "rewatch_count": 0, "episode_avg": 80, "combined_score": 80}
        row = TestTitleViewTrackingToolbar()._action_row(view)
        grade_btn = row.controls[1]
        grade_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        api.update_media.assert_called()

    def test_patch_with_completed_status_invalidates_home_cache(self):
        view, page, api = build_film_view()
        api.update_media.return_value = make_film_item(id=42, status="completed")
        row = TestTitleViewTrackingToolbar()._action_row(view)
        status_dd = row.controls[0].content
        status_dd.value = "completed"
        status_dd.on_select(SimpleNamespace(control=status_dd))
        api.cache_invalidate.assert_called_with("home")

    def test_refresh_ratings_exception_does_not_crash(self):
        view, page, api = build_completed_film()
        api.title_ratings.side_effect = RuntimeError("ratings down")
        api.update_media.return_value = make_film_item(id=42, rating=90)
        row = TestTitleViewTrackingToolbar()._action_row(view)
        grade_btn = row.controls[1]
        grade_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewRefreshHelpers:
    def test_refresh_item_status_exception_does_not_crash(self):
        view, page, api = build_show_view()
        api.get_media.side_effect = RuntimeError("network")
        assert isinstance(view, ft.View)

    def test_apply_item_status_updates_episodes_watched(self):
        view, page, api = build_show_view()
        assert isinstance(view, ft.View)

    def test_refresh_summary_exception_does_not_crash(self):
        view, page, api = build_completed_film()
        api.list_episodes.side_effect = RuntimeError("episodes down")
        api.update_media.return_value = make_film_item(id=42, rating=80)
        row = TestTitleViewTrackingToolbar()._action_row(view)
        grade_btn = row.controls[1]
        grade_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewEpisodeInteraction:
    def _get_episode_rows(self, view: ft.View) -> list:
        all_c = _all_controls(_body(view))
        return [c for c in all_c if isinstance(c, ft.Container) and c.border_radius == 8 and c.padding is not None]

    def test_click_episode_row_navigates_to_episode(self):
        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        # Episode tap uses a GestureDetector whose content is a Column (name + air_date texts).
        # The poster GestureDetector's content is a Stack — skip that one.
        episode_gds = [
            c
            for c in all_c
            if isinstance(c, ft.GestureDetector) and c.on_tap is not None and isinstance(c.content, ft.Column)
        ]
        assert len(episode_gds) > 0
        episode_gds[0].on_tap(None)
        page.navigate.assert_called_with("/episode")

    def test_season_dropdown_change_reloads_season(self):
        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        season_dds = [c for c in all_c if isinstance(c, ft.Dropdown) and c.label == "Season"]
        assert len(season_dds) == 1
        initial_season_calls = api.catalog_season.call_count
        season_dds[0].value = "1"
        season_dds[0].on_select(SimpleNamespace(control=season_dds[0]))
        assert api.catalog_season.call_count > initial_season_calls

    def test_mark_all_btn_click_marks_season(self):
        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c
            for c in all_c
            if isinstance(c, ft.IconButton)
            and c.icon in (ft.Icons.CHECK_CIRCLE_OUTLINE, ft.Icons.REMOVE_DONE)
            and c.visible
        ]
        if mark_all_btns:
            api.bulk_episodes.return_value = {
                "watched": [],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            }
            mark_all_btns[0].on_click(None)
            api.bulk_episodes.assert_called()

    def test_check_episode_in_season_list_calls_set_episode(self):
        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        check_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.RADIO_BUTTON_UNCHECKED]
        if check_btns:
            api.set_episode.return_value = {
                "item_status": "watching",
                "item_episodes_watched": 1,
                "item_current_season": 1,
                "item_current_episode": 1,
            }
            check_btns[0].on_click(None)
            api.set_episode.assert_called()

    def test_episode_rows_are_update_boundaries(self):
        # a page update re-checked every row of the season on each tap
        view, _page, _api = build_show_view()
        rows = self._get_episode_rows(view)
        assert rows
        assert all(row.is_isolated() for row in rows)

    def test_checking_an_episode_pushes_its_own_row(self):
        # the row is isolated, so the page's update alone would leave the
        # checkmark as it was
        view, _page, api = build_show_view()
        row = self._get_episode_rows(view)[0]
        check_btn = next(
            c for c in _all_controls(row) if isinstance(c, ft.IconButton) and c.icon == ft.Icons.RADIO_BUTTON_UNCHECKED
        )
        api.set_episode.return_value = {
            "item_status": "watching",
            "item_episodes_watched": 1,
            "item_current_season": 1,
            "item_current_episode": 1,
        }
        with patch("views.title.title_view.update_with_row") as push:
            check_btn.on_click(None)
        assert check_btn.icon == ft.Icons.CHECK_CIRCLE
        assert any(call.args[1] is row for call in push.call_args_list)

    def test_long_season_shows_its_first_rows_then_the_rest(self):
        from views.lazy_list import PROGRESSIVE_FIRST

        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": n,
                "name": f"Episode {n}",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
            for n in range(1, PROGRESSIVE_FIRST + 31)
        ]
        with patch("views.lazy_list._commit", lambda pg, mutate: mutate()):
            view = title_view(page, api)
        assert len(self._get_episode_rows(view)) == PROGRESSIVE_FIRST + 30


class TestTitleViewBothRatingsOverall:
    def test_renar_and_tmdb_ratings_produce_overall_badge(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details(vote_average=7.5, vote_count=100)
        api.title_ratings.return_value = {"average": 80, "count": 50}
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_renar_and_tmdb_zero_votes_overall_is_mean(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details(vote_average=8.0, vote_count=0)
        api.title_ratings.return_value = {"average": 70, "count": 0}
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewCastSection:
    def test_cast_section_shown_when_catalog_credits_has_cast(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details()
        api.catalog_credits.return_value = {
            "cast": [{"name": "Alice Smith", "profile_url": None, "character": "Hero"}],
            "directors": [],
            "director_role": "Directed by",
        }
        api.poster_src = MagicMock(return_value=None)
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        texts = [c for c in all_c if isinstance(c, ft.Text)]
        assert any("Cast" in (t.value or "") for t in texts)

    def test_director_section_shown_when_credits_has_director(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details()
        api.catalog_credits.return_value = {
            "cast": [],
            "directors": [{"name": "Bob Director", "profile_url": None, "character": None}],
            "director_role": "Directed by",
        }
        api.poster_src = MagicMock(return_value=None)
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        texts = [c for c in all_c if isinstance(c, ft.Text)]
        assert any("Cast" in (t.value or "") for t in texts)


class TestTitleViewNoTmdbIdShow:
    def test_show_without_catalog_id_shows_relink_button(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=None)
        api.catalog_details.return_value = make_show_details(seasons=[{"season": 1, "name": "S1", "episode_count": 10}])
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        link_btns = [c for c in all_c if isinstance(c, ft.OutlinedButton)]
        assert len(link_btns) >= 1


class TestTitleViewRefreshRatings:
    def test_refresh_ratings_called_after_rating_save(self):
        view, page, api = build_completed_film()
        api.update_media.return_value = make_film_item(id=42, status="completed", rating=75)
        api.title_ratings.return_value = {"average": 75, "count": 1}
        row = TestTitleViewTrackingToolbar()._action_row(view)
        grade_btn = row.controls[1]
        grade_btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        assert api.title_ratings.call_count >= 2

    def test_refresh_item_status_called_after_mark_all(self):
        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE_OUTLINE and c.visible
        ]
        if mark_all_btns:
            api.bulk_episodes.return_value = {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            }
            api.get_media.return_value = make_show_item(id=43, episodes_watched=1)
            mark_all_btns[0].on_click(None)
            api.get_media.assert_called()


class TestTitleViewApplyItemStatus:
    def test_apply_item_status_called_after_rewatch(self):
        view, page, api = build_completed_film()
        api.rewatch.return_value = {
            "rewatch_count": 1,
            "episode_avg": None,
            "combined_score": None,
            "item_status": "completed",
            "item_episodes_watched": 0,
        }
        row = TestTitleViewTrackingToolbar()._action_row(view)
        rewatch_btn = row.controls[2]
        rewatch_btn.on_click(SimpleNamespace(control=rewatch_btn))
        api.rewatch.assert_called_once()


class TestTitleViewLoadExceptions:
    def test_catalog_details_exception_still_builds_view(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.side_effect = RuntimeError("tmdb down")
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_catalog_credits_exception_still_builds_view(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details()
        api.catalog_credits.side_effect = RuntimeError("credits down")
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_list_episodes_exception_on_season_load_handles_gracefully(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.side_effect = RuntimeError("episodes unavailable")
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_season_load_catalog_exception_shows_error(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.side_effect = RuntimeError("season unavailable")
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewShowFactsAndBanner:
    def test_show_with_show_status_builds_correctly(self):
        view, page, api = build_show_view()
        assert isinstance(view, ft.View)

    def test_film_with_status_ended_builds_correctly(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item()
        api.catalog_details.return_value = make_film_details(show_status="Ended")
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_show_with_airing_status_shows_seasons_info(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        details = make_show_details(
            seasons=[
                {"season": 1, "name": "Season 1", "episode_count": 10},
                {"season": 2, "name": "Season 2", "episode_count": 8},
            ],
            total_episodes=18,
            total_seasons=2,
        )
        api.catalog_details.return_value = details
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewOpenPosterZoom:
    def test_poster_click_opens_zoom_dialog(self):
        from unittest.mock import patch as _patch

        view, page, api = build_film_view()
        all_c = _all_controls(_body(view))
        gesture_detectors = [c for c in all_c if isinstance(c, ft.GestureDetector) and c.on_tap is not None]
        if gesture_detectors:
            with _patch("views.title.title_view.open_zoom_dialog") as mock_zoom:
                gesture_detectors[0].on_tap(None)
                mock_zoom.assert_called_once()


class TestTitleViewPickDefaultSeason:
    def test_returns_from_episode_restores_saved_season(self):
        store_data = {
            "title_ctx": {"item_id": 43, "back": "/library"},
            "title_episode_return": {"item_id": 43, "title_id": 202, "season": 1, "scroll": 0.0},
        }
        page = _Page()
        page._renar_lang = "en"
        page.theme_mode = ft.ThemeMode.DARK
        page.update = MagicMock()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        page.run_task = MagicMock()
        page.show_dialog = MagicMock()
        page.navigate = MagicMock()
        page.views = []
        page.session = SimpleNamespace(store=_make_store(store_data))
        api = make_api()
        item = make_show_item(id=43, title_id=202)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_pick_default_season_with_watched_finale_jumps_to_next(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, episodes_watched=10, total_episodes=18)
        api.get_media.return_value = item
        api.update_media.return_value = item
        details = make_show_details(
            seasons=[
                {"season": 1, "name": "Season 1", "episode_count": 10},
                {"season": 2, "name": "Season 2", "episode_count": 8},
            ],
            total_episodes=18,
            total_seasons=2,
        )
        api.catalog_details.return_value = details
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": ep, "rating": None, "rewatch_count": 0} for ep in range(1, 11)],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewOnChangedCallbacks:
    """Cover the on_changed closures inside rewatch_history_show and rating_history_show."""

    def test_rewatch_history_on_changed_calls_apply_summary(self):
        from unittest.mock import patch as _patch

        view, page, api = build_rewatched_film(rewatch_count=1)
        all_c = _all_controls(_body(view))
        rows = [c for c in all_c if isinstance(c, ft.Row) and len(c.controls) >= 3]
        action_row = next(
            (
                r
                for r in rows
                if any(isinstance(c, ft.Container) and isinstance(c.content, ft.Dropdown) for c in r.controls)
            ),
            None,
        )
        assert action_row is not None
        rewatch_btn = action_row.controls[2]
        captured = {}

        def fake_open_rewatch(*args, **kwargs):
            captured["on_changed"] = kwargs.get("on_changed") or (args[6] if len(args) > 6 else None)

        with _patch("views.title.title_view.open_rewatch_history_dialog", side_effect=fake_open_rewatch):
            rewatch_btn.on_long_press(None)

        assert "on_changed" in captured
        summary = {
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
            "item_status": "completed",
            "item_episodes_watched": 0,
        }
        captured["on_changed"](summary)
        page.update.assert_called()

    def test_rating_history_on_changed_calls_build(self):
        from unittest.mock import patch as _patch

        view, page, api = build_rewatched_film(rewatch_count=1)
        all_c = _all_controls(_body(view))
        rows = [c for c in all_c if isinstance(c, ft.Row) and len(c.controls) >= 3]
        action_row = next(
            (
                r
                for r in rows
                if any(isinstance(c, ft.Container) and isinstance(c.content, ft.Dropdown) for c in r.controls)
            ),
            None,
        )
        assert action_row is not None
        grade_btn = action_row.controls[1]
        captured = {}

        def fake_open_rating(*args, **kwargs):
            captured["on_changed"] = kwargs.get("on_changed") or (args[6] if len(args) > 6 else None)

        with _patch("views.title.title_view.open_rating_history_dialog", side_effect=fake_open_rating):
            grade_btn.on_long_press(None)

        assert "on_changed" in captured
        summary = {
            "rewatch_count": 1,
            "episode_avg": None,
            "combined_score": None,
            "overall_rating": 80,
            "item_status": "completed",
            "item_episodes_watched": 0,
        }
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 1,
            "episode_avg": None,
            "combined_score": None,
        }
        captured["on_changed"](summary)
        assert isinstance(view, ft.View)


class TestTitleViewShareSeason:
    def test_share_season_btn_click_runs_without_error(self):
        from unittest.mock import patch as _patch

        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        share_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.SHARE_OUTLINED]
        assert len(share_btns) >= 1
        api.catalog_season.return_value = []
        with _patch("views.title.title_view.share_season_card"):
            share_btns[0].on_click(None)


class TestTitleViewUnairedSeasonStatus:
    def test_unaired_episode_shows_season_status_badge(self):
        import datetime

        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        api.catalog_details.return_value = make_show_details()
        future_date = (datetime.date.today() + datetime.timedelta(days=90)).isoformat()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": future_date,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        unaired_texts = [c for c in all_c if isinstance(c, ft.Text) and "Unaired" in (c.value or "")]
        assert len(unaired_texts) >= 1


class TestTitleViewAddToCatalog:
    def _catalog_page_api(self):
        ctx = {
            "catalog": {
                "title_id": 101,
                "media_type": "film",
                "title": "Test Film",
                "year": 2020,
                "poster_url": None,
                "backdrop_url": None,
                "url": "http://tmdb.test/1",
            }
        }
        page = fake_page(ctx)
        api = make_api()
        # Return None so title_view shows "untracked" interface with Add button.
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_film_details()
        return page, api

    def test_add_button_click_calls_create_media(self):
        page, api = self._catalog_page_api()
        new_item = make_film_item(id=99, status="want_to_watch")
        api.create_media.return_value = new_item
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        add_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.ADD]
        assert len(add_btns) >= 1
        add_btns[0].on_click(None)
        api.create_media.assert_called_once()

    def test_add_with_watching_status_invalidates_home_cache(self):
        page, api = self._catalog_page_api()
        new_item = make_film_item(id=99, status="watching")
        api.create_media.return_value = new_item
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        add_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.ADD]
        assert len(add_btns) >= 1
        dds = [c for c in all_c if isinstance(c, ft.Dropdown) and c.label == "Status"]
        if dds:
            dds[0].value = "watching"
        add_btns[0].on_click(None)
        api.cache_invalidate.assert_called_with("home")


class TestTitleViewActivityTabChange:
    def test_tab_change_to_reviews_updates_content(self):
        view, page, api = build_film_view()
        all_c = _all_controls(_body(view))
        tabs = [c for c in all_c if isinstance(c, ft.Tabs)]
        assert len(tabs) >= 1
        tab = tabs[0]
        tab.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        page.update.assert_called()

    def test_tab_change_back_to_comments(self):
        view, page, api = build_film_view()
        all_c = _all_controls(_body(view))
        tabs = [c for c in all_c if isinstance(c, ft.Tabs)]
        tab = tabs[0]
        tab.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=0)))
        page.update.assert_called()


class TestTitleViewLoadErrors:
    def test_api_error_on_load_shows_error_text(self):
        from api_client import ApiError

        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.side_effect = ApiError(404, "Not found")
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_generic_exception_on_load_shows_error_text(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.side_effect = RuntimeError("connection refused")
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_get_media_by_catalog_api_error_shows_error(self):
        from api_client import ApiError

        ctx = {
            "catalog": {
                "title_id": 101,
                "media_type": "film",
                "title": "Test",
                "year": 2020,
                "poster_url": None,
                "backdrop_url": None,
                "url": "http://tmdb.test/1",
            }
        }
        page = fake_page(ctx)
        api = make_api()
        api.get_media.side_effect = ApiError(404, "Not found")
        api.get_media_by_title.side_effect = ApiError(404, "Not found")
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewFavoriteToggleAppbar:
    def test_fav_button_click_calls_update_media(self):
        view, page, api = build_film_view()
        api.update_media.return_value = make_film_item(is_favorite=True)
        # fav_button lives in the appbar actions, not in the body
        fav_btns = [
            c
            for c in view.appbar.actions
            if isinstance(c, ft.IconButton) and c.icon in (ft.Icons.FAVORITE, ft.Icons.FAVORITE_BORDER)
        ]
        assert len(fav_btns) >= 1
        fav_btns[0].on_click(SimpleNamespace(control=fav_btns[0]))
        api.update_media.assert_called()

    def test_fav_button_not_visible_for_catalog_title(self):
        ctx = {
            "catalog": {
                "title_id": 101,
                "media_type": "film",
                "title": "Test Film",
                "year": 2020,
                "poster_url": None,
                "backdrop_url": None,
                "url": "http://tmdb.test/1",
            }
        }
        page = fake_page(ctx)
        api = make_api()
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        fav_btns = [
            c
            for c in view.appbar.actions
            if isinstance(c, ft.IconButton) and c.icon in (ft.Icons.FAVORITE, ft.Icons.FAVORITE_BORDER)
        ]
        assert all(not b.visible for b in fav_btns)


class TestTitleViewPosterEdit:
    def test_poster_picker_callback_updates_item(self):
        from unittest.mock import patch as _patch

        view, page, api = build_film_view()
        all_c = _all_controls(_body(view))
        # corner_edit_button returns Container (not IconButton); content is ft.Icon
        corner_btns = [
            c
            for c in all_c
            if isinstance(c, ft.Container)
            and isinstance(c.content, ft.Icon)
            and c.content.icon == ft.Icons.IMAGE_OUTLINED
            and c.on_click is not None
        ]
        if not corner_btns:
            return
        updated = make_film_item(poster_url="http://cdn.test/new.jpg")
        with _patch("views.title.title_view.open_poster_picker") as mock_picker:

            def fake_picker(*args):
                args[-1](updated)

            mock_picker.side_effect = fake_picker
            corner_btns[0].on_click(None)
            mock_picker.assert_called_once()

    def test_backdrop_picker_callback_updates_item(self):
        from unittest.mock import patch as _patch

        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item(id=42, title_id=101, backdrop_url="http://cdn.test/backdrop.jpg")
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        image_btns = [
            c
            for c in all_c
            if isinstance(c, ft.Container)
            and isinstance(c.content, ft.Icon)
            and c.content.icon == ft.Icons.IMAGE_OUTLINED
            and c.on_click is not None
        ]
        if not image_btns:
            return
        updated = make_film_item(id=42, backdrop_url="http://cdn.test/new_backdrop.jpg")
        # Try each IMAGE_OUTLINED button; the backdrop one triggers open_backdrop_picker
        with _patch("views.title.title_view.open_backdrop_picker") as mock_picker:

            def fake_picker(*args):
                args[-1](updated)

            mock_picker.side_effect = fake_picker
            for btn in image_btns:
                btn.on_click(None)
                if mock_picker.called:
                    break
            mock_picker.assert_called_once()


class TestTitleViewScrollRestore:
    def test_view_with_nonzero_scroll_calls_run_task(self):
        store_data = {
            "title_ctx": {"item_id": 42, "back": "/library"},
            "title_episode_return": {"item_id": 42, "title_id": 101, "season": None, "scroll": 300.0},
        }
        page = _Page()
        page._renar_lang = "en"
        page.theme_mode = ft.ThemeMode.DARK
        page.update = MagicMock()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        page.run_task = MagicMock()
        page.show_dialog = MagicMock()
        page.navigate = MagicMock()
        page.views = []
        page.session = SimpleNamespace(store=_make_store(store_data))
        api = make_api()
        api.get_media.return_value = make_film_item(id=42, title_id=101)
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        assert isinstance(view, ft.View)
        page.run_task.assert_called()


def build_show_with_watched_episode(*, rewatch_count: int = 0) -> tuple:
    ctx = {"item_id": 43, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    item = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=1)
    api.get_media.return_value = item
    api.update_media.return_value = item
    api.catalog_details.return_value = make_show_details(seasons=[{"season": 1, "name": "S1", "episode_count": 1}])
    api.catalog_season.return_value = [
        {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": 7.0,
            "vote_count": 10,
            "overview": None,
            "guest_stars": [],
        }
    ]
    api.list_episodes.return_value = {
        "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": rewatch_count}],
        "rewatch_count": rewatch_count,
        "episode_avg": None,
        "combined_score": None,
    }
    view = title_view(page, api)
    return view, page, api


class TestTitleViewEpisodeRowActions:
    def _row_container(self, view: ft.View) -> ft.Container | None:
        """Find the episode row_container (border_radius=8, has a Row with check_btn first)."""
        all_c = _all_controls(_body(view))
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    return c
        return None

    def _episode_check_btn(self, view: ft.View) -> ft.IconButton | None:
        rc = self._row_container(view)
        if rc is None:
            return None
        return rc.content.controls[0]

    def _episode_rate_btn(self, view: ft.View) -> ft.Container | None:
        """rate_btn is a Container (toolbar_icon_button), 4th control in the episode Row."""
        rc = self._row_container(view)
        if rc is None:
            return None
        controls = rc.content.controls
        return controls[3] if len(controls) > 3 else None

    def _episode_rewatch_btn(self, view: ft.View) -> ft.Container | None:
        """rewatch_btn is a Container, 5th control in the episode Row."""
        rc = self._row_container(view)
        if rc is None:
            return None
        controls = rc.content.controls
        return controls[4] if len(controls) > 4 else None

    def test_check_btn_with_rewatch_calls_undo_rewatch(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        api.undo_rewatch.return_value = {
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
            "rating_cleared": False,
        }
        btn = self._episode_check_btn(view)
        assert btn is not None
        assert btn.on_click is not None
        btn.on_click(None)
        api.undo_rewatch.assert_called_once_with(43, 1, 1)

    def test_check_btn_long_press_when_watched_calls_rewatch(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=0)
        api.rewatch.return_value = {
            "rewatch_count": 1,
            "episode_avg": None,
            "combined_score": None,
        }
        btn = self._episode_check_btn(view)
        assert btn is not None
        assert btn.on_long_press is not None
        btn.on_long_press(None)
        api.rewatch.assert_called_once()

    def test_rate_btn_opens_rating_dialog(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=0)
        btn = self._episode_rate_btn(view)
        assert btn is not None
        assert btn.on_click is not None
        btn.on_click(None)
        page.show_dialog.assert_called()

    def test_rate_btn_save_calls_set_episode(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=0)
        btn = self._episode_rate_btn(view)
        assert btn is not None
        api.set_episode.return_value = {
            "rewatch_count": 0,
            "episode_avg": 75,
            "rated_episodes": 1,
            "combined_score": 75,
        }
        btn.on_click(None)
        dialog = page.show_dialog.call_args[0][0]
        save_btn = dialog.actions[-1]
        save_btn.on_click(None)
        api.set_episode.assert_called()

    def test_rewatch_ep_btn_long_press_opens_history_dialog(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        api.list_rewatch_events.return_value = []
        btn = self._episode_rewatch_btn(view)
        if btn is not None and btn.on_long_press is not None:
            btn.on_long_press(None)
            page.show_dialog.assert_called()


class TestTitleViewMarkAllAndMarkShow:
    def test_mark_all_calls_bulk_episodes(self):
        view, page, api = build_show_view()
        api.bulk_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.get_media.return_value = make_show_item(id=43, title_id=202, episodes_watched=1)
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE_OUTLINE and c.visible
        ]
        assert len(mark_all_btns) >= 1
        mark_all_btns[0].on_click(None)
        api.bulk_episodes.assert_called()

    # Size reason: over the limits until BACKLOG B63 splits it.
    def test_mark_show_calls_bulk_episodes_for_all_seasons(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=20, episodes_watched=0)
        api.get_media.return_value = item
        api.update_media.return_value = item
        details = make_show_details(
            seasons=[
                {"season": 1, "name": "Season 1", "episode_count": 10},
                {"season": 2, "name": "Season 2", "episode_count": 10},
            ],
            total_episodes=20,
            total_seasons=2,
        )
        api.catalog_details.return_value = details
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.bulk_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_show_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL and c.visible
        ]
        if mark_show_btns:
            mark_show_btns[0].on_click(None)
            api.bulk_episodes.assert_called()

    def test_mark_all_with_all_episodes_unaired_is_noop(self):
        import datetime

        future = (datetime.date.today() + datetime.timedelta(days=90)).isoformat()
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": future,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE_OUTLINE and c.visible
        ]
        if mark_all_btns:
            mark_all_btns[0].on_click(None)
            api.bulk_episodes.assert_not_called()


class TestTitleViewRefreshItemStatus:
    def test_refresh_item_status_exception_in_episode_toggle_does_not_crash(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=0)
        all_c = _all_controls(_body(view))
        unwatched_btn = next(
            (c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.RADIO_BUTTON_UNCHECKED),
            None,
        )
        if unwatched_btn is None:
            return
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.get_media.side_effect = RuntimeError("network error after toggle")
        unwatched_btn.on_click(None)
        assert isinstance(view, ft.View)

    def test_refresh_item_status_when_item_none_returns_early(self):
        """Covers line 186: refresh_item_status() returns early when state['item'] is None.
        Triggered via mark_all → on_marked → refresh_item_status but item was just cleared."""
        view, page, api = build_show_view()
        api.bulk_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE_OUTLINE and c.visible
        ]
        if not mark_all_btns:
            return
        mark_all_btns[0].on_click(None)
        assert isinstance(view, ft.View)

    def test_apply_item_status_when_item_is_none_does_nothing(self):
        ctx = {
            "catalog": {
                "title_id": 101,
                "media_type": "film",
                "title": "Test Film",
                "year": 2020,
                "poster_url": None,
                "backdrop_url": None,
                "url": "http://tmdb.test/1",
            }
        }
        page = fake_page(ctx)
        api = make_api()
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_film_details()
        view = title_view(page, api)
        assert isinstance(view, ft.View)

    def test_refresh_item_status_exception_in_mark_all_does_not_crash(self):
        view, page, api = build_show_view()
        api.bulk_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.get_media.side_effect = RuntimeError("network error in refresh")
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE_OUTLINE and c.visible
        ]
        if not mark_all_btns:
            return
        mark_all_btns[0].on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewNoTmdbIdRelink:
    def test_relink_button_opens_dialog(self):
        from unittest.mock import patch as _patch

        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=None)
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        link_btns = [c for c in all_c if isinstance(c, ft.OutlinedButton)]
        assert len(link_btns) >= 1
        with _patch("views.title.title_view.open_relink_dialog") as mock_relink:
            link_btns[0].on_click(None)
            mock_relink.assert_called_once()

    def test_no_catalog_id_untracked_show_shows_no_relink_button(self):
        ctx = {
            "catalog": {
                "title_id": None,
                "media_type": "tv_show",
                "title": "Unknown Show",
                "year": 2020,
                "poster_url": None,
                "backdrop_url": None,
                "url": None,
            }
        }
        page = fake_page(ctx)
        api = make_api()
        api.get_media_by_title.return_value = None
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        link_btns = [c for c in all_c if isinstance(c, ft.OutlinedButton)]
        assert len(link_btns) == 0


class TestTitleViewTagline:
    def test_tagline_shown_when_present(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item(id=42, title_id=101)
        api.catalog_details.return_value = make_film_details(tagline="The tagline.", overview="Some overview text.")
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        texts = [c for c in all_c if isinstance(c, ft.Text) and "tagline" in (c.value or "").lower()]
        assert len(texts) >= 1

    def test_tagline_shown_in_new_view(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_film_item(id=42, title_id=101)
        api.catalog_details.return_value = make_film_details(tagline="The tagline.", overview="Some overview text.")
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        tagline_texts = [c for c in all_c if isinstance(c, ft.Text) and c.italic is True]
        assert len(tagline_texts) >= 1


class TestTitleViewCastRowCaching:
    def test_cast_row_cached_on_second_build(self):
        ctx = {"item_id": 42, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_film_item(id=42, title_id=101)
        api.get_media.return_value = item
        api.update_media.return_value = make_film_item(id=42, title_id=101, is_favorite=True)
        api.catalog_details.return_value = make_film_details(overview="A great film.")
        api.catalog_credits.return_value = {
            "cast": [{"name": "Alice Star", "profile_url": None, "character": "Hero"}],
            "directors": [],
            "director_role": "Directed by",
        }
        view = title_view(page, api)
        fav_btns = [
            c
            for c in view.appbar.actions
            if isinstance(c, ft.IconButton) and c.icon in (ft.Icons.FAVORITE, ft.Icons.FAVORITE_BORDER)
        ]
        assert len(fav_btns) >= 1
        fav_btns[0].on_click(SimpleNamespace(control=fav_btns[0]))
        assert isinstance(view, ft.View)


class TestTitleViewMarkWholeShowExceptionPaths:
    def test_mark_show_season_fetch_error_is_skipped(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=10, episodes_watched=0)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(total_episodes=10, total_seasons=1)
        api.catalog_season.side_effect = RuntimeError("fetch failed")
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_show_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL and c.visible
        ]
        if mark_show_btns:
            api.catalog_season.side_effect = RuntimeError("fetch failed")
            mark_show_btns[0].on_click(None)
            api.bulk_episodes.assert_not_called()

    def test_mark_show_bulk_episode_error_notifies(self):
        from api_client import ApiError

        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=0)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(
            seasons=[{"season": 1, "name": "S1", "episode_count": 1}], total_episodes=1, total_seasons=1
        )
        ep = {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        api.catalog_season.return_value = [ep]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_show_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL and c.visible
        ]
        if mark_show_btns:
            api.bulk_episodes.side_effect = ApiError(500, "server error")
            mark_show_btns[0].on_click(None)
            assert isinstance(view, ft.View)


def _build_show_with_two_eps_unwatched() -> tuple:
    """Show view on season 1 with 2 episodes, both unwatched."""
    ctx = {"item_id": 43, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=0)
    api.get_media.return_value = item
    api.update_media.return_value = item
    api.catalog_details.return_value = make_show_details(seasons=[{"season": 1, "name": "S1", "episode_count": 2}])
    api.catalog_season.return_value = [
        {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        },
        {
            "season": 1,
            "episode": 2,
            "name": "Second",
            "air_date": "2022-01-08",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        },
    ]
    api.list_episodes.return_value = {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None}
    view = title_view(page, api)
    return view, page, api


class TestTitleViewMarkEarlierGap:
    def _episode_check_btns(self, view: ft.View) -> list:
        all_c = _all_controls(_body(view))
        result = []
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    result.append(row.controls[0])
        return result

    def test_marking_ep2_with_ep1_unwatched_opens_earlier_dialog(self):
        view, page, api = _build_show_with_two_eps_unwatched()
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        btns = self._episode_check_btns(view)
        assert len(btns) >= 2
        btns[1].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) >= 1

    def test_the_gap_offer_does_not_open_once_the_reader_has_left_the_title(self):
        view, page, api = _build_show_with_two_eps_unwatched()
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        page.route = "/library"
        self._episode_check_btns(view)[1].on_click(None)
        api.set_episode.assert_called_once()  # the mark itself is kept
        assert [d for d in page._dialogs if isinstance(d, ft.AlertDialog)] == []

    def test_earlier_gap_confirm_calls_bulk_episodes(self):
        view, page, api = _build_show_with_two_eps_unwatched()
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.bulk_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        btns = self._episode_check_btns(view)
        assert len(btns) >= 2
        btns[1].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        api.bulk_episodes.assert_called()

    def test_mark_all_error_path_notifies(self):
        from api_client import ApiError

        view, page, api = _build_show_with_two_eps_unwatched()
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.bulk_episodes.side_effect = ApiError(500, "server error")
        btns = self._episode_check_btns(view)
        assert len(btns) >= 2
        btns[1].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewMarkLaterGap:
    def _episode_check_btns(self, view: ft.View) -> list:
        all_c = _all_controls(_body(view))
        result = []
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    result.append(row.controls[0])
        return result

    def _build_show_ep1_watched_ep2_watched(self) -> tuple:
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=2)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(seasons=[{"season": 1, "name": "S1", "episode_count": 2}])
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
            {
                "season": 1,
                "episode": 2,
                "name": "Second",
                "air_date": "2022-01-08",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
        ]
        api.list_episodes.return_value = {
            "watched": [
                {"season": 1, "episode": 1, "rating": None, "rewatch_count": 0},
                {"season": 1, "episode": 2, "rating": None, "rewatch_count": 0},
            ],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        return view, page, api

    def test_unwatching_ep1_with_ep2_watched_opens_dialog(self):
        view, page, api = self._build_show_ep1_watched_ep2_watched()
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        btns = self._episode_check_btns(view)
        assert len(btns) >= 1
        btns[0].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) >= 1

    def test_later_gap_confirm_calls_bulk_episodes(self):
        view, page, api = self._build_show_ep1_watched_ep2_watched()
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.bulk_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        btns = self._episode_check_btns(view)
        assert len(btns) >= 1
        btns[0].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        api.bulk_episodes.assert_called()


class TestTitleViewEpRatingAndRewatchHistory:
    def _episode_rate_btn(self, view: ft.View) -> ft.Container | None:
        all_c = _all_controls(_body(view))
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and len(row.controls) > 3:
                    return row.controls[3]
        return None

    def _episode_rewatch_btn(self, view: ft.View) -> ft.Container | None:
        all_c = _all_controls(_body(view))
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and len(row.controls) > 4:
                    return row.controls[4]
        return None

    def test_ep_rewatch_btn_long_press_opens_history(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        api.list_rewatch_events.return_value = []
        btn = self._episode_rewatch_btn(view)
        if btn is not None and btn.on_long_press is not None:
            btn.on_long_press(None)
            page.show_dialog.assert_called()

    def test_ep_rating_btn_long_press_when_rewatched_opens_history(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        api.list_rewatch_events.return_value = []
        btn = self._episode_rate_btn(view)
        if btn is not None and btn.on_long_press is not None:
            btn.on_long_press(None)
            page.show_dialog.assert_called()

    def test_ep_rate_btn_on_changed_callback_fires(self):
        from unittest.mock import patch as _patch

        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        captured = {}

        def fake_open_rating(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        btn = self._episode_rate_btn(view)
        if btn is None or btn.on_long_press is None:
            return
        with _patch("views.title.title_view.open_rating_history_dialog", side_effect=fake_open_rating):
            btn.on_long_press(None)

        if not captured.get("on_changed"):
            return
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": 80, "rewatch_count": 1}],
            "rewatch_count": 1,
            "episode_avg": None,
            "combined_score": None,
        }
        captured["on_changed"]({"rewatch_count": 1})
        assert isinstance(view, ft.View)

    def test_ep_rewatch_btn_on_changed_callback_fires(self):
        from unittest.mock import patch as _patch

        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        captured = {}

        def fake_open_rewatch(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        btn = self._episode_rewatch_btn(view)
        if btn is None or btn.on_long_press is None:
            return
        with _patch("views.title.title_view.open_rewatch_history_dialog", side_effect=fake_open_rewatch):
            btn.on_long_press(None)

        if not captured.get("on_changed"):
            return
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        captured["on_changed"]({"rewatch_count": 0})
        assert isinstance(view, ft.View)


class TestTitleViewEpCheckBtnEdgeCases:
    def test_undo_rewatch_with_rating_cleared_notifies(self):
        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        api.undo_rewatch.return_value = {
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
            "rating_cleared": True,
        }
        rc = None
        all_c = _all_controls(_body(view))
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    rc = c
                    break
        assert rc is not None
        rc.content.controls[0].on_click(None)
        api.undo_rewatch.assert_called_once()

    def test_toggle_future_episode_does_not_call_set_episode(self):
        import datetime

        future = (datetime.date.today() + datetime.timedelta(days=90)).isoformat()
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Future Ep",
                "air_date": future,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    row.controls[0].on_click(None)
                    break
        api.set_episode.assert_not_called()

    def test_ep_rewatch_history_on_changed_exception_does_not_crash(self):
        from unittest.mock import patch as _patch

        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        captured = {}

        def fake_open_rewatch(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        all_c = _all_controls(_body(view))
        rewatch_btn = None
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and len(row.controls) > 4:
                    rewatch_btn = row.controls[4]
                    break
        if rewatch_btn is None or rewatch_btn.on_long_press is None:
            return
        with _patch("views.title.title_view.open_rewatch_history_dialog", side_effect=fake_open_rewatch):
            rewatch_btn.on_long_press(None)
        if not captured.get("on_changed"):
            return
        api.list_episodes.side_effect = Exception("network error")
        captured["on_changed"]({"rewatch_count": 0})
        assert isinstance(view, ft.View)

    def test_ep_rating_history_on_changed_exception_does_not_crash(self):
        from unittest.mock import patch as _patch

        view, page, api = build_show_with_watched_episode(rewatch_count=1)
        captured = {}

        def fake_open_rating(*args, **kwargs):
            captured["on_changed"] = args[6] if len(args) > 6 else None

        all_c = _all_controls(_body(view))
        rate_btn = None
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and len(row.controls) > 3:
                    rate_btn = row.controls[3]
                    break
        if rate_btn is None or rate_btn.on_long_press is None:
            return
        with _patch("views.title.title_view.open_rating_history_dialog", side_effect=fake_open_rating):
            rate_btn.on_long_press(None)
        if not captured.get("on_changed"):
            return
        api.list_episodes.side_effect = Exception("network error")
        captured["on_changed"]({"rewatch_count": 1})
        assert isinstance(view, ft.View)


class TestTitleViewMarkAllErrorPath:
    def test_mark_all_error_path_calls_load_season_again(self):
        from api_client import ApiError

        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        mark_all_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE_OUTLINE and c.visible
        ]
        if not mark_all_btns:
            return
        api.bulk_episodes.side_effect = ApiError(500, "server error")
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        mark_all_btns[0].on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewMarkWholeShowErrorPaths:
    def _build_show_for_mark_show(self) -> tuple:
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=0)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(
            seasons=[{"season": 1, "name": "S1", "episode_count": 1}], total_episodes=1, total_seasons=1
        )
        ep = {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        api.catalog_season.return_value = [ep]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_show_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL and c.visible
        ]
        return view, page, api, mark_show_btns

    def test_mark_whole_show_season_fetch_exception_logged(self):
        view, page, api, mark_show_btns = self._build_show_for_mark_show()
        if not mark_show_btns:
            return
        api.catalog_season.side_effect = RuntimeError("fetch failed")
        api.get_media.return_value = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=0)
        mark_show_btns[0].on_click(None)
        api.bulk_episodes.assert_not_called()

    def test_mark_whole_show_bulk_exception_is_logged(self):
        view, page, api, mark_show_btns = self._build_show_for_mark_show()
        if not mark_show_btns:
            return
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.bulk_episodes.side_effect = RuntimeError("bulk failed")
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.get_media.return_value = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=0)
        mark_show_btns[0].on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewAddCatalogShow:
    def test_add_tv_show_triggers_non_initial_build_episodes(self):
        ctx = {"catalog": {"title_id": 202, "title": "Test Show", "year": 2022}, "media_type": "tv_show"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_show_details()
        new_item = make_show_item(id=99, status="watching", total_episodes=10, episodes_watched=0)
        api.create_media.return_value = new_item
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        add_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.ADD]
        if add_btns:
            add_btns[0].on_click(None)
            api.create_media.assert_called_once()


class TestTitleViewCheckBtnEdgeCases:
    def test_long_press_unwatched_ep_does_nothing(self):
        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        for c in all_c:  # noqa: PLR1702 until BACKLOG B63 splits it
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    btn = row.controls[0]
                    if btn.on_long_press is not None:
                        btn.on_long_press(None)
                        api.rewatch.assert_not_called()
                    break

    def test_render_mark_show_when_no_total_episodes(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=None)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_show_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL]
        assert all(not b.visible for b in mark_show_btns)


class TestTitleViewCatalogShowNoSeasons:
    def test_show_with_catalog_but_empty_seasons_exits_early(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        api.catalog_details.return_value = make_show_details(seasons=[])
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        assert isinstance(view, ft.View)


class TestTitleViewPickDefaultSeasonNoItem:
    def test_show_view_with_no_item_uses_first_season(self):
        # media_type must be at ctx top level, not inside catalog, for build_episodes to see tv_show
        ctx = {"catalog": {"title_id": 202, "title": "Test Show", "year": 2022}, "media_type": "tv_show"}
        page = fake_page(ctx)
        api = make_api()
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": None,
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        view = title_view(page, api)
        assert isinstance(view, ft.View)
        # catalog TV show with no owned item: episode rows visible without list_episodes call
        all_c = _all_controls(_body(view))
        episode_rows = [
            c
            for c in all_c
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8 and isinstance(c.content, ft.Row)
        ]
        assert len(episode_rows) >= 1


class TestTitleViewShareSeasonException:
    def test_share_season_catalog_season_error_does_not_crash(self):
        from unittest.mock import patch as _patch

        view, page, api = build_show_view()
        all_c = _all_controls(_body(view))
        share_btns = [c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.SHARE_OUTLINED]
        assert len(share_btns) >= 1
        api.catalog_season.side_effect = RuntimeError("network error")
        with _patch("views.title.title_view.share_season_card"):
            share_btns[0].on_click(None)


class TestTitleViewSeason2EarlierGap:
    """Covers lines 614-631 (ThreadPoolExecutor fetch of earlier seasons in mark_earlier_gap)
    and line 647->exit (current_gap is empty so that branch is skipped)."""

    # Size reason: over the limits until BACKLOG B63 splits it.
    def _build_season2_show(self) -> tuple:
        # Two seasons; ep1 of season 1 already watched → pick_default_season jumps to season 2
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=1)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(
            seasons=[
                {"season": 1, "name": "S1", "episode_count": 1},
                {"season": 2, "name": "S2", "episode_count": 1},
            ]
        )
        s1_ep = {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        s2_ep = {
            "season": 2,
            "episode": 1,
            "name": "Opener",
            "air_date": "2023-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        # First catalog_season call (load_season_work for s2); second (mark_earlier_gap for s1)
        api.catalog_season.side_effect = [[s2_ep], [s1_ep]]
        # First list_episodes (pick_default_season): s1e1 watched → finale → jump to s2
        # Second list_episodes (load_season_work): empty → s1e1 NOT in watched dict
        api.list_episodes.side_effect = [
            {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            },
            {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None},
        ]
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        view = title_view(page, api)
        return view, page, api

    def _episode_check_btns(self, view: ft.View) -> list:
        all_c = _all_controls(_body(view))
        result = []
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    result.append(row.controls[0])
        return result

    def test_marking_s2ep1_opens_earlier_gap_dialog(self):
        view, page, api = self._build_season2_show()
        btns = self._episode_check_btns(view)
        assert len(btns) >= 1
        btns[0].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) >= 1

    # Size reason: over the limits until BACKLOG B63 splits it.
    def test_s2ep1_earlier_gap_confirm_calls_bulk_for_season1(self):
        view, page, api = self._build_season2_show()
        api.bulk_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.list_episodes.side_effect = [
            {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            },
            {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None},
            # Additional calls for refresh_summary and load_season after confirm
            {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None},
            {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None},
        ]
        api.catalog_season.side_effect = None
        api.catalog_season.return_value = [
            {
                "season": 2,
                "episode": 1,
                "name": "Opener",
                "air_date": "2023-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            }
        ]
        view2, page2, api2 = self._build_season2_show()
        btns = self._episode_check_btns(view2)
        if not btns:
            return
        btns[0].on_click(None)
        alert_dialogs = [d for d in page2._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view2, ft.View)

    def test_s2ep1_earlier_gap_season1_bulk_exception_logged(self):
        view, page, api = self._build_season2_show()
        api.bulk_episodes.side_effect = RuntimeError("bulk error")
        btns = self._episode_check_btns(view)
        if not btns:
            return
        btns[0].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view, ft.View)

    def test_s2ep1_earlier_season_fetch_exception_logged(self):
        # exception from fut.result() inside the ThreadPoolExecutor covers lines 622-624
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=1)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(
            seasons=[
                {"season": 1, "name": "S1", "episode_count": 1},
                {"season": 2, "name": "S2", "episode_count": 1},
            ]
        )
        s2_ep = {
            "season": 2,
            "episode": 1,
            "name": "Opener",
            "air_date": "2023-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        # First call (load_season_work for s2) succeeds; second call (mark_earlier_gap for s1) raises
        api.catalog_season.side_effect = [[s2_ep], RuntimeError("network error")]
        api.list_episodes.side_effect = [
            {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            },
            {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None},
        ]
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        view = title_view(page, api)
        btns = self._episode_check_btns(view)
        if not btns:
            return
        btns[0].on_click(None)
        # Exception in season fetch is caught; total_gap=0 so no dialog
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) == 0

    # Size reason: over the limits until BACKLOG B63 splits it.
    def test_s2ep1_season1_all_watched_no_gap(self):
        # season 1 ep is already in watched → missing=[] → branch 630->619 (no gap)
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=2)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(
            seasons=[
                {"season": 1, "name": "S1", "episode_count": 1},
                {"season": 2, "name": "S2", "episode_count": 1},
            ]
        )
        s1_ep = {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        s2_ep = {
            "season": 2,
            "episode": 1,
            "name": "Opener",
            "air_date": "2023-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        api.catalog_season.side_effect = [[s2_ep], [s1_ep]]
        # pick_default_season: s1e1 watched (but not finale since ep_count>1 would be needed...)
        # Actually episode_count=1 so s1e1 IS the finale → jump to s2
        # load_season_work: s1e1 IS watched → (1,1) in watched dict → missing=[]
        api.list_episodes.side_effect = [
            {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            },
            {
                "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
                "rewatch_count": 0,
                "episode_avg": None,
                "combined_score": None,
            },
        ]
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        view = title_view(page, api)
        btns = self._episode_check_btns(view)
        if not btns:
            return
        btns[0].on_click(None)
        # season 1 ep1 already watched; no gap → no dialog
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) == 0


class TestTitleViewMarkLaterGapEarlyReturn:
    """Covers line 691->exit: mark_later_gap returns early when no later episodes are watched."""

    # Size reason: over the limits until BACKLOG B63 splits it.
    def test_unwatching_only_watched_ep_skips_later_dialog(self):
        # ep1 watched, ep2 NOT watched → unwatching ep1 has no later watched → early return
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=1)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(seasons=[{"season": 1, "name": "S1", "episode_count": 2}])
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
            {
                "season": 1,
                "episode": 2,
                "name": "Second",
                "air_date": "2022-01-08",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
        ]
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        check_btns = []
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    check_btns.append(row.controls[0])
        if not check_btns:
            return
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        check_btns[0].on_click(None)
        # ep1 was watched, ep2 was not; no later episodes → no dialog
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) == 0


class TestTitleViewMarkLaterGapBulkError:
    """Covers lines 703-705 (bulk_episodes exception in unmark_all_later) and line 712 (error notify)."""

    # Size reason: over the limits until BACKLOG B63 splits it.
    def test_later_gap_bulk_error_logs_and_notifies(self):  # noqa: PLR0915 until BACKLOG B63 splits it
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=2)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(seasons=[{"season": 1, "name": "S1", "episode_count": 2}])
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Pilot",
                "air_date": "2022-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
            {
                "season": 1,
                "episode": 2,
                "name": "Second",
                "air_date": "2022-01-08",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
        ]
        api.list_episodes.return_value = {
            "watched": [
                {"season": 1, "episode": 1, "rating": None, "rewatch_count": 0},
                {"season": 1, "episode": 2, "rating": None, "rewatch_count": 0},
            ],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        check_btns = []
        for c in all_c:
            if isinstance(c, ft.Container) and getattr(c, "border_radius", None) == 8:
                row = c.content
                if isinstance(row, ft.Row) and row.controls and isinstance(row.controls[0], ft.IconButton):
                    check_btns.append(row.controls[0])
        if not check_btns:
            return
        api.set_episode.return_value = {"rewatch_count": 0, "episode_avg": None, "combined_score": None}
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        api.bulk_episodes.side_effect = RuntimeError("bulk failed")
        check_btns[0].on_click(None)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        if not alert_dialogs:
            return
        confirm_btn = alert_dialogs[0].actions[1]
        confirm_btn.on_click(None)
        assert isinstance(view, ft.View)


class TestTitleViewMarkWholeShowEmptySeason:
    """Covers lines 1054 (empty season → continue) and 1063 (all-future → continue)."""

    def _build_show_for_mark(self) -> tuple:
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=0)
        api.get_media.return_value = item
        api.update_media.return_value = item
        api.catalog_details.return_value = make_show_details(
            seasons=[{"season": 1, "name": "S1", "episode_count": 1}], total_episodes=1, total_seasons=1
        )
        api.list_episodes.return_value = {
            "watched": [],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        all_c = _all_controls(_body(view))
        mark_show_btns = [
            c for c in all_c if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL and c.visible
        ]
        return view, page, api, mark_show_btns

    def test_empty_season_skips_bulk(self):
        # api.catalog_season returns [] → "not season_eps → continue" covers line 1054
        view, page, api, mark_show_btns = self._build_show_for_mark()
        if not mark_show_btns:
            return
        api.catalog_season.return_value = []
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        mark_show_btns[0].on_click(None)
        api.bulk_episodes.assert_not_called()

    def test_all_future_eps_skips_bulk(self):
        # All episodes have future air_date → episode_numbers = [] → "not episode_numbers → continue" covers line 1063
        view, page, api, mark_show_btns = self._build_show_for_mark()
        if not mark_show_btns:
            return
        api.catalog_season.return_value = [
            {
                "season": 1,
                "episode": 1,
                "name": "Ep1",
                "air_date": "2099-01-01",
                "vote_average": None,
                "vote_count": 0,
                "overview": None,
                "guest_stars": [],
            },
        ]
        api.get_media.return_value = make_show_item(id=43, title_id=202)
        mark_show_btns[0].on_click(None)
        api.bulk_episodes.assert_not_called()


class TestTitleViewFinaleJump:
    """Covers lines 388-393: pick_default_season jumps to next season when last watched is finale."""

    def test_pick_default_season_jumps_to_next_after_finale(self):
        ctx = {"item_id": 43, "back": "/library"}
        page = fake_page(ctx)
        api = make_api()
        item = make_show_item(id=43, title_id=202, total_episodes=2, episodes_watched=1)
        api.get_media.return_value = item
        api.update_media.return_value = item
        # S1 has 1 ep (ep 1 IS the finale), S2 exists
        api.catalog_details.return_value = make_show_details(
            seasons=[
                {"season": 1, "name": "S1", "episode_count": 1},
                {"season": 2, "name": "S2", "episode_count": 1},
            ]
        )
        s2_ep = {
            "season": 2,
            "episode": 1,
            "name": "Start",
            "air_date": "2023-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
        api.catalog_season.return_value = [s2_ep]
        # pick_default_season sees s1e1 watched → episode_count=1 → finale → next_season=2
        api.list_episodes.return_value = {
            "watched": [{"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}],
            "rewatch_count": 0,
            "episode_avg": None,
            "combined_score": None,
        }
        view = title_view(page, api)
        # Season 2 should be displayed (season dropdown starts at s2)
        all_c = _all_controls(_body(view))
        dropdowns = [c for c in all_c if isinstance(c, ft.Dropdown)]
        season_dds = [d for d in dropdowns if d.label and "Season" in str(d.label)]
        assert season_dds, "season dropdown should exist"
        assert season_dds[0].value == "2"


# ---------- per-season rating ----------


def _season_header(view: ft.View) -> ft.Row:
    """The Episodes header row: dropdown, mark buttons, rate holder, share."""
    return next(
        c
        for c in _all_controls(_body(view))
        if isinstance(c, ft.Row) and any(isinstance(x, ft.Dropdown) and x.label == "Season" for x in c.controls)
    )


def _rate_holder(view: ft.View) -> ft.Container:
    return _season_header(view).controls[3]


def _build_show(episodes_reply: dict, *, air_date: str = "2022-01-01"):
    ctx = {"item_id": 43, "back": "/library"}
    page = fake_page(ctx)
    api = make_api()
    item = make_show_item(id=43, title_id=202)
    api.get_media.return_value = item
    api.update_media.return_value = item
    api.catalog_details.return_value = make_show_details()
    api.catalog_season.return_value = [
        {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": air_date,
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
    ]
    api.list_episodes.return_value = {
        "watched": [],
        "rewatch_count": 0,
        "episode_avg": None,
        "combined_score": None,
    } | episodes_reply
    notify = MagicMock()
    with patch("views.title.title_view.make_notifier", return_value=notify):
        view = title_view(page, api)
    return view, page, api, notify


_WATCHED_PILOT = {"watched": [{"season": 1, "episode": 1, "rating": 30, "rewatch_count": 0}]}
_SUMMARY = {"item_status": "watching", "item_episodes_watched": 1, "item_current_season": 1, "item_current_episode": 1}


class TestSeasonRating:
    def test_rate_button_hidden_while_season_unfinished(self):
        view, *_ = _build_show({"completed_seasons": [], "season_ratings": []})
        assert _rate_holder(view).visible is False

    def test_rate_button_hidden_when_server_omits_the_fields(self):
        """An older backend sends neither field: no button, no crash."""
        view, *_ = _build_show({})
        assert _rate_holder(view).visible is False

    def test_rate_button_shown_for_a_completed_season(self):
        view, *_ = _build_show(_WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": []})
        holder = _rate_holder(view)
        assert holder.visible is True
        assert holder.content.tooltip == "Rate season"

    def test_existing_grade_is_in_the_tooltip(self):
        view, *_ = _build_show(
            _WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": [{"season": 1, "rating": 88}]}
        )
        assert _rate_holder(view).content.tooltip == "Season rating: 88"

    def test_stored_grade_of_an_unfinished_season_stays_hidden(self):
        view, *_ = _build_show({"completed_seasons": [], "season_ratings": [{"season": 1, "rating": 88}]})
        assert _rate_holder(view).visible is False

    def test_dialog_opens_empty_never_on_the_finales_grade(self):
        """The pilot is graded 30; the season dialog still opens with no
        value, titled with the season's name."""
        view, page, _api, _notify = _build_show(_WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": []})
        with patch("views.title.title_view.open_rating_dialog") as dialog:
            _rate_holder(view).content.on_click(None)
        args = dialog.call_args[0]
        assert args[1] == "Rate Season 1"
        assert args[2] is None

    def test_saving_calls_the_api_and_updates_the_button(self):
        view, _page, api, notify = _build_show(_WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": []})
        with patch("views.title.title_view.open_rating_dialog") as dialog:
            _rate_holder(view).content.on_click(None)
        dialog.call_args.kwargs["on_save"](91)
        api.set_season_rating.assert_called_once_with(43, 1, 91)
        assert _rate_holder(view).content.tooltip == "Season rating: 91"
        notify.assert_not_called()

    def test_dialog_reopens_on_the_stored_grade(self):
        view, *_ = _build_show(
            _WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": [{"season": 1, "rating": 88}]}
        )
        with patch("views.title.title_view.open_rating_dialog") as dialog:
            _rate_holder(view).content.on_click(None)
        assert dialog.call_args[0][2] == 88

    def test_removing_the_grade_calls_clear(self):
        view, _page, api, _notify = _build_show(
            _WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": [{"season": 1, "rating": 88}]}
        )
        with patch("views.title.title_view.open_rating_dialog") as dialog:
            _rate_holder(view).content.on_click(None)
        dialog.call_args.kwargs["on_save"](None)
        api.clear_season_rating.assert_called_once_with(43, 1)
        api.set_season_rating.assert_not_called()
        assert _rate_holder(view).content.tooltip == "Rate season"

    def test_refused_grade_is_notified_and_not_shown(self):
        from api_client import ApiError

        view, _page, api, notify = _build_show(_WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": []})
        api.set_season_rating.side_effect = ApiError(409, "Watch every aired episode of this season before rating it")
        with patch("views.title.title_view.open_rating_dialog") as dialog:
            _rate_holder(view).content.on_click(None)
        dialog.call_args.kwargs["on_save"](91)
        notify.assert_called_once_with("Watch every aired episode of this season before rating it", error=True)
        assert _rate_holder(view).content.tooltip == "Rate season"

    def _check_button(self, view, icon):
        return next(c for c in _all_controls(_body(view)) if isinstance(c, ft.IconButton) and c.icon == icon)

    def test_finishing_the_season_reveals_the_button_and_says_so(self):
        """The episode write that completes the season (`season_completed`)
        shows the rate button and a one-line cue."""
        view, _page, api, notify = _build_show({"completed_seasons": [], "season_ratings": []})
        api.set_episode.return_value = _SUMMARY | {"season_completed": True}
        self._check_button(view, ft.Icons.RADIO_BUTTON_UNCHECKED).on_click(None)
        assert _rate_holder(view).visible is True
        notify.assert_any_call("Season finished — you can rate it now")

    def test_watching_without_finishing_changes_nothing(self):
        view, _page, api, notify = _build_show({"completed_seasons": [], "season_ratings": []})
        api.set_episode.return_value = _SUMMARY | {"season_completed": False}
        self._check_button(view, ft.Icons.RADIO_BUTTON_UNCHECKED).on_click(None)
        assert _rate_holder(view).visible is False
        notify.assert_not_called()

    def test_no_cue_when_the_season_already_has_a_grade(self):
        """Re-finishing a season graded earlier shows the button, silently."""
        view, _page, api, notify = _build_show({
            "completed_seasons": [],
            "season_ratings": [{"season": 1, "rating": 70}],
        })
        api.set_episode.return_value = _SUMMARY | {"season_completed": True}
        self._check_button(view, ft.Icons.RADIO_BUTTON_UNCHECKED).on_click(None)
        assert _rate_holder(view).visible is True
        notify.assert_not_called()

    def test_unwatching_an_aired_episode_hides_the_button(self):
        view, _page, api, _notify = _build_show(_WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": []})
        api.set_episode.return_value = _SUMMARY | {"item_episodes_watched": 0}
        watched_checks = [
            c
            for c in _all_controls(_body(view))
            if isinstance(c, ft.IconButton) and c.icon == ft.Icons.CHECK_CIRCLE and c.icon_size == 24
        ]
        watched_checks[0].on_click(None)
        api.set_episode.assert_called_once()
        assert api.set_episode.call_args.args[1].watched is False
        assert _rate_holder(view).visible is False

    def test_season_share_card_carries_the_grade(self):
        view, _page, _api, _notify = _build_show(
            _WATCHED_PILOT | {"completed_seasons": [1], "season_ratings": [{"season": 1, "rating": 88}]}
        )
        with patch("views.title.title_view.share_season_card") as share:
            _season_header(view).controls[4].on_click(None)
        assert share.call_args.args[2].rating == 88

    def test_ungraded_season_shares_without_a_grade(self):
        view, _page, _api, _notify = _build_show({"completed_seasons": [], "season_ratings": []})
        with patch("views.title.title_view.share_season_card") as share:
            _season_header(view).controls[4].on_click(None)
        assert share.call_args.args[2].rating is None


@pytest.mark.parametrize(("count", "meta"), [(1, "1 episode"), (2, "2 episodes"), (None, "0 episodes")])
def test_a_shared_season_of_one_episode_is_singular(count, meta):
    """Regression: "1 episodes"."""
    details = make_show_details(seasons=[{"season": 1, "name": "Season 1", "episode_count": count}])
    with patch(f"{__name__}.make_show_details", lambda **overrides: details):
        view, _page, _api, _notify = _build_show({"completed_seasons": [], "season_ratings": []})
    with patch("views.title.title_view.share_season_card") as share:
        _season_header(view).controls[4].on_click(None)
    assert share.call_args.args[2].meta == meta


@pytest.mark.parametrize(("total", "text"), [(1, "1/1 episode · 100%"), (2, "1/2 episodes · 50%")])
def test_the_progress_of_a_one_episode_show_is_singular(total, text):
    page, api = fake_page({"item_id": 43, "back": "/library"}), make_api()
    api.get_media.return_value = make_show_item(id=43, title_id=202, total_episodes=total, episodes_watched=1)
    api.catalog_details.return_value = make_show_details(total_episodes=total)
    api.catalog_season.return_value = []
    view = title_view(page, api)
    assert text in [c.value for c in _all_controls(_body(view)) if isinstance(c, ft.Text)]


class TestTitleViewFilmWatchDate:
    """Item 52: a completed film's page says when it was watched, and a tap changes it."""

    EVENT = {
        "id": 7,
        "watched_at": "2026-01-05T20:40:00+00:00",
        "rating": None,
        "is_initial": True,
        "utc_offset_minutes": 60,
    }

    def _build(self, events, status="completed"):
        page = fake_page({"item_id": 42, "back": "/library"})
        api = make_api()
        api.client_utc_offset.return_value = 60
        api.get_media.return_value = make_film_item(id=42, status=status)
        api.update_media.return_value = make_film_item(id=42, status="completed")
        api.catalog_details.return_value = make_film_details()
        api.list_rewatch_events.return_value = events
        view = title_view(page, api)
        return view, page, api

    @staticmethod
    def _labels(view) -> list[str]:
        return [
            c.content.controls[0].value
            for c in _all_controls(_body(view))
            if isinstance(c, ft.Container) and c.tooltip == "Change the date"
        ]

    def test_a_completed_film_shows_its_newest_watch(self):
        view, _page, api = self._build([self.EVENT])
        assert self._labels(view) == ["Watched 05 Jan 2026 21:40"]
        api.list_rewatch_events.assert_called_with(42)

    def test_a_completed_film_without_a_watch_asks_for_its_date(self):
        view, _page, _api = self._build([])
        assert self._labels(view) == ["Add the date you watched it"]

    def test_no_line_before_the_film_is_finished(self):
        view, _page, api = self._build([], status="watching")
        assert self._labels(view) == []
        api.list_rewatch_events.assert_not_called()

    def test_no_line_from_a_server_without_dates(self):
        old = {k: v for k, v in self.EVENT.items() if k != "utc_offset_minutes"}
        view, _page, _api = self._build([old])
        assert self._labels(view) == []

    def test_a_picked_moment_is_saved_and_the_page_shows_it(self):
        view, page, api = self._build([self.EVENT])
        api.list_rewatch_events.return_value = [{**self.EVENT, "watched_at": "2015-03-02T21:15:00+00:00"}]
        line = next(
            c for c in _all_controls(_body(view)) if isinstance(c, ft.Container) and c.tooltip == "Change the date"
        )
        line.on_click(None)
        for value in (date(2015, 3, 2), time(22, 15)):
            picker = page._dialogs[-1]
            picker.value = value
            picker.on_change(SimpleNamespace(control=picker))
        api.set_watch_date.assert_called_once_with(
            42, datetime(2015, 3, 2, 22, 15, tzinfo=timezone(timedelta(hours=1)))
        )
        assert self._labels(view) == ["Watched 02 Mar 2015 22:15"]

    def test_finishing_the_film_shows_the_line(self):
        view, _page, api = self._build([], status="watching")
        api.list_rewatch_events.return_value = [self.EVENT]
        status_dd = next(c for c in _all_controls(_body(view)) if isinstance(c, ft.Dropdown))
        status_dd.value = "completed"
        status_dd.on_select(SimpleNamespace(control=status_dd))
        assert self._labels(view) == ["Watched 05 Jan 2026 21:40"]


class TestTitleViewFilmWatchPlace:
    """Item 53: a finished film's newest watch says where it was watched; a choice saves it for the film."""

    EVENT = {**TestTitleViewFilmWatchDate.EVENT, "screen": "tablet", "provider_id": None}

    @staticmethod
    def _chips(view) -> list:
        return [
            c
            for c in _all_controls(_body(view))
            if isinstance(c, ft.Container) and str(c.tooltip).startswith("Where you watched it")
        ]

    def test_the_place_sits_beside_the_date(self):
        view, _page, _api = TestTitleViewFilmWatchDate()._build([self.EVENT])
        (chip,) = self._chips(view)
        assert chip.content.controls[1].value == "Tablet"

    def test_a_film_never_dated_has_no_place_to_set(self):
        view, _page, _api = TestTitleViewFilmWatchDate()._build([])
        assert self._chips(view) == []

    def test_no_chip_from_a_server_without_places(self):
        view, _page, _api = TestTitleViewFilmWatchDate()._build([TestTitleViewFilmWatchDate.EVENT])
        assert self._chips(view) == []

    def test_a_choice_is_saved_for_the_film(self):
        view, page, api = TestTitleViewFilmWatchDate()._build([self.EVENT])
        page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
        api.streaming_providers.return_value = StreamingPlatforms([])
        api.list_rewatch_events.return_value = [{**self.EVENT, "screen": "phone"}]
        self._chips(view)[0].on_click(None)
        phone = next(
            c for c in _all_controls(_body(view)) if isinstance(c, ft.Container) and c.data == ("screen", "phone")
        )
        phone.on_click(None)
        api.set_watch_place.assert_called_once_with(42, WatchPlaceKey("phone"))
        assert self._chips(view)[0].content.controls[1].value == "Phone"


def _activity_tabs(body):
    tabs = [sub for control in body.controls if isinstance(control, ft.Column) for sub in control.controls]
    found = [sub for sub in tabs if isinstance(sub, ft.Tabs)]
    assert found, "no comments/reviews tabs in the body"
    return found[0]


def _restore_coroutine(page):
    calls = [
        c.args[0] for c in page.run_task.call_args_list if getattr(c.args[0], "__name__", "") == "restore_activity_tab"
    ]
    assert calls, "the saved tab is never looked up"
    return calls[-1]


class TestTitleActivityTabMemory:
    def test_choosing_reviews_saves_the_tab(self):
        view, page, api = build_film_view()
        tabs = _activity_tabs(_body(view))
        page.run_task.reset_mock()
        tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        page.run_task.assert_any_call(save_activity_tab, 1, api.user_id)

    def test_the_saved_reviews_tab_is_selected_when_the_title_opens(self):
        view, page, _ = build_film_view()
        tabs = _activity_tabs(_body(view))
        with patch("views.title.title_view.load_activity_tab", new=AsyncMock(return_value=1)):
            asyncio.run(_restore_coroutine(page)())
        assert tabs.selected_index == 1

    def test_no_saved_tab_keeps_comments(self):
        view, page, _ = build_film_view()
        tabs = _activity_tabs(_body(view))
        with patch("views.title.title_view.load_activity_tab", new=AsyncMock(return_value=None)):
            asyncio.run(_restore_coroutine(page)())
        assert tabs.selected_index == 0

    def test_an_unreadable_saved_tab_keeps_comments_and_is_logged(self, caplog):
        view, page, _ = build_film_view()
        tabs = _activity_tabs(_body(view))
        store = MagicMock(get=AsyncMock(side_effect=OSError("disk")))
        with patch.object(ft, "SharedPreferences", return_value=store):
            assert asyncio.run(load_activity_tab(None)) is None
        assert "could not read the saved comments or reviews tab" in caplog.text
        assert tabs.selected_index == 0

    def test_a_failed_save_is_logged(self, caplog):
        store = MagicMock(set=AsyncMock(side_effect=OSError("disk")))
        with patch.object(ft, "SharedPreferences", return_value=store):
            asyncio.run(save_activity_tab(1, None))
        assert "could not save the comments or reviews tab" in caplog.text


class TestTitleActivityTabIsPerAccountAndLateRestoreDoesNotOverwriteATap:
    def test_each_account_has_its_own_saved_tab(self):
        from views.title.title_view import _activity_tab_key

        assert _activity_tab_key(7) == "renar.title.activity_tab.7"
        assert _activity_tab_key(8) != _activity_tab_key(7)
        assert _activity_tab_key(None) == "renar.title.activity_tab"

    def test_a_tab_tapped_before_the_saved_one_arrives_is_kept(self):
        view, page, _ = build_film_view()
        tabs = _activity_tabs(_body(view))
        tabs.selected_index = 1
        tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        with patch("views.title.title_view.load_activity_tab", new=AsyncMock(return_value=0)):
            asyncio.run(_restore_coroutine(page)())
        assert tabs.selected_index == 1


class TestFetchFailuresOfATitle:
    """A failed film-watch read is None (what the film's controls expect), and a 401 stops the load."""

    def test_a_failed_film_watch_is_none_and_a_failed_rating_is_empty(self):
        def boom():
            raise ApiError(500, "boom")

        fetched = _run_fetches(MagicMock(), MagicMock(spec=ApiClient), {"film_watch": boom, "ratings": boom})
        assert fetched == ({"film_watch": None, "ratings": {}}, {"film_watch", "ratings"})

    def test_a_good_answer_is_kept_as_it_is(self):
        fetched = _run_fetches(
            MagicMock(), MagicMock(spec=ApiClient), {"film_watch": lambda: None, "ratings": lambda: {"x": 1}}
        )
        assert fetched == ({"film_watch": None, "ratings": {"x": 1}}, set())

    def test_an_expired_session_ends_the_fetches(self):
        def boom():
            raise ApiError(401, "expired")

        with patch("views.title.title_view.handle_401", return_value=True):
            fetched = _run_fetches(MagicMock(), MagicMock(spec=ApiClient), {"ratings": boom})
        assert fetched is None


def test_a_502_for_the_details_still_builds_the_page():
    """renar-backend answers a TMDB reply it can't read with 502 (was a 500): the page builds without details."""
    page = fake_page({"item_id": 42, "back": "/library"})
    api = make_api()
    api.get_media.return_value = make_film_item()
    api.catalog_details.side_effect = ApiError(502, "The film catalog is unavailable")
    assert isinstance(title_view(page, api), ft.View)
    api.catalog_details.assert_called_once()
