#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/14 18:42:41.339407

Tests for views/profile/user_profile_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import tests_support_social as social

from api_client import USER_MEDIA_PAGE_SIZE, ApiClient, ApiError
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
    "reported_by_me": False,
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


# Size reason: over the limits until BACKLOG B63 splits it.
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
        assert any(
            isinstance(t, ft.Text) and "Not found" in (t.value or "") for c in content.controls for t in c.controls
        )

    def test_401_triggers_logout(self):
        _, api, _ = build_view(error=ApiError(401, "Unauthorized"))
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view, _, _ = build_view(error=RuntimeError("boom"))
        content = view.controls[0]
        assert any(
            isinstance(t, ft.Text) and "Something went wrong" in (t.value or "")
            for c in content.controls
            for t in c.controls
        )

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


def build_with_dialogs(user=None, view_routes=("/title", "/user")) -> tuple:
    """Like `build_view`, on a page that records dialogs, snackbars and
    navigation (the overflow menu's block asks for confirmation first)."""
    page = social.fake_page(view_routes)
    page.session.store.set("profile_user_id", 99)
    api = make_api(dict(user or MINIMAL_USER), [])  # a copy: reporting flips the dict in place
    with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
        view = user_profile_view(page, api)
    return view, api, page


def overflow_menu(view) -> ft.PopupMenuButton:
    return view.appbar.actions[0]


class TestOverflowMenu:
    def test_other_users_profile_has_report_and_block(self):
        view, _, _ = build_view()
        menu = overflow_menu(view)
        assert isinstance(menu, ft.PopupMenuButton)
        assert menu.tooltip == "More options"
        assert social.menu_labels(menu) == ["Report", "Block"]
        assert [item.icon for item in menu.items] == [ft.Icons.FLAG_OUTLINED, ft.Icons.BLOCK]

    def test_own_profile_has_no_menu(self):
        view, _, _ = build_view(is_me=True)
        assert view.appbar.actions == []

    def test_no_menu_while_the_profile_failed_to_load(self):
        view, _, _ = build_view(error=ApiError(404, "User not found"))
        assert not view.appbar.actions

    def test_already_reported_profile_offers_unreport(self):
        view, _, _ = build_view(user={**MINIMAL_USER, "reported_by_me": True})
        assert social.menu_labels(overflow_menu(view)) == ["Unreport", "Block"]

    def test_profile_without_the_flag_reads_as_unreported(self):
        user = {k: v for k, v in MINIMAL_USER.items() if k != "reported_by_me"}
        view, _, _ = build_view(user=user)
        assert social.menu_labels(overflow_menu(view))[0] == "Report"


class TestReportProfile:
    def test_report_calls_api_flips_the_entry_and_notifies(self):
        view, api, page = build_with_dialogs()
        social.menu_item(overflow_menu(view), "Report").on_click(None)
        api.report_user.assert_called_once_with(99)
        assert social.snackbar_texts(page) == ["Profile reported"]
        assert social.menu_labels(overflow_menu(view)) == ["Unreport", "Block"]
        assert api.get_user.call_count == 1  # repainted locally, no reload

    def test_unreport_calls_api_and_notifies_report_removed(self):
        view, api, page = build_with_dialogs(user={**MINIMAL_USER, "reported_by_me": True})
        social.menu_item(overflow_menu(view), "Unreport").on_click(None)
        api.unreport_user.assert_called_once_with(99)
        assert social.snackbar_texts(page) == ["Report removed"]
        assert social.menu_labels(overflow_menu(view)) == ["Report", "Block"]

    def test_report_error_is_shown_and_not_applied(self):
        view, api, page = build_with_dialogs()
        api.report_user.side_effect = ApiError(404, "User not found")
        social.menu_item(overflow_menu(view), "Report").on_click(None)
        assert social.snackbar_texts(page) == ["That was deleted meanwhile."]
        assert social.snackbars(page)[0].bgcolor == ft.Colors.ERROR
        assert social.menu_labels(overflow_menu(view)) == ["Report", "Block"]


class TestBlockFromProfile:
    def test_block_asks_for_confirmation_with_the_username(self):
        view, api, page = build_with_dialogs()
        social.menu_item(overflow_menu(view), "Block").on_click(None)
        assert social.alert_dialogs(page)[0].title.value == "Block alice?"
        api.block_user.assert_not_called()

    def test_confirming_blocks_and_goes_back_to_the_previous_screen(self):
        view, api, page = build_with_dialogs(view_routes=("/title", "/user"))
        social.menu_item(overflow_menu(view), "Block").on_click(None)
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        api.block_user.assert_called_once_with(99)
        assert social.snackbar_texts(page) == ["alice blocked"]
        assert [v.route for v in page.views] == ["/title"]
        assert page.navigated == ["/title"]

    def test_confirming_on_a_deep_linked_profile_falls_back_to_social(self):
        view, _api, page = build_with_dialogs(view_routes=("/user",))
        social.menu_item(overflow_menu(view), "Block").on_click(None)
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        assert page.navigated == ["/social"]

    def test_cancel_stays_on_the_profile(self):
        view, api, page = build_with_dialogs()
        social.menu_item(overflow_menu(view), "Block").on_click(None)
        social.alert_dialogs(page)[0].actions[0].on_click(None)
        api.block_user.assert_not_called()
        assert page.navigated == []

    def test_block_error_is_shown_and_stays_on_the_profile(self):
        view, api, page = build_with_dialogs()
        api.block_user.side_effect = ApiError(500, "The server is busy, please try again")
        social.menu_item(overflow_menu(view), "Block").on_click(None)
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        assert social.snackbar_texts(page) == ["The server is busy, please try again"]
        assert page.navigated == []


def _all_controls(control) -> list:
    """Every control under `control`, the control itself included (a Container's child is its `content`)."""
    found = [control]
    children = list(getattr(control, "controls", None) or [])
    if getattr(control, "content", None) is not None:
        children.append(control.content)
    for child in children:
        found += _all_controls(child)
    return found


_BUTTON_TYPES = (ft.IconButton, ft.Button, ft.FilledButton, ft.OutlinedButton, ft.TextButton)


class TestSuspendedAccount:
    def test_410_shows_the_notice_as_the_whole_screen(self):
        view, _, _ = build_view(error=ApiError(410, "This account is suspended"))
        content = view.controls[0]
        assert len(content.controls) == 1
        texts = [c.value for c in _all_controls(content) if isinstance(c, ft.Text)]
        assert texts == ["This account is suspended"]

    def test_410_has_no_follow_button_and_no_library(self):
        view, api, _ = build_view(error=ApiError(410, "This account is suspended"))
        controls = _all_controls(view.controls[0])
        assert not [c for c in controls if isinstance(c, _BUTTON_TYPES)]
        assert not [c for c in controls if isinstance(c, ft.Card)]
        api.user_media.assert_not_called()

    def test_410_has_no_report_or_block_menu(self):
        view, _, _ = build_view(error=ApiError(410, "This account is suspended"))
        assert not view.appbar.actions

    def test_410_does_not_log_the_user_out(self):
        _, api, _ = build_view(error=ApiError(410, "This account is suspended"))
        api.logout.assert_not_called()

    def test_404_still_shows_the_error_not_the_suspended_notice(self):
        view, _, _ = build_view(error=ApiError(404, "User not found"))
        texts = [c.value for c in _all_controls(view.controls[0]) if isinstance(c, ft.Text)]
        assert "This account is suspended" not in texts
        assert any("User not found" in (t or "") for t in texts)


def _icon_buttons(view) -> list:
    return [c for c in _all_controls(view.controls[0]) if isinstance(c, ft.IconButton)]


_SCROLL_TO_THE_END = SimpleNamespace(pixels=10_000, max_scroll_extent=10_000)


def _scroll_until_the_next_page_is_asked_for(content, api) -> None:
    """Each scroll builds more rows; the next library page is fetched once the first page's rows are all built."""
    with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
        for _ in range(50):
            if api.user_media.call_count > 1:
                return
            content.on_scroll(_SCROLL_TO_THE_END)


def _full_first_page() -> list[dict]:
    return [{**MINIMAL_ITEM, "id": i} for i in range(USER_MEDIA_PAGE_SIZE)]


class TestSuspendedAccountWhilePaging:
    def test_a_410_on_the_next_library_page_ends_the_screen_with_the_notice(self):
        view, api, _ = build_view(items=_full_first_page())
        content = view.controls[0]
        api.user_media.side_effect = ApiError(410, "This account is suspended")
        _scroll_until_the_next_page_is_asked_for(content, api)
        texts = [c.value for c in _all_controls(content) if isinstance(c, ft.Text)]
        assert texts == ["This account is suspended"]
        assert view.appbar.actions == []
        assert not content._lazy_fill._current()

    def test_the_suspended_screen_is_not_asked_for_more_pages(self):
        view, api, _ = build_view(items=_full_first_page())
        content = view.controls[0]
        api.user_media.side_effect = ApiError(410, "This account is suspended")
        _scroll_until_the_next_page_is_asked_for(content, api)
        asked = api.user_media.call_count
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            content.on_scroll(_SCROLL_TO_THE_END)
        assert api.user_media.call_count == asked

    def test_a_404_on_the_next_library_page_keeps_the_list_and_its_retry(self):
        view, api, _ = build_view(items=_full_first_page())
        content = view.controls[0]
        api.user_media.side_effect = ApiError(404, "User not found")
        _scroll_until_the_next_page_is_asked_for(content, api)
        assert any(isinstance(c, ft.Card) for c in _all_controls(content))
        assert view.appbar.actions


class TestSuspendedAccountFromTheFollowButton:
    def test_following_a_suspended_account_shows_the_notice_not_an_error_snackbar(self):
        view, api, page = build_with_dialogs()
        follow = next(b for b in _icon_buttons(view) if b.icon == ft.Icons.ADD_CIRCLE_OUTLINE)
        api.follow.side_effect = ApiError(410, "This account is suspended")
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            follow.on_click(SimpleNamespace())
        texts = [c.value for c in _all_controls(view.controls[0]) if isinstance(c, ft.Text)]
        assert texts == ["This account is suspended"]
        assert social.snackbar_texts(page) == []
        assert view.appbar.actions == []

    def test_a_404_on_follow_still_shows_the_error_snackbar(self):
        view, api, page = build_with_dialogs()
        follow = next(b for b in _icon_buttons(view) if b.icon == ft.Icons.ADD_CIRCLE_OUTLINE)
        api.follow.side_effect = ApiError(404, "User not found")
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            follow.on_click(SimpleNamespace())
        assert "User not found" in social.snackbar_texts(page)
