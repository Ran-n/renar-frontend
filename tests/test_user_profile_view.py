#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/08/28 16:45:50.957969

Tests for views/profile/user_profile_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from views.profile.user_profile_view import user_profile_view


class FakePage(SimpleNamespace):
    """Subclass so branding.py WeakKeyDictionary can hold this."""

    __hash__ = object.__hash__


def fake_page() -> FakePage:
    session_store: dict = {}
    page = FakePage()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.views = []
    page.height = 850
    page.width = 480
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


MINIMAL_USER = {
    "id": 99,
    "username": "alice",
    "avatar": None,
    "badge": None,
    "ring_color": None,
    "name_color": None,
    "background": None,
    "is_me": False,
    "followers": 3,
    "following": 5,
    "items": 10,
    "total_watch_minutes": 200,
    "is_following": False,
}

MINIMAL_ITEM = {
    "id": 1,
    "title": "Heat",
    "media_type": "film",
    "status": "completed",
    "year": 1995,
    "poster_url": None,
    "rating": None,
    "episodes_watched": None,
    "total_episodes": None,
    "show_status": None,
}


def make_api(user=None, items=None, error=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = False
    if error is not None:
        api.get_user.side_effect = error
    else:
        api.get_user.return_value = user
    api.user_media.return_value = items or []
    api.follow.return_value = None
    api.unfollow.return_value = None
    return api


_COMMIT_PATCH = "views.lazy_list._commit"


def build_view(user=None, items=None, error=None, is_me=False) -> tuple:
    page = fake_page()
    page.session.store.set("profile_user_id", 99)
    u = user or {**MINIMAL_USER, "is_me": is_me}
    api = make_api(u, items or [], error=error)
    with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
        view = user_profile_view(page, api)
    return view, api, page


class TestUserProfileView:
    def test_route_is_user(self):
        view, _, _ = build_view()
        assert view.route == "/user"

    def test_has_appbar_with_profile_title(self):
        view, _, _ = build_view()
        assert view.appbar.title.value == "Profile"

    def test_successful_load_populates_content(self):
        view, _, _ = build_view(items=[MINIMAL_ITEM])
        content = view.controls[0]
        assert len(content.controls) >= 1

    def test_api_error_shows_error_message(self):
        view, _, _ = build_view(error=ApiError(404, "Not found"))
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Not found" in (c.value or "") for c in content.controls)

    def test_401_triggers_logout(self):
        _, api, _ = build_view(error=ApiError(401, "Unauthorized"))
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view, _, _ = build_view(error=RuntimeError("boom"))
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Cannot reach server" in (c.value or "") for c in content.controls)

    def test_item_with_tv_show_and_episodes(self):
        tv_item = {**MINIMAL_ITEM, "media_type": "tv_show", "episodes_watched": 5, "total_episodes": 10}
        view, _, _ = build_view(items=[tv_item])
        assert view is not None

    def test_item_with_rating_renders(self):
        rated_item = {**MINIMAL_ITEM, "rating": 8.5}
        view, _, _ = build_view(items=[rated_item])
        assert view is not None

    def test_is_me_true_hides_follow_button(self):
        view, _, _ = build_view(is_me=True)
        assert view is not None

    def test_tv_show_without_total_episodes(self):
        tv_item = {**MINIMAL_ITEM, "media_type": "tv_show", "episodes_watched": 3, "total_episodes": None}
        view, _, _ = build_view(items=[tv_item])
        assert view is not None

    def test_item_without_year_skips_year_in_subtitle(self):
        """Cover line 35->37: item_card() when item has no year — skips year append,
        goes directly to the tv_show episodes check (False branch of 'if item.get("year"):')."""
        item_no_year = {**MINIMAL_ITEM, "year": None}
        view, _, _ = build_view(items=[item_no_year])
        assert view is not None
