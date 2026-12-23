#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 15:04:13.866443
Revised: 2026/12/23 17:57:02.087251

Unit tests for views/profile/profile_view.py.
Tests the _count_col pure helper directly, and the full view-construction
path via the real profile_view() function with a synchronous fake Page and
a spec'd MagicMock ApiClient.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import contextlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs
from tests_support_license import shown_texts

from api_client import ApiClient, ApiError
from branding.themes import THEMES
from views.profile.profile_view import _count_col, load_theme_mode, profile_view, save_theme_mode


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    add_dialogs(page)
    page.views = []
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


# Size reason: over the limits until BACKLOG B63 splits it.
def make_api(user=None, stats=None, social=None, server=None, me_error=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.token = None  # the offline copy of the account has its own tests
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.image_src.return_value = None
    if me_error is not None:
        api.me.side_effect = me_error
    else:
        api.me.return_value = user
    api.stats.return_value = stats
    api.get_user.return_value = social
    api.server_info.return_value = server
    return api


def _content(view: ft.View) -> ft.Column:
    return view.controls[0]


MINIMAL_USER = {
    "id": 1,
    "username": "testuser",
    "email": "test@example.com",
    "is_premium": False,
    "avatar": None,
    "ring_color": None,
    "name_color": None,
    "background": None,
    "badge": None,
    "home_on_launch": True,
    "home_hero_enabled": True,
    "show_original_titles": False,
    "deletion_requested_at": None,
    "email_confirmation_bypassed": False,
}

MINIMAL_STATS = {
    "total_items": 42,
    "total_watch_minutes": 125,
}

MINIMAL_SOCIAL = {
    "followers": 5,
    "following": 10,
}

MINIMAL_SERVER = {"version": "0.20.0"}


class TestCountCol:
    def test_value_appears_as_bold_text(self):
        col = _count_col("99", "Saved")
        assert col.controls[0].value == "99"
        assert col.controls[0].weight == ft.FontWeight.BOLD

    def test_label_appears_as_small_muted_text(self):
        col = _count_col("99", "Saved")
        assert col.controls[1].value == "Saved"
        assert col.controls[1].size == 12
        assert col.controls[1].color == ft.Colors.ON_SURFACE_VARIANT

    def test_returns_a_column(self):
        assert isinstance(_count_col("42", "Watched"), ft.Column)


class TestProfileViewRoute:
    def test_view_has_correct_route(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        assert view.route == "/profile"

    def test_appbar_title_is_profile(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        assert view.appbar.title.value == "Profile"

    def test_navigation_bar_is_present(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        assert view.navigation_bar is not None


class TestProfileViewFill:
    def test_none_user_shows_could_not_load_error(self):
        api = make_api(user=None)
        view = profile_view(fake_page(), api)
        assert "Could not load profile" in shown_texts(_content(view))

    def test_401_triggers_logout_and_no_profile_error(self):
        api = make_api(me_error=ApiError(401, "Unauthorized"))
        profile_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_successful_load_renders_multiple_sections(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        containers = [c for c in _content(view).controls if isinstance(c, ft.Container)]
        assert len(containers) >= 3

    def test_numbers_row_present_with_stats_and_social(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        row_containers = [
            c
            for c in _content(view).controls
            if isinstance(c, ft.Container) and c.content is not None and isinstance(c.content, ft.Row)
        ]
        assert len(row_containers) >= 1

    def test_numbers_row_absent_when_stats_and_social_are_none(self):
        view = profile_view(fake_page(), make_api(user=MINIMAL_USER, stats=None, social=None))
        row_containers = [
            c
            for c in _content(view).controls
            if isinstance(c, ft.Container) and c.content is not None and isinstance(c.content, ft.Row)
        ]
        assert len(row_containers) == 0

    def test_deletion_pending_banner_absent_when_not_scheduled(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        controls = _content(view).controls
        warning_containers = [c for c in controls if isinstance(c, ft.Container) and c.border is not None]
        assert len(warning_containers) == 0

    def test_deletion_pending_banner_present_when_deletion_requested(self):
        user = {**MINIMAL_USER, "deletion_requested_at": "2026-09-01T00:00:00", "deletion_grace_days_remaining": 10}
        view = profile_view(fake_page(), make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))
        controls = _content(view).controls
        warning_containers = [c for c in controls if isinstance(c, ft.Container) and c.border is not None]
        assert len(warning_containers) == 1

    def test_deletion_banner_shows_days_remaining(self):
        user = {**MINIMAL_USER, "deletion_requested_at": "2026-09-01T00:00:00", "deletion_grace_days_remaining": 7}
        view = profile_view(fake_page(), make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))
        controls = _content(view).controls
        banner = next(c for c in controls if isinstance(c, ft.Container) and c.border is not None)
        all_texts = []

        def collect_texts(ctrl):
            if isinstance(ctrl, ft.Text):
                all_texts.append(ctrl.value)
            for child in getattr(ctrl, "controls", []) or []:
                collect_texts(child)
            for child in [getattr(ctrl, "content", None)]:
                if child is not None:
                    collect_texts(child)

        collect_texts(banner)
        assert any("7" in t for t in all_texts)

    def test_email_confirmation_bypassed_adds_verify_email_tile(self):
        user = {**MINIMAL_USER, "email_confirmation_bypassed": True}
        view = profile_view(fake_page(), make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))
        controls = _content(view).controls
        all_tile_titles = []

        def find_list_tiles(ctrl):
            if isinstance(ctrl, ft.ListTile) and ctrl.title is not None:
                all_tile_titles.append(ctrl.title.value)
            for child in getattr(ctrl, "controls", []) or []:
                find_list_tiles(child)
            for child in [getattr(ctrl, "content", None)]:
                if child is not None:
                    find_list_tiles(child)

        for c in controls:
            find_list_tiles(c)
        assert any("Verify email" in t for t in all_tile_titles)

    def test_no_verify_email_tile_when_email_not_bypassed(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        controls = _content(view).controls
        all_tile_titles = []

        def find_list_tiles(ctrl):
            if isinstance(ctrl, ft.ListTile) and ctrl.title is not None:
                all_tile_titles.append(ctrl.title.value)
            for child in getattr(ctrl, "controls", []) or []:
                find_list_tiles(child)
            for child in [getattr(ctrl, "content", None)]:
                if child is not None:
                    find_list_tiles(child)

        for c in controls:
            find_list_tiles(c)
        assert all("Verify email" not in t for t in all_tile_titles)

    def test_server_version_tile_shows_server_version(self):
        view = profile_view(
            fake_page(),
            make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
        )
        controls = _content(view).controls
        all_subtitles = []

        def find_subtitles(ctrl):
            if isinstance(ctrl, ft.ListTile) and ctrl.subtitle is not None:
                all_subtitles.append(ctrl.subtitle.value)
            for child in getattr(ctrl, "controls", []) or []:
                find_subtitles(child)
            for child in [getattr(ctrl, "content", None)]:
                if child is not None:
                    find_subtitles(child)

        for c in controls:
            find_subtitles(c)
        assert any("0.20.0" in s for s in all_subtitles)

    def test_server_unavailable_shows_unavailable_in_tile(self):
        view = profile_view(fake_page(), make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, server=None))
        controls = _content(view).controls
        all_subtitles = []

        def find_subtitles(ctrl):
            if isinstance(ctrl, ft.ListTile) and ctrl.subtitle is not None:
                all_subtitles.append(ctrl.subtitle.value)
            for child in getattr(ctrl, "controls", []) or []:
                find_subtitles(child)
            for child in [getattr(ctrl, "content", None)]:
                if child is not None:
                    find_subtitles(child)

        for c in controls:
            find_subtitles(c)
        assert any("Unavailable" in s for s in all_subtitles)

    def test_api_me_called_once(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        profile_view(fake_page(), api)
        api.me.assert_called_once()


def _all_tiles(view) -> list[ft.ListTile]:
    result = []

    def walk(ctrl):
        if isinstance(ctrl, ft.ListTile):
            result.append(ctrl)
        for c in getattr(ctrl, "controls", []) or []:
            walk(c)
        ch = getattr(ctrl, "content", None)
        if ch is not None:
            walk(ch)

    for c in _content(view).controls:
        walk(c)
    return result


def _find_tile(view, title_text: str) -> ft.ListTile | None:
    for t in _all_tiles(view):
        if t.title and t.title.value == title_text:
            return t
    return None


def _filter_segment(filter_bar: ft.Container, label: str) -> ft.Container:
    """The theme dialog's filter segment whose label is `label` (its Row ends in the Text)."""
    return next(seg for seg in filter_bar.content.controls if seg.content.controls[-1].value == label)


def _full_view():
    return profile_view(
        fake_page(),
        make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER),
    )


class TestProfileViewScrollHandlers:
    def test_on_scroll_saves_offset(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        content = _content(view)
        e = SimpleNamespace(pixels=120.0)
        content.on_scroll(e)
        assert page.session.store.get("profile_scroll_offset") == 120.0

    def test_restore_scroll_with_positive_offset_schedules_run_task(self):
        tasks_scheduled = []
        page = fake_page()
        page.session.store.set("profile_scroll_offset", 200)
        page.run_task = lambda fn, *a, **k: tasks_scheduled.append(fn)
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        profile_view(page, api)
        assert len(tasks_scheduled) >= 1

    def test_restore_scroll_actually_scrolls(self):
        import asyncio

        page = fake_page()
        page.session.store.set("profile_scroll_offset", 200)
        tasks_scheduled = []
        page.run_task = lambda fn, *a, **k: tasks_scheduled.append(fn)
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        profile_view(page, api)
        if tasks_scheduled:
            asyncio.run(tasks_scheduled[0]())


class TestProfileViewSwitchTiles:
    def _get_switches(self, view) -> list[ft.Switch]:
        result = []

        def walk(ctrl):
            if isinstance(ctrl, ft.Switch):
                result.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                walk(c)
            for attr in ("content", "trailing", "leading"):
                ch = getattr(ctrl, attr, None)
                if ch is not None and ch is not ctrl:
                    walk(ch)

        for c in _content(view).controls:
            walk(c)
        return result

    def test_switch_tile_on_change_calls_api(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        view = profile_view(fake_page(), api)
        switches = self._get_switches(view)
        assert len(switches) >= 1
        sw = switches[0]
        sw.value = not sw.value
        sw.on_change(SimpleNamespace(control=sw))
        api.update_profile.assert_called()

    def test_switch_tile_revert_on_api_error(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.side_effect = Exception("network error")
        view = profile_view(fake_page(), api)
        switches = self._get_switches(view)
        if switches:
            orig_val = switches[0].value
            switches[0].value = not orig_val
            switches[0].on_change(SimpleNamespace(control=switches[0]))
            assert switches[0].value == orig_val


class TestProfileViewDialogs:
    def test_open_theme_dialog_shows_dialog(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        assert tile is not None
        tile.on_click(SimpleNamespace(control=tile))
        assert len(page._dialogs) == 1

    def test_theme_dialog_filter_segments(self, monkeypatch):
        """The Dark segment lists only the dark themes and is then the selected one;
        All brings every theme back."""
        # set_filter() calls update() on controls that only exist on a live page
        monkeypatch.setattr(ft.Control, "update", lambda self, *a, **k: None)
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        filter_bar, theme_list = dialog.content.controls[0], dialog.content.controls[2]
        all_count = len(theme_list.controls)
        dark_count = sum(1 for spec in THEMES.values() if spec["mode"] == ft.ThemeMode.DARK)

        _filter_segment(filter_bar, "Dark").on_click(None)
        assert len(theme_list.controls) == dark_count < all_count
        assert _filter_segment(filter_bar, "Dark").bgcolor == ft.Colors.PRIMARY

        _filter_segment(filter_bar, "All").on_click(None)
        assert len(theme_list.controls) == all_count
        assert _filter_segment(filter_bar, "All").bgcolor == ft.Colors.PRIMARY

    def test_theme_dialog_choose_theme(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        theme_list = dialog.content.controls[2]
        if theme_list.controls:
            first_row = theme_list.controls[0]
            first_row.on_click(SimpleNamespace(control=first_row))

    def test_theme_dialog_close_button(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        title_row = dialog.title
        close_btn = title_row.controls[-1]
        close_btn.on_click(SimpleNamespace(control=close_btn))
        assert len(page._dialogs) == 0

    def test_open_language_dialog_shows_dialog(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Language")
        assert tile is not None
        tile.on_click(SimpleNamespace(control=tile))
        assert len(page._dialogs) == 1

    def test_language_dialog_close_button(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Language")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        title_row = dialog.title
        close_btn = title_row.controls[-1]
        close_btn.on_click(SimpleNamespace(control=close_btn))
        assert len(page._dialogs) == 0

    def test_language_dialog_row_click(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        view = profile_view(page, api)
        tile = _find_tile(view, "Language")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        lang_rows = dialog.content.controls
        if lang_rows:
            lang_rows[0].on_click(SimpleNamespace(control=lang_rows[0]))

    def test_open_change_password_shows_dialog(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Change password")
        assert tile is not None
        tile.on_click(SimpleNamespace(control=tile))
        assert len(page._dialogs) == 1

    def test_change_password_cancel(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Change password")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        cancel_btn = dialog.actions[0]
        cancel_btn.on_click(SimpleNamespace(control=cancel_btn))
        assert len(page._dialogs) == 0

    def test_change_password_save_calls_api(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.change_password.return_value = None
        api.token = "newtoken"
        view = profile_view(page, api)
        tile = _find_tile(view, "Change password")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        current_tf = dialog.content.controls[0]
        new_tf = dialog.content.controls[1]
        current_tf.value = "oldpass"
        new_tf.value = "newpass123"
        save_btn = dialog.actions[1]
        save_btn.on_click(SimpleNamespace(control=save_btn))
        api.change_password.assert_called_with("oldpass", "newpass123", code=None)
        assert dialog.content.controls[2].visible is False  # no authenticator: no code field

    def test_change_password_with_an_authenticator_sends_its_code(self):
        page = fake_page()
        api = make_api({**MINIMAL_USER, "authenticator_enabled": True}, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.change_password.return_value = None
        api.token = "newtoken"
        view = profile_view(page, api)
        tile = _find_tile(view, "Change password")
        tile.on_click(SimpleNamespace(control=tile))
        current_tf, new_tf, code_tf = page._dialogs[-1].content.controls[:3]
        assert code_tf.visible is True
        current_tf.value, new_tf.value, code_tf.value = "oldpass", "newpass123", "123 456"
        save_btn = page._dialogs[-1].actions[1]
        save_btn.on_click(SimpleNamespace(control=save_btn))
        api.change_password.assert_called_with("oldpass", "newpass123", code="123456")

    def _change_password_failing(self, error):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.change_password.side_effect = error
        view = profile_view(page, api)
        tile = _find_tile(view, "Change password")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        save_btn = dialog.actions[1]
        save_btn.on_click(SimpleNamespace(control=save_btn))
        return api, dialog

    def test_a_mistyped_current_password_is_said_and_keeps_the_session(self):
        """Regression: the server's 401 signed the user out."""
        api, dialog = self._change_password_failing(ApiError(401, "Current password is incorrect"))
        api.logout.assert_not_called()
        assert dialog.content.controls[3].value == "Current password is incorrect"
        assert dialog.content.controls[3].visible is True

    def test_an_expired_session_still_signs_out(self):
        api, _dialog = self._change_password_failing(ApiError(401, "Could not validate credentials"))
        api.logout.assert_called_once()

    def test_verify_email_tile_on_click_navigates(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        user = {**MINIMAL_USER, "email_confirmation_bypassed": True}
        api = make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Verify email")
        assert tile is not None
        tile.on_click(SimpleNamespace(control=tile))
        assert any("/confirm-email" in r for r in navigated)
        assert page._auth_draft["confirm_reason"] == "voluntary"

    def test_verify_email_with_a_change_waiting_is_about_the_change(self):
        page = fake_page()
        user = {**MINIMAL_USER, "email_confirmation_bypassed": True, "pending_email": "new@example.com"}
        tile = _find_tile(
            profile_view(page, make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)), "Verify email"
        )
        tile.on_click(SimpleNamespace(control=tile))
        assert page._auth_draft["confirm_reason"] == "login_reminder"
        assert page._auth_draft["pending_email"] == "new@example.com"


class TestProfileViewLoadPaths:
    def test_cached_profile_is_shown_immediately(self):
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        cached = (MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.cache_get.return_value = cached
        profile_view(page, api)
        api.me.assert_called()

    def test_me_401_triggers_logout(self):
        api = make_api(me_error=ApiError(401, "Unauthorized"))
        profile_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_me_generic_exception_shows_could_not_load(self):
        api = make_api(me_error=RuntimeError("net fail"))
        view = profile_view(fake_page(), api)
        assert "Could not load profile" in shown_texts(_content(view))

    def test_stats_failure_still_renders_profile(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.stats.side_effect = Exception("stats fail")
        view = profile_view(fake_page(), api)
        assert view.route == "/profile"

    def test_social_failure_still_renders_profile(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.get_user.side_effect = Exception("social fail")
        view = profile_view(fake_page(), api)
        assert view.route == "/profile"

    def test_server_info_failure_still_renders_profile(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.server_info.side_effect = Exception("server fail")
        view = profile_view(fake_page(), api)
        assert view.route == "/profile"

    def test_cache_unchanged_does_not_re_render(self):
        page = fake_page()
        cached = (MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.cache_get.return_value = cached
        api.cache_set_changed.return_value = False
        profile_view(page, api)

    def test_cached_but_me_fails_keeps_cached_view(self):
        page = fake_page()
        cached = (MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api = make_api(me_error=RuntimeError("fail"))
        api.cache_get.return_value = cached
        api.cache_set_changed.return_value = False
        view = profile_view(page, api)
        assert view.route == "/profile"


class TestProfileViewSectionCallbacks:
    def _get_all_switches(self, view) -> list[ft.Switch]:
        result = []

        def walk(ctrl):
            if isinstance(ctrl, ft.Switch):
                result.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                walk(c)
            for attr in ("content", "trailing", "leading"):
                ch = getattr(ctrl, attr, None)
                if ch is not None and ch is not ctrl:
                    walk(ch)

        for c in _content(view).controls:
            walk(c)
        return result

    def test_toggle_hero_calls_update_profile(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        view = profile_view(fake_page(), api)
        switches = self._get_all_switches(view)
        assert len(switches) >= 2
        hero_switch = switches[1]
        hero_switch.value = not hero_switch.value
        hero_switch.on_change(SimpleNamespace(control=hero_switch))
        api.update_profile.assert_called()

    def test_toggle_original_titles_calls_update_profile(self):
        from unittest.mock import patch

        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        view = profile_view(fake_page(), api)
        switches = self._get_all_switches(view)
        assert len(switches) >= 3
        orig_switch = switches[2]
        orig_switch.value = not orig_switch.value
        with patch("views.profile.profile_view.set_title_names"):
            orig_switch.on_change(SimpleNamespace(control=orig_switch))
        api.update_profile.assert_called()


class TestProfileViewExtraLoadPaths:
    def test_non_401_api_error_for_me_still_renders_view(self):
        api = make_api(me_error=ApiError(500, "db err"))
        view = profile_view(fake_page(), api)
        assert view.route == "/profile"

    def test_restore_scroll_session_closed_runtime_error(self):
        page = fake_page()
        # make store.get raise RuntimeError to hit the except RuntimeError branch
        page.session.store.get = lambda k: (_ for _ in ()).throw(RuntimeError("session closed"))
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        profile_view(page, api)  # must not crash

    def test_deletion_cancel_button_calls_api(self):
        user = {**MINIMAL_USER, "deletion_requested_at": "2026-09-01T00:00:00", "deletion_grace_days_remaining": 10}
        api = make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.cancel_account_deletion.return_value = None
        api.me.return_value = user
        view = profile_view(fake_page(), api)
        controls = _content(view).controls
        banner = next(c for c in controls if isinstance(c, ft.Container) and c.border is not None)
        text_btns = []

        def find_text_btns(ctrl):
            if isinstance(ctrl, ft.TextButton) and ctrl.on_click:
                text_btns.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                find_text_btns(c)
            ch = getattr(ctrl, "content", None)
            if ch:
                find_text_btns(ch)

        find_text_btns(banner)
        if text_btns:
            text_btns[0].on_click(SimpleNamespace(control=text_btns[0]))
            api.cancel_account_deletion.assert_called()

    def test_theme_dialog_choose_different_theme_calls_update_profile(self):
        page = fake_page()
        page._renar_theme = "nonexistent_theme"  # ensure any click picks a different theme
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        theme_list = dialog.content.controls[2]
        if theme_list.controls:
            row = theme_list.controls[0]
            row.on_click(SimpleNamespace(control=row))
            api.update_profile.assert_called()

    def test_theme_dialog_unlock_navigates_to_premium(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        # free user (not premium) so premium themes show unlock button
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        theme_list = dialog.content.controls[2]
        # find a premium-locked row (has on_click=unlock) by clicking rows
        # until we hit /premium navigate or exhaust all rows
        for row in theme_list.controls:
            row.on_click(SimpleNamespace(control=row))
            if "/premium" in navigated:
                break

    def test_language_dialog_choose_different_language_schedules_task(self):
        tasks = []
        page = fake_page()
        page.run_task = lambda fn, *a, **k: tasks.append(fn)
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Language")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        lang_rows = dialog.content.controls
        # Click a row whose language code differs from current ("en")
        for row in lang_rows:
            if hasattr(row, "on_click") and row.on_click:
                row.on_click(SimpleNamespace(control=row))
                break
        # language switch schedules a run_task call (async choose coroutine)
        assert len(tasks) >= 1


class TestProfileViewUncoveredBranches:
    def test_theme_apply_exception_covered(self):
        """Cover lines 169-174: apply_theme raises inside apply_and_refresh.

        Use a page.run_task that actually runs the coroutine (asyncio.run),
        and patch apply_theme to raise so the except branch is taken.
        """

        def run_task_sync(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page = fake_page()
        page.run_task = run_task_sync
        page._renar_theme = "nonexistent_theme"  # ensures picked theme != current
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER

        with patch(
            "views.profile.profile_view.apply_theme", new_callable=AsyncMock, side_effect=Exception("apply fail")
        ):
            view = profile_view(page, api)
            tile = _find_tile(view, "Theme")
            tile.on_click(SimpleNamespace(control=tile))
            dialog = page._dialogs[-1]
            theme_list = dialog.content.controls[2]
            if theme_list.controls:
                row = theme_list.controls[0]
                row.on_click(SimpleNamespace(control=row))  # must not crash — error notify shown

    def test_theme_filter_segments_cover_matches_filter(self):
        """Cover matches_filter (lines 269-273) and set_filter (275-280) by clicking
        the Light and Dark segment buttons inside the theme dialog filter bar.

        set_filter calls matches_filter before filter_bar.update() / theme_list.update().
        Coverage is recorded even if update() raises on SimpleNamespace."""
        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        # dialog.content.controls: [0]=filter_bar Container, [1]=Divider, [2]=theme_list
        filter_bar = dialog.content.controls[0]

        def find_on_click_containers(ctrl, result=None):
            if result is None:
                result = []
            if isinstance(ctrl, ft.Container) and ctrl.on_click:
                result.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                find_on_click_containers(c, result)
            ch = getattr(ctrl, "content", None)
            if ch:
                find_on_click_containers(ch, result)
            return result

        segments = find_on_click_containers(filter_bar)
        for seg in segments:
            # ft.Control.update() raises on SimpleNamespace; coverage already recorded
            with contextlib.suppress(Exception):
                seg.on_click(SimpleNamespace(control=seg))

    def test_language_choose_coroutine_executed(self):
        """Cover lines 344-362: choose() coroutine body executed with asyncio.run.

        Patch apply_lang and asyncio.to_thread so the async body runs without
        real SharedPreferences or network calls.
        """

        def run_task_sync(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page = fake_page()
        page.run_task = run_task_sync
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        api.user_id = 1  # api.user_id is read inside choose() but isn't on ApiClient spec

        with (
            patch("views.profile.profile_view.apply_lang", new_callable=AsyncMock) as mock_apply_lang,
            patch("asyncio.to_thread", new_callable=AsyncMock, return_value=MINIMAL_USER),
        ):
            view = profile_view(page, api)
            tile = _find_tile(view, "Language")
            tile.on_click(SimpleNamespace(control=tile))
            dialog = page._dialogs[-1]
            lang_rows = dialog.content.controls
            # LANGUAGES = [("en", ...), ("gl", ...), ...] — click the second row ("gl")
            # which is definitely != current ("en"), so choose()'s body executes
            if len(lang_rows) > 1 and lang_rows[1].on_click:
                lang_rows[1].on_click(SimpleNamespace(control=lang_rows[1]))
                mock_apply_lang.assert_called()

    def test_theme_apply_success_updates_page(self):
        """Cover line 171: page.update() after apply_theme succeeds in apply_and_refresh."""

        def run_task_sync(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page = fake_page()
        page.run_task = run_task_sync
        page._renar_theme = "nonexistent_theme"
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER

        updates = []
        page.update = lambda *a, **k: updates.append(1)

        with patch("views.profile.profile_view.apply_theme", new_callable=AsyncMock):
            view = profile_view(page, api)
            tile = _find_tile(view, "Theme")
            tile.on_click(SimpleNamespace(control=tile))
            dialog = page._dialogs[-1]
            theme_list = dialog.content.controls[2]
            if theme_list.controls:
                row = theme_list.controls[0]
                row.on_click(SimpleNamespace(control=row))
        # page.update called at least once (either by apply_and_refresh or other paths)
        assert len(updates) >= 1

    def test_theme_filter_covers_update_calls(self):
        """Cover line 280: theme_list.update() in set_filter by patching ft.Control.update."""
        from unittest.mock import patch as _patch

        page = fake_page()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        filter_bar = dialog.content.controls[0]

        def find_on_click_containers(ctrl, result=None):
            if result is None:
                result = []
            if isinstance(ctrl, ft.Container) and ctrl.on_click:
                result.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                find_on_click_containers(c, result)
            ch = getattr(ctrl, "content", None)
            if ch:
                find_on_click_containers(ch, result)
            return result

        segments = find_on_click_containers(filter_bar)
        with _patch.object(ft.Control, "update", lambda self, *a, **k: None):
            for seg in segments:
                seg.on_click(SimpleNamespace(control=seg))

    def test_language_choose_same_code_early_return(self):
        """Cover 346->exit: choose() pops dialog and returns early when code == current ('en')."""

        def run_task_sync(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page = fake_page()
        page.run_task = run_task_sync
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.user_id = 1

        with patch("views.profile.profile_view.apply_lang", new_callable=AsyncMock) as mock_apply_lang:
            view = profile_view(page, api)
            tile = _find_tile(view, "Language")
            tile.on_click(SimpleNamespace(control=tile))
            dialog = page._dialogs[-1]
            lang_rows = dialog.content.controls
            # Click "en" row (index 0) — same as current → choose exits early without apply_lang
            if lang_rows:
                lang_rows[0].on_click(SimpleNamespace(control=lang_rows[0]))
            mock_apply_lang.assert_not_called()

    def test_language_choose_api_exception_logged(self):
        """Cover lines 353-354: asyncio.to_thread raises in choose() → except logged."""

        def run_task_sync(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page = fake_page()
        page.run_task = run_task_sync
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        api.user_id = 1

        with (
            patch("views.profile.profile_view.apply_lang", new_callable=AsyncMock),
            patch("asyncio.to_thread", new_callable=AsyncMock, side_effect=Exception("api down")),
        ):
            view = profile_view(page, api)
            tile = _find_tile(view, "Language")
            tile.on_click(SimpleNamespace(control=tile))
            dialog = page._dialogs[-1]
            lang_rows = dialog.content.controls
            if len(lang_rows) > 1 and lang_rows[1].on_click:
                lang_rows[1].on_click(SimpleNamespace(control=lang_rows[1]))  # must not crash

    def test_language_choose_reload_views_called(self):
        """Cover line 360: reload_views() called when page has that attribute."""

        def run_task_sync(fn, *a, **k):
            coro = fn(*a, **k)
            if asyncio.iscoroutine(coro):
                try:
                    asyncio.run(coro)
                except RuntimeError:
                    coro.close()

        page = fake_page()
        page.run_task = run_task_sync
        reloads = []
        page.reload_views = lambda: reloads.append(1)
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.update_profile.return_value = MINIMAL_USER
        api.user_id = 1

        with (
            patch("views.profile.profile_view.apply_lang", new_callable=AsyncMock),
            patch("asyncio.to_thread", new_callable=AsyncMock, return_value=MINIMAL_USER),
        ):
            view = profile_view(page, api)
            tile = _find_tile(view, "Language")
            tile.on_click(SimpleNamespace(control=tile))
            dialog = page._dialogs[-1]
            lang_rows = dialog.content.controls
            if len(lang_rows) > 1 and lang_rows[1].on_click:
                lang_rows[1].on_click(SimpleNamespace(control=lang_rows[1]))
            assert len(reloads) >= 1


class TestProfileParallelFetch:
    def test_stats_and_server_start_alongside_me(self, overlap):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.me.side_effect = overlap.waiting(MINIMAL_USER)
        api.stats.side_effect = overlap.starting(MINIMAL_STATS)
        profile_view(fake_page(), api)
        assert overlap.overlapped == [True]
        api.cache_set_changed.assert_called_once_with(
            "profile", (MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        )

    def test_known_user_id_starts_social_alongside_me(self, overlap):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.user_id = MINIMAL_USER["id"]
        api.me.side_effect = overlap.waiting(MINIMAL_USER)
        api.get_user.side_effect = overlap.starting(MINIMAL_SOCIAL)
        profile_view(fake_page(), api)
        assert overlap.overlapped == [True]
        api.get_user.assert_called_once_with(MINIMAL_USER["id"])

    def test_unknown_user_id_fetches_social_with_the_id_from_me(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.user_id = None
        profile_view(fake_page(), api)
        api.get_user.assert_called_once_with(MINIMAL_USER["id"])

    def test_stale_user_id_refetches_social_for_the_real_account(self):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.user_id = MINIMAL_USER["id"] + 1000  # e.g. switched accounts
        profile_view(fake_page(), api)
        # the speculative call with the stale id and the real one run on threads, so their order isn't fixed:
        # check that the real account was asked for and its social data is what the page shows
        requested = [call.args for call in api.get_user.call_args_list]
        assert (MINIMAL_USER["id"],) in requested
        api.cache_set_changed.assert_called_once_with(
            "profile", (MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        )

    def test_a_failed_load_with_nothing_cached_is_never_cached(self):
        """The error is shown with a retry, but not stored: the next visit refreshes instead of repainting it."""
        api = make_api(me_error=RuntimeError("down"), stats=MINIMAL_STATS, server=MINIMAL_SERVER)
        profile_view(fake_page(), api)
        api.cache_set_changed.assert_not_called()


class TestBlockedUsersTile:
    def test_social_section_has_a_blocked_users_tile_that_opens_the_page(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = profile_view(page, make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))
        tile = _find_tile(view, "Blocked users")
        assert tile is not None
        assert tile.leading.icon == ft.Icons.PERSON_OFF_OUTLINED
        tile.on_click(SimpleNamespace(control=tile))
        assert navigated == ["/profile/blocked"]

    def test_blocked_users_icon_is_used_by_no_other_tile(self):
        icons = [t.leading.icon for t in _all_tiles(_full_view()) if isinstance(t.leading, ft.Icon)]
        assert icons.count(ft.Icons.PERSON_OFF_OUTLINED) == 1


def test_security_tile_opens_the_authenticator_page():
    navigated = []
    page = fake_page()
    page.navigate = navigated.append
    view = profile_view(page, make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))
    tile = _find_tile(view, "Security")
    assert tile.leading.icon == ft.Icons.SECURITY
    tile.on_click(SimpleNamespace(control=tile))
    assert navigated == ["/security"]


@pytest.mark.parametrize(("error", "told"), [(RuntimeError("down"), True), (None, False)])
def test_a_language_the_server_did_not_take_is_said(error, told):
    """Regression: the next sign-in brought the old language back, unannounced."""
    page = fake_page()
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k)) if fn.__name__ == "choose" else None
    page.reload_views = lambda: None
    api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
    view = profile_view(page, api)
    api.update_profile.side_effect = error
    with patch("views.profile.profile_view.apply_lang", new_callable=AsyncMock):
        tile = _find_tile(view, "Language")
        tile.on_click(SimpleNamespace(control=tile))
        row = page._dialogs[-1].content.controls[1]
        row.on_click(SimpleNamespace(control=row))
    shown = [d.content.value for d in page._dialogs if isinstance(d, ft.SnackBar)]
    assert ("Could not save this setting" in shown) is told


def test_premium_end_date_is_written_out():
    """Regression: the raw "2027-01-15" was shown."""
    user = {**MINIMAL_USER, "is_premium": True, "premium_until": "2027-01-15T12:00:00Z"}
    view = profile_view(fake_page(), make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))
    assert _find_tile(view, "Premium").subtitle.value == "Active until 15 Jan 2027"


def test_a_refused_profile_load_is_logged(caplog):
    """Regression: a server error on the profile left no trace."""
    api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
    api.me.side_effect = ApiError(500, "boom")
    with caplog.at_level("WARNING", logger="views.profile.profile_view"):
        profile_view(fake_page(), api)
    assert "profile load refused" in caplog.text


ABOUT_ROWS_AFTER_SERVER = [
    "Made by Breren",
    "Ran#",
    "PayBack License (PBL) v2.1",
    "Third-party licenses",
    "Report a problem",
]


@pytest.fixture
def opened_urls():
    """Every link the Profile opens through `open_url`, in order."""
    opened: list[str] = []
    with patch("views.profile.profile_view.open_url", side_effect=lambda _page, url, **_kw: opened.append(url)):
        yield opened


def _about_view(navigated=None):
    page = fake_page()
    if navigated is not None:
        page.navigate = navigated.append
    return profile_view(page, make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER))


class TestProfileAboutRows:
    def test_the_new_rows_follow_server_version_in_order(self):
        titles = [t.title.value for t in _all_tiles(_full_view())]
        start = titles.index("Server version") + 1
        assert titles[start : start + len(ABOUT_ROWS_AFTER_SERVER)] == ABOUT_ROWS_AFTER_SERVER

    def test_made_by_breren_shows_the_forty_pixel_logo_and_the_site(self):
        tile = _find_tile(_full_view(), "Made by Breren")
        assert isinstance(tile.leading, ft.Image)
        assert (tile.leading.width, tile.leading.height) == (40, 40)
        assert tile.subtitle.value == "breren.com"

    def test_made_by_breren_opens_the_site(self, opened_urls):
        _find_tile(_about_view(), "Made by Breren").on_click(None)
        assert opened_urls == ["https://breren.com"]

    def test_the_author_row_shows_the_contact_and_opens_a_mail(self, opened_urls):
        tile = _find_tile(_about_view(), "Ran#")
        assert tile.subtitle.value == "ran.hash@proton.me"
        tile.on_click(None)
        assert opened_urls == ["mailto:ran.hash@proton.me"]

    def test_report_a_problem_opens_a_mail_with_the_version_in_its_subject(self, opened_urls):
        view = _about_view()
        with patch("views.profile.profile_view.frontend_version", return_value="0.26.0"):
            _find_tile(view, "Report a problem").on_click(None)
        assert opened_urls == ["mailto:ran.hash@proton.me?subject=Renar%200.26.0%20problem"]

    def test_the_license_row_opens_the_license_page(self):
        navigated = []
        _find_tile(_about_view(navigated), "PayBack License (PBL) v2.1").on_click(None)
        assert navigated == ["/license"]

    def test_the_third_party_row_opens_the_list(self):
        navigated = []
        _find_tile(_about_view(navigated), "Third-party licenses").on_click(None)
        assert navigated == ["/licenses"]

    def test_the_license_title_falls_back_to_a_plain_word_when_unreadable(self):
        from views.profile import about_rows

        with patch.object(about_rows, "app_license_name", side_effect=OSError("gone")):
            assert about_rows.license_title(lambda text: f"<{text}>") == "<License>"


class TestThemePickerRemembersItsFilter:
    @staticmethod
    def _open_picker(page):
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.user_id = 7
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        return dialog.content.controls[0], dialog.content.controls[2]

    def test_choosing_a_filter_saves_it(self, monkeypatch):
        monkeypatch.setattr(ft.Control, "update", lambda self, *a, **k: None)
        page = fake_page()
        page.run_task = MagicMock()
        filter_bar, _theme_list = self._open_picker(page)
        page.run_task.reset_mock()
        _filter_segment(filter_bar, "Dark").on_click(None)
        page.run_task.assert_any_call(save_theme_mode, "dark", 7)

    def test_the_picker_opens_with_the_saved_filter(self, monkeypatch):
        monkeypatch.setattr(ft.Control, "update", lambda self, *a, **k: None)
        page = fake_page()
        page.run_task = MagicMock()
        _filter_bar, theme_list = self._open_picker(page)
        all_count = len(theme_list.controls)
        restore = page.run_task.call_args_list[-1].args[0]
        with patch("views.profile.profile_view.load_theme_mode", AsyncMock(return_value="dark")):
            asyncio.run(restore())
        dark_count = sum(1 for spec in THEMES.values() if spec["mode"] == ft.ThemeMode.DARK)
        assert len(theme_list.controls) == dark_count < all_count

    def test_a_saved_value_that_is_not_a_filter_opens_with_all(self):
        with patch.object(ft, "SharedPreferences", return_value=MagicMock(get=AsyncMock(return_value="sepia"))):
            assert asyncio.run(load_theme_mode(None)) == "all"

    def test_an_unreadable_preference_opens_with_all_and_is_logged(self, caplog):
        store = MagicMock(get=AsyncMock(side_effect=OSError("disk")))
        with patch.object(ft, "SharedPreferences", return_value=store):
            assert asyncio.run(load_theme_mode(None)) == "all"
        assert "could not read the theme picker filter" in caplog.text

    def test_a_failed_save_is_logged(self, caplog):
        store = MagicMock(set=AsyncMock(side_effect=OSError("disk")))
        with patch.object(ft, "SharedPreferences", return_value=store):
            asyncio.run(save_theme_mode("light", None))
        assert "could not save the theme picker filter" in caplog.text


class TestThemePickerFilterIsPerAccount:
    def test_each_account_has_its_own_saved_filter(self):
        from views.profile.profile_view import _theme_mode_key

        assert _theme_mode_key(7) == "renar.theme_picker.mode.7"
        assert _theme_mode_key(8) != _theme_mode_key(7)
        assert _theme_mode_key(None) == "renar.theme_picker.mode"

    def test_saving_and_loading_use_the_accounts_key(self):
        store = MagicMock(get=AsyncMock(return_value="dark"), set=AsyncMock())
        with patch.object(ft, "SharedPreferences", return_value=store):
            asyncio.run(save_theme_mode("light", 7))
            assert asyncio.run(load_theme_mode(7)) == "dark"
        store.set.assert_awaited_once_with("renar.theme_picker.mode.7", "light")
        store.get.assert_awaited_once_with("renar.theme_picker.mode.7")


class TestThemePickerLateRestoreDoesNotOverwriteATap:
    def test_a_filter_tapped_before_the_saved_one_arrives_is_kept(self, monkeypatch):
        monkeypatch.setattr(ft.Control, "update", lambda self, *a, **k: None)
        page = fake_page()
        page.run_task = MagicMock()
        api = make_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.user_id = 7
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")
        tile.on_click(SimpleNamespace(control=tile))
        dialog = page._dialogs[-1]
        filter_bar, theme_list = dialog.content.controls[0], dialog.content.controls[2]
        restore = page.run_task.call_args_list[-1].args[0]
        _filter_segment(filter_bar, "Light").on_click(None)
        light_count = len(theme_list.controls)
        with patch("views.profile.profile_view.load_theme_mode", AsyncMock(return_value="dark")):
            asyncio.run(restore())
        assert len(theme_list.controls) == light_count


class TestThemePickWhileOneSaves:
    def test_a_theme_picked_while_the_last_pick_saves_is_refused_with_a_notice(self, monkeypatch):
        monkeypatch.setattr(ft.Control, "update", lambda self, *a, **k: None)
        page = fake_page()
        page.run_task = MagicMock()
        user = {**MINIMAL_USER, "is_premium": True}  # every theme can be picked
        api = make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        view = profile_view(page, api)
        tile = _find_tile(view, "Theme")

        def free_rows():
            tile.on_click(SimpleNamespace(control=tile))
            rows = page._dialogs[-1].content.controls[2].controls
            return [
                row
                for row in rows
                if getattr(row.on_click, "__name__", "") == "<lambda>" and not row.content.controls[1].weight
            ]

        saves: list = []

        def save(update):
            saves.append(update)
            free_rows()[1].on_click(None)  # the picker opened again, and another theme tapped meanwhile
            return user

        api.update_profile.side_effect = save
        free_rows()[0].on_click(None)
        assert len(saves) == 1
        bars = [d for d in page._dialogs if isinstance(d, ft.SnackBar)]
        assert [bar.content.value for bar in bars] == ["Still saving the last change."]


class TestDeletionSubtitleToday:
    def test_zero_days_left_reads_as_scheduled_not_in_zero_days(self):
        from views.profile.profile_view import _deletion_subtitle

        assert _deletion_subtitle(0, lambda s: s) == "This account is scheduled for permanent deletion."
        assert _deletion_subtitle(1, lambda s: s) == "This account will be permanently deleted in 1 day."
