#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/08/28 16:45:50.777876

Tests for views/profile/edit_profile_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from views.profile.edit_profile_view import edit_profile_view


def fake_page() -> SimpleNamespace:
    dialogs: list = []
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.views = []
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    page.show_dialog = lambda d: dialogs.append(d)
    page.pop_dialog = lambda: dialogs.pop() if dialogs else None
    page._dialogs = dialogs
    return page


MINIMAL_USER = {
    "id": 1,
    "username": "testuser",
    "email": "test@example.com",
    "avatar": None,
    "badge": None,
    "ring_color": None,
    "name_color": None,
    "background": None,
}


def make_api(user=None, error=None) -> MagicMock:
    if user is None:
        user = MINIMAL_USER
    u = dict(user)  # copy so on_field_saved mutations don't pollute the shared constant
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = u
    api.update_profile.return_value = u
    api.request_account_deletion.return_value = None
    return api


class TestEditProfileViewConstruction:
    def test_route_is_edit_profile(self):
        view = edit_profile_view(fake_page(), make_api())
        assert view.route == "/edit-profile"

    def test_appbar_title(self):
        view = edit_profile_view(fake_page(), make_api())
        assert view.appbar.title.value == "Edit profile"

    def test_successful_load_builds_form(self):
        view = edit_profile_view(fake_page(), make_api())
        content = view.controls[0]
        assert len(content.controls) > 3

    def test_api_error_shows_error_text(self):
        view = edit_profile_view(fake_page(), make_api(error=ApiError(500, "server err")))
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "server err" in (c.value or "") for c in content.controls)

    def test_401_triggers_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        edit_profile_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view = edit_profile_view(fake_page(), make_api(error=RuntimeError("boom")))
        content = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Cannot reach server" in (c.value or "") for c in content.controls)

    def test_username_field_pre_filled(self):
        view = edit_profile_view(fake_page(), make_api())
        content = view.controls[0]
        text_fields = []

        def collect_tfs(ctrl):
            if isinstance(ctrl, ft.TextField):
                text_fields.append(ctrl)
            for child in getattr(ctrl, "controls", []) or []:
                collect_tfs(child)
            c = getattr(ctrl, "content", None)
            if c is not None:
                collect_tfs(c)

        for c in content.controls:
            collect_tfs(c)
        usernames = [f for f in text_fields if f.value == "testuser"]
        assert len(usernames) >= 1

    def test_email_field_pre_filled(self):
        view = edit_profile_view(fake_page(), make_api())
        content = view.controls[0]
        text_fields = []

        def collect_tfs(ctrl):
            if isinstance(ctrl, ft.TextField):
                text_fields.append(ctrl)
            for child in getattr(ctrl, "controls", []) or []:
                collect_tfs(child)
            c = getattr(ctrl, "content", None)
            if c is not None:
                collect_tfs(c)

        for c in content.controls:
            collect_tfs(c)
        emails = [f for f in text_fields if f.value == "test@example.com"]
        assert len(emails) >= 1


class TestEditProfileFieldRow:
    def _get_rows_and_fields(self, view):
        content = view.controls[0]
        rows = [c for c in content.controls if isinstance(c, ft.Row)]
        fields = []
        for r in rows:
            for ctrl in r.controls:
                if isinstance(ctrl, ft.TextField):
                    fields.append((ctrl, r))
        return fields

    def test_save_icon_disabled_when_value_matches_stored(self):
        view = edit_profile_view(fake_page(), make_api())
        content = view.controls[0]
        rows = [c for c in content.controls if isinstance(c, ft.Row)]
        for row in rows:
            buttons = [c for c in row.controls if isinstance(c, ft.IconButton)]
            if buttons:
                assert buttons[0].disabled

    def test_on_change_enables_save_icon_when_value_differs(self):
        view = edit_profile_view(fake_page(), make_api())
        content = view.controls[0]
        rows = [c for c in content.controls if isinstance(c, ft.Row)]
        for row in rows:
            tfs = [c for c in row.controls if isinstance(c, ft.TextField)]
            buttons = [c for c in row.controls if isinstance(c, ft.IconButton)]
            if tfs and buttons:
                tf = tfs[0]
                old_value = tf.value
                tf.value = old_value + "_changed"
                tf.on_change(SimpleNamespace(control=tf))
                assert not buttons[0].disabled
                break


class TestEditProfileSave:
    def _find_save_button(self, content):
        for c in content.controls:
            if isinstance(c, ft.IconButton) and c.tooltip == "Save changes":
                return c
        return None

    def test_save_button_calls_update_profile(self):
        page = fake_page()
        api = make_api()
        view = edit_profile_view(page, api)
        content = view.controls[0]
        btn = self._find_save_button(content)
        assert btn is not None
        btn.on_click(SimpleNamespace(control=btn))
        api.update_profile.assert_called()

    def test_field_save_icon_calls_update_profile_for_field(self):
        page = fake_page()
        api = make_api()
        view = edit_profile_view(page, api)
        content = view.controls[0]
        rows = [c for c in content.controls if isinstance(c, ft.Row)]
        for row in rows:
            tfs = [c for c in row.controls if isinstance(c, ft.TextField)]
            btns = [c for c in row.controls if isinstance(c, ft.IconButton)]
            if tfs and btns:
                tfs[0].value = tfs[0].value + "_new"
                btns[0].disabled = False
                btns[0].on_click(SimpleNamespace(control=btns[0]))
                api.update_profile.assert_called()
                break


class TestDeleteAccountDialog:
    def test_delete_account_button_opens_dialog(self):
        page = fake_page()
        view = edit_profile_view(page, make_api())
        content = view.controls[0]
        delete_btn = next(c for c in content.controls if isinstance(c, ft.TextButton))
        delete_btn.on_click(SimpleNamespace(control=delete_btn))
        assert len(page._dialogs) == 1

    def test_delete_with_wrong_username_does_not_call_api(self):
        page = fake_page()
        api = make_api()
        view = edit_profile_view(page, api)
        content = view.controls[0]
        delete_btn = next(c for c in content.controls if isinstance(c, ft.TextButton))
        delete_btn.on_click(SimpleNamespace(control=delete_btn))

        dialog = page._dialogs[-1]
        confirm_tf = dialog.content.controls[1]
        confirm_tf.value = "wrongname"
        confirm_delete_btn = dialog.actions[-1]
        confirm_delete_btn.on_click(SimpleNamespace(control=confirm_delete_btn))
        api.request_account_deletion.assert_not_called()

    def test_delete_with_correct_username_calls_api(self):
        page = fake_page()
        api = make_api()
        view = edit_profile_view(page, api)
        content = view.controls[0]
        delete_btn = next(c for c in content.controls if isinstance(c, ft.TextButton))
        delete_btn.on_click(SimpleNamespace(control=delete_btn))

        dialog = page._dialogs[-1]
        confirm_tf = dialog.content.controls[1]
        confirm_tf.value = "testuser"
        confirm_delete_btn = dialog.actions[-1]
        confirm_delete_btn.on_click(SimpleNamespace(control=confirm_delete_btn))
        api.request_account_deletion.assert_called_once()

    def test_cancel_button_pops_dialog(self):
        page = fake_page()
        view = edit_profile_view(page, make_api())
        content = view.controls[0]
        delete_btn = next(c for c in content.controls if isinstance(c, ft.TextButton))
        delete_btn.on_click(SimpleNamespace(control=delete_btn))

        dialog = page._dialogs[-1]
        cancel_btn = dialog.actions[0]
        cancel_btn.on_click(SimpleNamespace(control=cancel_btn))
        assert len(page._dialogs) == 0


class TestEditProfileAvatarFlow:
    """Cover set_status (82-85), apply_avatar (89-107), and position_avatar (109-110)
    by patching image_file_picker to capture its on_pick callback, then calling it
    directly to trigger the full position → apply → set_status chain."""

    def test_apply_avatar_happy_path(self):
        captured: dict = {}

        def fake_image_file_picker(pg, on_pick, on_status, _):
            captured["on_pick"] = on_pick
            captured["on_status"] = on_status
            return ft.Container()

        def fake_open_position_dialog(pg, raw, *, aspect, on_confirm, _, circular=False, **kw):
            on_confirm(raw, None)  # immediately confirm with no crop

        page = fake_page()
        api = make_api()
        with (
            patch("views.profile.edit_profile_view.image_file_picker", fake_image_file_picker),
            patch("views.profile.edit_profile_view.open_position_dialog", fake_open_position_dialog),
        ):
            edit_profile_view(page, api)

        assert "on_pick" in captured
        # Trigger: position_avatar(raw) → open_position_dialog → apply_avatar → set_status
        captured["on_pick"](b"fake image bytes")
        api.update_profile.assert_called()

    def test_set_status_error_path(self):
        """Cover set_status(error=True) via the on_error callback in apply_avatar."""
        captured: dict = {}

        def fake_image_file_picker(pg, on_pick, on_status, _):
            captured["on_pick"] = on_pick
            return ft.Container()

        def fake_open_position_dialog(pg, raw, *, aspect, on_confirm, _, circular=False, **kw):
            on_confirm(raw, None)

        page = fake_page()
        api = make_api()
        api.update_profile.side_effect = Exception("upload failed")
        with (
            patch("views.profile.edit_profile_view.image_file_picker", fake_image_file_picker),
            patch("views.profile.edit_profile_view.open_position_dialog", fake_open_position_dialog),
        ):
            edit_profile_view(page, api)

        if "on_pick" in captured:
            captured["on_pick"](b"fake image bytes")  # must not crash
