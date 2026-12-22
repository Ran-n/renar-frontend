#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/22 11:33:34.439518

Tests for views/profile/edit_profile_view.py.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs
from tests_support_license import shown_texts

from api_client import ApiClient, ApiError
from api_params import ProfileUpdate
from views.auth.current_account import awaits_confirmation, open_confirm_email, refresh_account
from views.profile.edit_profile_view import edit_profile_view


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.views = []
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    add_dialogs(page)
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
    api.token = None  # no sign-in to keep the answer for: the offline copy has its own tests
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
        view = edit_profile_view(fake_page(), make_api(error=ApiError(500, "The server is busy, please try again")))
        content = view.controls[0]
        assert "The server is busy, please try again" in shown_texts(content)

    def test_401_triggers_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        edit_profile_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view = edit_profile_view(fake_page(), make_api(error=RuntimeError("boom")))
        content = view.controls[0]
        assert "Something went wrong" in shown_texts(content)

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
        rows = [c for c in content.controls if isinstance(c, ft.Row)]
        rows[0].controls[0].value = "renamed"
        btn.on_click(SimpleNamespace(control=btn))
        # only what changed: the untouched email, sent along, is not a wish to keep it
        api.update_profile.assert_called_once_with(ProfileUpdate(username="renamed"))

    def test_save_changes_drops_a_space_the_keyboard_put_in_the_email(self):
        api = make_api()
        view = edit_profile_view(fake_page(), api)
        content = view.controls[0]
        rows = [c for c in content.controls if isinstance(c, ft.Row)]
        rows[1].controls[0].value = "new. one@example.com"
        btn = self._find_save_button(content)
        btn.on_click(SimpleNamespace(control=btn))
        api.update_profile.assert_called_once_with(ProfileUpdate(email="new.one@example.com"))

    def test_saving_nothing_new_sends_nothing(self):
        api = make_api()
        view = edit_profile_view(fake_page(), api)
        btn = self._find_save_button(view.controls[0])
        btn.on_click(SimpleNamespace(control=btn))
        api.update_profile.assert_not_called()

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


class TestEmptyFields:
    """Regression: an emptied field was sent as "nothing to change", and the
    app said Saved."""

    @staticmethod
    def _rows(view):
        return [c for c in view.controls[0].controls if isinstance(c, ft.Row)]

    def test_an_emptied_field_is_not_saved(self):
        api = make_api()
        field, save = self._rows(edit_profile_view(fake_page(), api))[0].controls
        field.value = "   "
        save.on_click(None)
        assert field.error == "Required"
        api.update_profile.assert_not_called()

    def test_typing_again_clears_the_message(self):
        field, save = self._rows(edit_profile_view(fake_page(), make_api()))[0].controls
        field.value = ""
        save.on_click(None)
        field.value = "ana"
        field.on_change(SimpleNamespace(control=field))
        assert field.error is None

    def test_save_changes_refuses_too_and_marks_every_empty_field(self):
        api = make_api()
        view = edit_profile_view(fake_page(), api)
        fields = [row.controls[0] for row in self._rows(view)[:2]]
        for field in fields:
            field.value = ""
        next(c for c in view.controls[0].controls if getattr(c, "tooltip", None) == "Save changes").on_click(None)
        assert [field.error for field in fields] == ["Required", "Required"]
        api.update_profile.assert_not_called()


def test_a_new_photo_keeps_what_is_being_typed():
    """Regression: the repaint put the stored name back in the field."""
    captured: dict = {}
    page = fake_page()
    with (
        patch(
            "views.profile.edit_profile_view.image_file_picker",
            lambda pg, on_pick, on_status, _: captured.setdefault("on_pick", on_pick),
        ),
        patch(
            "views.profile.edit_profile_view.open_position_dialog",
            lambda pg, raw, *, on_confirm, **kw: on_confirm(raw, None),
        ),
    ):
        view = edit_profile_view(page, make_api())
        field = next(c for c in view.controls[0].controls if isinstance(c, ft.Row)).controls[0]
        field.value = "a new name"
        captured["on_pick"](b"image")
    field = next(c for c in view.controls[0].controls if isinstance(c, ft.Row)).controls[0]
    assert field.value == "a new name"


def test_deleting_the_account_says_it_can_be_cancelled():
    """Regression: "There is no undo", although there is a grace period."""
    page = fake_page()
    view = edit_profile_view(page, make_api())
    next(c for c in view.controls[0].controls if isinstance(c, ft.TextButton)).on_click(None)
    assert "you can cancel from your profile" in page._dialogs[-1].content.controls[0].value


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

        # Size reason: over the limits until BACKLOG B63 splits it.
        def fake_image_file_picker(pg, on_pick, on_status, _):
            captured["on_pick"] = on_pick
            captured["on_status"] = on_status
            return ft.Container()

        # Size reason: over the limits until BACKLOG B63 splits it.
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

        # Size reason: over the limits until BACKLOG B63 splits it.
        def fake_image_file_picker(pg, on_pick, on_status, _):
            captured["on_pick"] = on_pick
            return ft.Container()

        # Size reason: over the limits until BACKLOG B63 splits it.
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


class TestPendingEmail:
    PENDING = {**MINIMAL_USER, "email_confirmed": False, "pending_email": "new@example.com"}

    @staticmethod
    def _notice(view):
        return next(
            (
                c
                for c in view.controls[0].controls
                if isinstance(c, ft.Column) and "new@example.com" in c.controls[0].value
            ),
            None,
        )

    def test_no_notice_without_a_pending_change(self):
        assert self._notice(edit_profile_view(fake_page(), make_api())) is None

    def test_enter_the_code_opens_the_code_screen(self):
        page, opened = fake_page(), []
        page.navigate = opened.append
        notice = self._notice(edit_profile_view(page, make_api(self.PENDING)))
        notice.controls[1].controls[0].on_click(None)
        assert opened == ["/confirm-email"]
        assert page._auth_draft["pending_email"] == "new@example.com"

    def test_cancel_sends_the_current_address_alone(self):
        page, api = fake_page(), make_api(self.PENDING)
        api.update_profile.return_value = {**MINIMAL_USER, "email_confirmed": True, "pending_email": None}
        view = edit_profile_view(page, api)
        self._notice(view).controls[1].controls[1].on_click(None)
        api.update_profile.assert_called_once_with(ProfileUpdate(email="test@example.com"))
        assert self._notice(view) is None
        assert awaits_confirmation(page) is False

    def test_a_cancel_that_leaves_the_account_unconfirmed_keeps_the_reminder(self):
        page, api = fake_page(), make_api(self.PENDING)
        api.update_profile.return_value = {**MINIMAL_USER, "email_confirmed": False, "pending_email": None}
        self._notice(edit_profile_view(page, api)).controls[1].controls[1].on_click(None)
        assert awaits_confirmation(page) is True

    def test_a_new_email_shows_as_pending_and_the_field_goes_back(self):
        api = make_api()
        api.update_profile.return_value = dict(self.PENDING)
        view = edit_profile_view(fake_page(), api)
        email_tf, save_icon = [c for c in view.controls[0].controls if isinstance(c, ft.Row)][1].controls
        email_tf.value = "new@example.com"
        save_icon.on_click(None)
        assert email_tf.value == "test@example.com"
        assert self._notice(view) is not None

    def test_a_space_the_keyboard_added_is_not_sent(self):
        api = make_api()
        api.update_profile.return_value = dict(self.PENDING)
        view = edit_profile_view(fake_page(), api)
        email_tf, save_icon = [c for c in view.controls[0].controls if isinstance(c, ft.Row)][1].controls
        email_tf.value = "ana. lopez@example.com "
        save_icon.on_click(None)
        api.update_profile.assert_called_once_with(ProfileUpdate(email="ana.lopez@example.com"))


class TestTheReminderFollowsEditProfile:
    """Regression: Home's reminder kept the account as it was at login."""

    def _saved(self, before, answer):
        page, api = fake_page(), make_api(before)
        refresh_account(page, api)
        api.update_profile.return_value = answer
        TestNewEmailSaved._save(edit_profile_view(page, api), answer["pending_email"])
        open_confirm_email(page)
        return page._auth_draft

    def test_a_replaced_change_is_the_one_opened(self):
        replaced = {**TestPendingEmail.PENDING, "pending_email": "other@example.com"}
        assert self._saved(TestPendingEmail.PENDING, replaced)["pending_email"] == "other@example.com"

    def test_a_started_change_arms_it(self):
        page, api = fake_page(), make_api({**MINIMAL_USER, "email_confirmed": True, "pending_email": None})
        api.update_profile.return_value = dict(TestPendingEmail.PENDING)
        view = edit_profile_view(page, api)
        assert awaits_confirmation(page) is False
        page._email_confirm_dismissed = True  # an earlier one
        TestNewEmailSaved._save(view)
        assert awaits_confirmation(page) is True
        assert page._email_confirm_dismissed is False

    def test_the_days_left_are_those_of_the_last_me(self):
        never = {**MINIMAL_USER, "email_confirmed": False, "pending_email": None, "grace_days_remaining": 4}
        answer = {**TestPendingEmail.PENDING, "grace_days_remaining": None}
        assert self._saved(never, answer)["grace_days_remaining"] == 4

    def test_a_cancelled_change_takes_its_code_away(self):
        page, api = fake_page(), make_api({**TestPendingEmail.PENDING})
        page._persisted_confirm_code = {"sent_at": time.time(), "email": "test@example.com"}
        api.update_profile.return_value = {**MINIMAL_USER, "email_confirmed": False, "pending_email": None}
        TestPendingEmail._notice(edit_profile_view(page, api)).controls[1].controls[1].on_click(None)
        assert page._persisted_confirm_code is None


class TestDaysLeftOnAnOlderServer:
    """Regression: it counts days for a confirmed account too, once the change
    starts, but a save doesn't answer them: the screen said none apply."""

    def _saved(self, *me):
        page, api = fake_page(), make_api()
        api.me.side_effect = [dict(MINIMAL_USER, email_confirmed=True), *me]
        api.update_profile.return_value = dict(TestNewEmailSaved.OLD_SERVER)
        view = edit_profile_view(page, api)
        TestNewEmailSaved._save(view)
        open_confirm_email(page)
        return page, view

    def test_they_are_asked_for(self):
        page, _view = self._saved({**TestNewEmailSaved.OLD_SERVER, "grace_days_remaining": 0})
        assert page._auth_draft["grace_days_remaining"] == 0
        assert page._auth_draft["pending_email"] == "new@example.com"

    def test_a_server_gone_meanwhile_leaves_the_save_as_it_is(self, caplog):
        page, view = self._saved(RuntimeError("gone"))
        assert page._auth_draft["grace_days_remaining"] is None
        assert TestNewEmailSaved._notes(page) == ["A new code has been sent"]
        assert TestPendingEmail._notice(view) is not None
        assert "could not learn the days left" in caplog.text

    def test_a_new_photo_asks_for_them_too(self):
        page, api, picked = fake_page(), make_api({**TestNewEmailSaved.OLD_SERVER, "grace_days_remaining": 3}), {}
        page._pending_email_change = {"user_id": 1, "email": "new@example.com"}
        api.update_profile.return_value = dict(TestNewEmailSaved.OLD_SERVER)
        with patch(
            "views.profile.edit_profile_view.image_file_picker", lambda pg, on_pick, *a: picked.update(on=on_pick)
        ):
            edit_profile_view(page, api)
        with patch(
            "views.profile.edit_profile_view.open_position_dialog", lambda *a, on_confirm, **k: on_confirm(b"x", None)
        ):
            picked["on"](b"x")
        assert api.me.call_count == 2

    def test_a_newer_server_is_not_asked_again(self):
        page, api = fake_page(), make_api()
        api.update_profile.return_value = dict(TestPendingEmail.PENDING)
        TestNewEmailSaved._save(edit_profile_view(page, api))
        api.me.assert_called_once()


class TestNewEmailSaved:
    PENDING = {**MINIMAL_USER, "email_confirmed": False, "pending_email": "new@example.com"}
    # a deployed server that doesn't answer pending_email
    OLD_SERVER = {**MINIMAL_USER, "email_confirmed": False}

    @staticmethod
    def _save(view, text="new@example.com"):
        field, icon = [c for c in view.controls[0].controls if isinstance(c, ft.Row)][1].controls
        field.value = text
        icon.on_click(None)

    @staticmethod
    def _save_all(view, text="new@example.com"):
        [c for c in view.controls[0].controls if isinstance(c, ft.Row)][1].controls[0].value = text
        next(c for c in view.controls[0].controls if getattr(c, "tooltip", None) == "Save changes").on_click(None)

    @staticmethod
    def _notes(page):
        return [d.content.value for d in page._dialogs if isinstance(d, ft.SnackBar)]

    def test_the_code_screen_opens_on_the_code_just_sent(self):
        """Regression: it opened on "Send code", which voids the one sent."""
        page, api = fake_page(), make_api()
        api.update_profile.return_value = dict(self.PENDING)
        view = edit_profile_view(page, api)
        self._save(view)
        TestPendingEmail._notice(view).controls[1].controls[0].on_click(None)
        assert page._persisted_confirm_code["sent_at"] == pytest.approx(time.time(), abs=30)
        assert page._persisted_confirm_code["email"] == "test@example.com"

    def test_a_change_of_anything_else_sends_no_code(self):
        page, api = fake_page(), make_api(self.PENDING)
        api.update_profile.return_value = {**self.PENDING, "username": "other"}
        view = edit_profile_view(page, api)
        field, icon = [c for c in view.controls[0].controls if isinstance(c, ft.Row)][0].controls
        field.value = "other"
        icon.on_click(None)
        assert getattr(page, "_persisted_confirm_code", None) is None
        assert self._notes(page) == ["Saved"]

    @pytest.mark.parametrize("save", ["_save", "_save_all"])
    @pytest.mark.parametrize("answer", [PENDING, OLD_SERVER])
    def test_the_change_is_said_on_every_server(self, save, answer):
        """Regression: an older server's answer put the old address back,
        "Saved", and nothing said a code was waiting."""
        page, api, opened = fake_page(), make_api(), []
        page.navigate = opened.append
        api.update_profile.return_value = dict(answer)
        view = edit_profile_view(page, api)
        getattr(self, save)(view, " New@Example.com ")
        assert TestPendingEmail._notice(view) is not None
        assert self._notes(page) == ["A new code has been sent"]
        assert opened == []

    def test_an_older_servers_change_cannot_be_cancelled(self):
        page, api = fake_page(), make_api()
        api.update_profile.return_value = dict(self.OLD_SERVER)
        view = edit_profile_view(page, api)
        self._save(view)
        assert len(TestPendingEmail._notice(view).controls[1].controls) == 1

    @pytest.mark.parametrize(
        ("later", "shown"),
        [
            ({}, True),
            ({"email_confirmed": True}, False),
            ({"email": "new@example.com"}, False),
            ({"id": 999}, False),
            ({"pending_email": None}, False),
        ],
    )
    def test_the_change_is_remembered_until_it_ends(self, later, shown):
        page, api = fake_page(), make_api()
        api.update_profile.return_value = dict(self.OLD_SERVER)
        self._save(edit_profile_view(page, api))
        view = edit_profile_view(page, make_api({**self.OLD_SERVER, **later}))
        assert (TestPendingEmail._notice(view) is not None) is shown

    def test_the_same_address_in_capitals_is_no_change(self):
        page, api = fake_page(), make_api()
        api.update_profile.return_value = {**MINIMAL_USER, "email_confirmed": True}
        view = edit_profile_view(page, api)
        self._save(view, "Test@Example.com")
        assert not any(
            isinstance(c, ft.Column) and "email changes" in str(c.controls[0].value) for c in view.controls[0].controls
        )
        assert self._notes(page) == []


class TestOnlyCancelSendsTheCurrentEmail:
    """Regression: the current address, saved alone, cancels a pending change:
    the ✓ left enabled beside it did that."""

    @staticmethod
    def _rows(view):
        return [c.controls for c in view.controls[0].controls if isinstance(c, ft.Row)]

    @staticmethod
    def _save_changes(view):
        next(c for c in view.controls[0].controls if getattr(c, "tooltip", None) == "Save changes").on_click(None)

    def _after_save_changes(self):
        api = make_api()
        api.update_profile.return_value = dict(TestPendingEmail.PENDING)
        view = edit_profile_view(fake_page(), api)
        field, icon = self._rows(view)[1]
        field.value = "new@example.com"
        field.on_change(SimpleNamespace(control=field))
        assert icon.disabled is False
        self._save_changes(view)
        api.update_profile.reset_mock()
        return view, api

    def test_the_check_is_off_once_the_change_is_saved(self):
        view, _api = self._after_save_changes()
        field, icon = self._rows(view)[1]
        assert (field.value, icon.disabled) == ("test@example.com", True)

    @pytest.mark.parametrize("text", ["test@example.com", "Test@Example.COM", " test@example.com "])
    @pytest.mark.parametrize("how", ["field", "screen"])
    def test_the_current_address_is_never_saved(self, text, how):
        view, api = self._after_save_changes()
        field, icon = self._rows(view)[1]
        field.value = text
        field.on_change(SimpleNamespace(control=field))
        assert icon.disabled is True
        if how == "field":
            icon.on_click(None)
            assert field.value == "test@example.com"
        else:
            self._save_changes(view)
        api.update_profile.assert_not_called()

    def test_text_not_saved_yet_in_another_row_stays_saveable(self):
        page, api = fake_page(), make_api()
        api.update_profile.return_value = dict(TestPendingEmail.PENDING)
        view = edit_profile_view(page, api)
        name, name_icon = self._rows(view)[0]
        name.value = "someone else"
        email, email_icon = self._rows(view)[1]
        email.value = "new@example.com"
        email_icon.on_click(None)
        assert (name.value, name_icon.disabled) == ("someone else", False)

    def test_a_name_in_other_letters_is_a_change(self):
        api = make_api()
        api.update_profile.return_value = {**MINIMAL_USER, "username": MINIMAL_USER["username"].upper()}
        view = edit_profile_view(fake_page(), api)
        name, icon = self._rows(view)[0]
        name.value = MINIMAL_USER["username"].upper()
        icon.on_click(None)
        api.update_profile.assert_called_once_with(ProfileUpdate(username=MINIMAL_USER["username"].upper()))


class TestAvatarSaveOneAtATime:
    def _view(self, monkeypatch):
        seen = {"opened": 0, "on_confirm": None, "on_pick": None}

        def fake_picker(*args):
            seen["on_pick"] = args[1]
            return ft.Container()

        def fake_position(*args, **kwargs):
            seen["opened"] += 1
            seen["on_confirm"] = kwargs["on_confirm"]

        monkeypatch.setattr("views.profile.edit_profile_view.image_file_picker", fake_picker)
        monkeypatch.setattr("views.profile.edit_profile_view.open_position_dialog", fake_position)
        queued = []
        page = fake_page()
        page.run_thread = lambda fn, *a, **k: queued.append(fn)  # a save waits for its worker, as on a device
        api = make_api()
        edit_profile_view(page, api)
        queued.clear()  # the view's own load is not a save
        return seen, queued, api

    def test_a_second_apply_while_a_save_runs_sends_nothing(self, monkeypatch):
        seen, queued, api = self._view(monkeypatch)
        seen["on_pick"](b"photo")
        seen["on_confirm"](b"photo", None)
        seen["on_confirm"](b"photo", None)
        assert len(queued) == 1
        queued[0]()
        api.update_profile.assert_called_once()

    def test_the_picker_does_not_open_again_while_a_save_runs(self, monkeypatch):
        seen, _queued, _api = self._view(monkeypatch)
        seen["on_pick"](b"photo")
        seen["on_confirm"](b"photo", None)
        seen["on_pick"](b"photo")
        assert seen["opened"] == 1

    def test_a_failed_save_frees_the_picker(self, monkeypatch):
        seen, queued, api = self._view(monkeypatch)
        api.update_profile.side_effect = Exception("boom")
        seen["on_pick"](b"photo")
        seen["on_confirm"](b"photo", None)
        queued.pop()()
        seen["on_confirm"](b"photo", None)
        assert len(queued) == 1
