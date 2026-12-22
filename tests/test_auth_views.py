#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/22 12:31:34.653078

Tests for views/auth/auth_views.py.

Covers _save_draft, _set_confirm_reason, _secret_server_field (including
the secret-tap counter and apply_server), _language_selector dialog,
complete_login (all navigation branches), login_view (do_login paths,
field wiring, registration-visibility loading), and register_view
(load_registration_status paths, do_register paths, back button).
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import flet_secure_storage as fss
import httpx
import pytest
from tests_support_account import Question
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError, LoginChallenge
from api_params import ProfileUpdate
from branding.themes import THEMES
from views.auth.auth_views import (
    _ignore_while_busy,
    _language_selector,
    _save_draft,
    _secret_server_field,
    back_to_login,
    complete_login,
    forget_password,
    login_view,
    register_view,
    secret_tap_hint,
)
from views.auth.confirm_code import normalized
from views.auth.current_account import awaits_confirmation, open_confirm_email

_TYPED_PASSWORD = "password"  # what the test types into the field


class FakePage:
    """Real class so branding helpers' WeakKeyDictionary accepts it."""

    def __init__(self):
        self._renar_lang = "en"
        self.theme_mode = ft.ThemeMode.DARK
        self.width = 480
        self.height = 850
        self.web = False
        self.platform = ft.PagePlatform.WINDOWS
        self.update = lambda: None
        self.run_thread = lambda fn, *a, **k: fn(*a, **k)
        self.run_task = lambda fn, *a, **k: None
        self.navigate = lambda route: None
        self.show_dialog = lambda d: None
        self.push_route = lambda route: None
        self.route = "/register"
        self._auth_draft = {}
        self.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))


def make_api(**overrides) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.base_url = "http://localhost:8000"
    api.token = "test-token"
    api.user_id = 1
    api.me.return_value = {
        "language": "en",
        "email_confirmed": True,
        "has_seen_welcome": True,
        "home_on_launch": True,
        "show_original_titles": False,
    }
    api.update_profile.return_value = {}
    api.login.return_value = None
    api.register.return_value = {}
    api.registration_status.return_value = {
        "registration_open": True,
        "invite_only": False,
        "email_confirmation_enabled": True,
    }
    for k, v in overrides.items():
        getattr(api, k).return_value = v
    return api


class _MockSecureStorage:
    async def set(self, key, value):
        pass


def _patch_fss(monkeypatch):
    monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)


class TestSaveDraft:
    def test_creates_auth_draft_if_missing(self):
        page = FakePage()
        del page._auth_draft
        _save_draft(page, "username", "alice")
        assert page._auth_draft == {"username": "alice"}

    def test_uses_existing_auth_draft(self):
        page = FakePage()
        page._auth_draft = {"username": "alice"}
        _save_draft(page, "password", "s3cr3t")
        assert page._auth_draft == {"username": "alice", "password": "s3cr3t"}

    def test_overwrites_existing_key(self):
        page = FakePage()
        page._auth_draft = {"username": "old"}
        _save_draft(page, "username", "new")
        assert page._auth_draft["username"] == "new"


def _ident(text: str) -> str:
    return text


class TestSecretTapHint:
    def test_one_tap_left_to_reveal_says_tap_in_the_singular(self):
        """Regression: the countdown said '1 more taps'."""
        assert secret_tap_hint(1, False, _ident) == "1 more tap to reveal server settings"

    def test_one_tap_left_to_hide_says_tap_in_the_singular(self):
        assert secret_tap_hint(1, True, _ident) == "1 more tap to hide server settings"

    def test_several_taps_left_keep_the_plural(self):
        assert secret_tap_hint(3, False, _ident) == "3 more taps to reveal server settings"
        assert secret_tap_hint(2, True, _ident) == "2 more taps to hide server settings"


class TestSecretServerField:
    def test_server_field_starts_hidden(self):
        page = FakePage()
        server_field, _, _ = _secret_server_field(page, make_api())
        assert server_field.visible is False

    def test_server_field_shows_current_base_url(self):
        page = FakePage()
        api = make_api()
        server_field, _, _ = _secret_server_field(page, api)
        assert server_field.value == api.base_url

    def test_name_tapped_no_hint_before_threshold(self):
        page = FakePage()
        shown: list = []
        page.show_dialog = lambda d: shown.append(d)
        _, name_tapped, _ = _secret_server_field(page, make_api())
        for _ in range(3):
            name_tapped(None)
        assert not shown

    def test_name_tapped_shows_hint_near_threshold(self):
        page = FakePage()
        shown: list = []
        page.show_dialog = lambda d: shown.append(d)
        _, name_tapped, _ = _secret_server_field(page, make_api())
        for _ in range(6):
            name_tapped(None)
        assert shown

    def test_name_tapped_reveals_server_field_at_target(self):
        page = FakePage()
        server_field, name_tapped, _ = _secret_server_field(page, make_api())
        for _ in range(10):
            name_tapped(None)
        assert server_field.visible is True

    def test_name_tapped_hides_server_field_at_close_target(self):
        page = FakePage()
        server_field, name_tapped, _ = _secret_server_field(page, make_api())
        for _ in range(10):
            name_tapped(None)
        assert server_field.visible is True
        for _ in range(5):
            name_tapped(None)
        assert server_field.visible is False

    def test_name_tapped_resets_count_after_timeout(self, monkeypatch):
        import time

        page = FakePage()
        server_field, name_tapped, _ = _secret_server_field(page, make_api())
        monkeypatch.setattr(time, "monotonic", lambda: 0.0)
        for _ in range(9):
            name_tapped(None)
        monkeypatch.setattr(time, "monotonic", lambda: 99.0)
        name_tapped(None)
        assert server_field.visible is False

    def test_on_web_it_never_opens_nor_changes_the_server(self):
        # the calls are made by the web server: any visitor could have pointed
        # it at an address inside its own network
        page, api = FakePage(), make_api()
        page.web = True
        server_field, name_tapped, apply_server = _secret_server_field(page, api)
        for _ in range(10):
            name_tapped(None)
        assert server_field.visible is False
        server_field.value = "http://10.0.0.1"
        asyncio.run(apply_server())
        api.set_base_url.assert_not_called()

    def test_apply_server_noop_when_url_unchanged(self):
        page = FakePage()
        api = make_api()
        original_url = api.base_url
        _, _, apply_server = _secret_server_field(page, api)
        asyncio.run(apply_server())
        assert api.base_url == original_url
        api.set_base_url.assert_not_called()

    def test_apply_server_updates_when_url_changed(self, monkeypatch):
        monkeypatch.setattr("views.auth.auth_views.build_channel", lambda: "source")  # plain http: source only
        page = FakePage()
        api = make_api()
        _, _, apply_server = _secret_server_field(page, api)
        server_field, _, _ = _secret_server_field(page, api)
        server_field.value = "http://192.168.0.50:8000"

        class _MockPrefs:
            async def set(self, key, value):
                pass

        monkeypatch.setattr("views.auth.auth_views.ft.SharedPreferences", _MockPrefs)

        async def _run():
            sf, _, app_server = _secret_server_field(page, api)
            sf.value = "http://192.168.0.50:8000"
            await app_server()

        asyncio.run(_run())
        api.set_base_url.assert_called_once_with("http://192.168.0.50:8000")

    @pytest.mark.parametrize("channel", ["apk", "aab", "windows", "linux", "macos", "web"])
    def test_a_built_copy_refuses_a_plain_http_address(self, monkeypatch, channel):
        page = FakePage()
        api = make_api()
        monkeypatch.setattr("views.auth.auth_views.build_channel", lambda: channel)
        server_field, _, apply_server = _secret_server_field(page, api)
        server_field.value = "http://192.168.0.50:8000"

        assert asyncio.run(apply_server()) is False

        api.set_base_url.assert_not_called()
        assert server_field.error == "Use an https:// address"

    @pytest.mark.parametrize(
        ("channel", "hint"),
        [("source", "e.g. http://192.168.0.50:8000 from your phone"), ("windows", "e.g. https://api.example.org")],
    )
    def test_the_hint_only_suggests_plain_http_in_a_source_checkout(self, monkeypatch, channel, hint):
        monkeypatch.setattr("views.auth.auth_views.build_channel", lambda: channel)
        server_field, _, _ = _secret_server_field(FakePage(), make_api())
        assert server_field.helper == hint

    def test_a_release_build_takes_an_https_address(self, monkeypatch):
        page = FakePage()
        api = make_api()
        monkeypatch.setattr("views.auth.auth_views.build_channel", lambda: "apk")

        class _MockPrefs:
            async def set(self, key, value):
                pass

        monkeypatch.setattr("views.auth.auth_views.ft.SharedPreferences", _MockPrefs)
        server_field, _, apply_server = _secret_server_field(page, api)
        server_field.value = "https://api.example.org"

        assert asyncio.run(apply_server()) is True
        api.set_base_url.assert_called_once_with("https://api.example.org")
        assert server_field.error is None


class TestLanguageSelector:
    def test_returns_text_button(self):
        page = FakePage()
        ctrl = _language_selector(page)
        assert isinstance(ctrl, ft.TextButton)

    def test_open_dialog_shows_language_picker(self):
        page = FakePage()
        dialogs: list = []
        page.show_dialog = dialogs.append
        ctrl = _language_selector(page)
        ctrl.on_click(None)
        assert dialogs

    def test_dialog_has_language_rows(self):
        page = FakePage()
        dialogs: list = []
        page.show_dialog = dialogs.append
        ctrl = _language_selector(page)
        ctrl.on_click(None)
        dialog = dialogs[0]
        assert isinstance(dialog.content, ft.Column)
        assert len(dialog.content.controls) > 0

    def test_dialog_close_button_closes_it(self):
        page = FakePage()
        dialogs = add_dialogs(page)
        ctrl = _language_selector(page)
        ctrl.on_click(None)
        dialog = dialogs[0]
        close_btn = dialog.title.controls[1]
        close_btn.on_click(None)
        assert dialogs == []

    def test_lang_row_click_schedules_choose_task(self):
        page = FakePage()
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
        ctrl = _language_selector(page)
        ctrl.on_click(None)
        dialog = dialogs[0]
        lang_row = dialog.content.controls[0]
        lang_row.on_click(None)
        assert tasks

    def test_choose_different_language_calls_reload(self):
        """choose() with a different lang code calls apply_lang and then reload_views.
        Picks the second language row (gl/Galego, index=1) which is not the current en."""
        page = FakePage()
        page._renar_lang = "en"
        reloaded: list = []
        page.reload_views = lambda: reloaded.append(1)

        async def _run():
            tasks: list = []
            page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
            page.show_dialog = lambda d: None
            dialogs: list = []
            page.show_dialog = dialogs.append
            ctrl = _language_selector(page)
            ctrl.on_click(None)
            gl_row = dialogs[0].content.controls[1]
            gl_row.on_click(None)
            assert tasks
            fn, args = tasks[0]
            await fn(*args)

        asyncio.run(_run())
        assert reloaded

    def test_choose_different_language_without_reload_views(self):
        """choose() with a different lang but no reload_views set — covers 121→exit branch."""
        page = FakePage()
        page._renar_lang = "en"

        async def _run():
            tasks: list = []
            page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
            dialogs: list = []
            page.show_dialog = dialogs.append
            ctrl = _language_selector(page)
            ctrl.on_click(None)
            gl_row = dialogs[0].content.controls[1]
            gl_row.on_click(None)
            fn, args = tasks[0]
            await fn(*args)

        asyncio.run(_run())

    def test_choose_same_language_pops_dialog_only(self):
        """choose() with the current code pops dialog and returns early (118→exit branch)."""
        page = FakePage()
        page._renar_lang = "en"
        dialogs = add_dialogs(page)

        async def _run():
            tasks: list = []
            page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
            ctrl = _language_selector(page)
            ctrl.on_click(None)
            en_row = dialogs[0].content.controls[0]
            en_row.on_click(None)
            fn, args = tasks[0]
            await fn(*args)

        asyncio.run(_run())
        assert dialogs == []


class TestCompleteLogin:
    # Size reason: over the limits until BACKLOG B63 splits it.
    def _run(self, monkeypatch, api=None, user=None, navigate_calls=None):
        page = FakePage()
        if navigate_calls is not None:
            page.navigate = lambda r: navigate_calls.append(r)
        if api is None:
            api = make_api()
        if user is not None:
            api.me.return_value = user
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)

        async def _go():
            await complete_login(page, api)

        asyncio.run(_go())
        return page, api

    def test_has_seen_welcome_true_navigates_home(self, monkeypatch):
        navigated = []
        self._run(monkeypatch, navigate_calls=navigated)
        assert "/home" in navigated

    def test_home_on_launch_false_navigates_library(self, monkeypatch):
        navigated = []
        self._run(
            monkeypatch,
            user={
                "language": "en",
                "email_confirmed": True,
                "has_seen_welcome": True,
                "home_on_launch": False,
                "show_original_titles": False,
            },
            navigate_calls=navigated,
        )
        assert "/library" in navigated

    def test_has_seen_welcome_false_navigates_welcome(self, monkeypatch):
        navigated = []
        self._run(
            monkeypatch,
            user={
                "language": "en",
                "email_confirmed": True,
                "has_seen_welcome": False,
                "home_on_launch": True,
                "show_original_titles": False,
            },
            navigate_calls=navigated,
        )
        assert "/welcome" in navigated

    def test_email_unconfirmed_sets_pending_banner(self, monkeypatch):
        page = FakePage()
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        api = make_api()
        api.me.return_value = {
            "language": "en",
            "email_confirmed": False,
            "has_seen_welcome": True,
            "home_on_launch": True,
            "show_original_titles": False,
            "grace_days_remaining": 5,
            "email": "u@example.com",
        }
        page._auth_draft = {"username": "alice", "password": "pw"}
        asyncio.run(complete_login(page, api))
        assert awaits_confirmation(page) is True

    def test_language_mismatch_calls_update_profile(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page._renar_lang = "es"
        api = make_api()
        api.me.return_value = {
            "language": "en",
            "email_confirmed": True,
            "has_seen_welcome": True,
            "home_on_launch": True,
            "show_original_titles": False,
        }
        asyncio.run(complete_login(page, api))
        api.update_profile.assert_called_with(ProfileUpdate(language="es"))

    def test_language_sync_exception_still_navigates(self, monkeypatch):
        navigated = []
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page._renar_lang = "es"
        page.navigate = lambda r: navigated.append(r)
        api = make_api()
        api.me.return_value = {
            "language": "en",
            "email_confirmed": True,
            "has_seen_welcome": True,
            "home_on_launch": True,
            "show_original_titles": False,
        }
        api.update_profile.side_effect = RuntimeError("sync failed")
        asyncio.run(complete_login(page, api))
        assert "/home" in navigated

    def test_clears_auth_draft(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page._auth_draft = {"username": "alice", "password": "pw"}
        api = make_api()
        asyncio.run(complete_login(page, api))
        assert page._auth_draft == {}

    REMINDED = {
        "id": 3,
        "username": "alice",
        "language": "en",
        "email": "old@example.com",
        "email_confirmed": False,
        "grace_days_remaining": 5,
        "has_seen_welcome": True,
    }

    def _signed_in(self, monkeypatch, user, page=None):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = page or FakePage()
        page._auth_draft = {"username": "alice", "password": "pw"}
        api = make_api()
        api.me.return_value = user
        asyncio.run(complete_login(page, api))
        return page

    def test_the_reminder_opens_the_code_screen_without_the_password(self, monkeypatch):
        page, navigated = self._signed_in(monkeypatch, self.REMINDED), []
        page.navigate = navigated.append
        open_confirm_email(page)
        assert navigated == ["/confirm-email"]
        assert page._auth_draft == {
            "username": "alice",
            "email": "old@example.com",
            "confirm_reason": "login_reminder",
            "grace_days_remaining": 5,
            "pending_email": None,
        }

    def test_an_older_servers_change_survives_signing_in_again(self, monkeypatch):
        page = FakePage()
        page._pending_email_change = {"user_id": 3, "email": "new@example.com"}
        open_confirm_email(self._signed_in(monkeypatch, self.REMINDED, page))
        assert page._auth_draft["pending_email"] == "new@example.com"

    def test_what_was_asked_before_signing_in_is_not_remembered(self, monkeypatch):
        """With a leftover token, perhaps of another account."""
        page, api, other = FakePage(), make_api(), {"id": 9, "email_confirmed": False}
        signing_in = Question(page, other)

        class _Storage:
            async def set(self, key, value):
                signing_in.answer()

        monkeypatch.setattr(fss, "SecureStorage", _Storage)
        api.me.side_effect = ApiError(500, "no")
        with pytest.raises(ApiError):
            asyncio.run(complete_login(page, api))
        assert awaits_confirmation(page) is False

    def test_the_reminder_goes_once_confirmed(self, monkeypatch):
        """Regression: confirming with a session left it up until the next start."""
        page = self._signed_in(monkeypatch, self.REMINDED)
        self._signed_in(monkeypatch, {**self.REMINDED, "email_confirmed": True}, page)
        assert awaits_confirmation(page) is False


class TestLoginView:
    def _build(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        view = login_view(page, api)
        return view, page, api

    def _get_form(self, view) -> ft.Column:
        return view.controls[0].content.controls[0].content

    def _get_username(self, view) -> ft.TextField:
        return self._get_form(view).controls[4]

    def _get_password(self, view) -> ft.TextField:
        return self._get_form(view).controls[5]

    def _get_error(self, view) -> ft.Text:
        return self._get_form(view).controls[7]

    def _get_login_button(self, view):
        return self._get_form(view).controls[9].controls[0]

    def _get_register_link(self, view):
        return self._get_form(view).controls[10]

    def test_route_is_login(self):
        view, _, _ = self._build()
        assert view.route == "/login"

    def test_form_has_username_and_password_fields(self):
        view, _, _ = self._build()
        form = self._get_form(view)
        tf_fields = [c for c in form.controls if isinstance(c, ft.TextField)]
        assert len(tf_fields) >= 2

    def test_register_link_navigates_to_register(self):
        view, page, _ = self._build()
        navigated = []
        page.navigate = navigated.append
        self._get_register_link(view).on_click(None)
        assert "/register" in navigated

    def test_do_login_empty_fields_shows_error(self, monkeypatch):
        view, page, api = self._build()
        error = self._get_error(view)
        asyncio.run(self._get_login_button(view).on_click(None))
        assert error.visible is True
        api.login.assert_not_called()

    def test_do_login_success_calls_complete_login(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        navigated = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page.navigate = navigated.append
        api = make_api()
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "password"
        asyncio.run(self._get_login_button(view).on_click(None))
        api.login.assert_called_once()
        assert "/home" in navigated

    @pytest.mark.parametrize(
        ("typed", "sent"), [(" ana. lopez@example.com", "ana.lopez@example.com"), (" ana lopez ", "ana lopez")]
    )
    def test_login_cleans_an_address_but_keeps_a_space_inside_a_username(self, monkeypatch, typed, sent):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page.navigate = lambda route: None
        api = make_api()
        view = login_view(page, api)
        self._get_username(view).value = typed
        self._get_password(view).value = "password"
        asyncio.run(self._get_login_button(view).on_click(None))
        assert api.login.call_args.args[0] == sent

    def test_do_login_email_not_confirmed_navigates_to_confirm(self, monkeypatch):
        navigated = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page.navigate = navigated.append
        api = make_api()
        api.login.side_effect = ApiError(403, "email_not_confirmed")
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "password"
        asyncio.run(self._get_login_button(view).on_click(None))
        assert "/confirm-email" in navigated

    @pytest.mark.parametrize(
        ("detail", "route"), [("code_required", "/login/code"), ("authenticator_required", "/login/authenticator")]
    )
    def test_do_login_challenge_opens_the_authenticator_step(self, detail, route):
        navigated, kept = [], {}
        page = FakePage()
        page.navigate = navigated.append
        page.session = SimpleNamespace(store=SimpleNamespace(set=kept.__setitem__, get=kept.get))
        api = make_api()
        api.login.side_effect = LoginChallenge(401, detail, "ch-1")
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "password"
        asyncio.run(self._get_login_button(view).on_click(None))
        assert navigated == [route]
        assert kept == {"login_challenge": "ch-1"}
        assert self._get_error(view).visible is False

    @pytest.mark.parametrize(("typed", "email"), [("alice", ""), ("a@example.com", "a@example.com")])
    def test_a_blocked_login_takes_no_address_from_the_register_form(self, typed, email):
        page = FakePage()
        page._auth_draft = {"username": "other", "email": "other@example.com", "pending_email": "x@example.com"}
        api = make_api()
        api.login.side_effect = ApiError(403, "email_not_confirmed")
        view = login_view(page, api)
        self._get_username(view).value = typed
        self._get_password(view).value = _TYPED_PASSWORD
        asyncio.run(self._get_login_button(view).on_click(None))
        assert page._auth_draft == {
            "confirm_reason": "login_blocked",
            "username": typed,
            "password": _TYPED_PASSWORD,
            "email": email,
        }

    def test_a_mistyped_password_keeps_what_was_typed(self):
        page = FakePage()
        page._auth_draft = {"username": "alice", "password": "wrong"}
        api = make_api()
        api.login.side_effect = ApiError(401, "Incorrect username or password")
        view = login_view(page, api)
        asyncio.run(self._get_login_button(view).on_click(None))
        assert page._auth_draft == {"username": "alice", "password": "wrong"}
        api.logout.assert_not_called()

    def test_do_login_429_shows_rate_limit_error(self, monkeypatch):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.login.side_effect = ApiError(429, "Too many attempts")
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "pw"
        asyncio.run(self._get_login_button(view).on_click(None))
        error = self._get_error(view)
        assert "Too many attempts" in error.value or error.visible is True

    def test_do_login_403_shows_blocked_error(self, monkeypatch):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.login.side_effect = ApiError(403, "Access blocked")
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "pw"
        asyncio.run(self._get_login_button(view).on_click(None))
        error = self._get_error(view)
        assert error.visible is True

    def test_do_login_other_api_error_shows_detail(self, monkeypatch):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.login.side_effect = ApiError(500, "The server is busy, please try again")
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "pw"
        asyncio.run(self._get_login_button(view).on_click(None))
        assert "The server is busy, please try again" in self._get_error(view).value

    def test_do_login_exception_shows_unreachable_message(self, monkeypatch):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.login.side_effect = httpx.ConnectError("network down")
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "pw"
        asyncio.run(self._get_login_button(view).on_click(None))
        error = self._get_error(view)
        assert error.visible is True
        assert "Cannot reach server" in error.value

    def test_do_login_exception_with_server_visible_shows_url(self, monkeypatch):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.login.side_effect = httpx.ConnectError("network down")
        view = login_view(page, api)
        server_field = self._get_form(view).controls[6]
        server_field.visible = True
        self._get_username(view).value = "alice"
        self._get_password(view).value = "pw"
        asyncio.run(self._get_login_button(view).on_click(None))
        error = self._get_error(view)
        assert api.base_url in error.value

    def test_password_on_submit_triggers_login(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        navigated = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page.navigate = navigated.append
        api = make_api()
        view = login_view(page, api)
        self._get_username(view).value = "alice"
        self._get_password(view).value = "password"
        asyncio.run(self._get_password(view).on_submit(None))
        api.login.assert_called_once()

    def test_registration_visibility_hides_register_link(self, monkeypatch):
        """load_registration_visibility hides register_link if registration closed."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {"registration_open": False}
        view = login_view(page, api)
        register_link = self._get_register_link(view)
        assert register_link.visible is True
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert register_link.visible is False

    def test_registration_visibility_error_keeps_link_visible(self, monkeypatch):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.side_effect = RuntimeError("unreachable")
        view = login_view(page, api)
        register_link = self._get_register_link(view)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert register_link.visible is True

    def test_registration_visibility_open_keeps_link_visible(self, monkeypatch):
        """When registration_open=True the link stays visible (branch 323→exit)."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {"registration_open": True}
        view = login_view(page, api)
        register_link = self._get_register_link(view)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert register_link.visible is True

    def test_drafts_restored_on_rebuild(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._auth_draft = {"username": "alice", "password": "secret"}
        api = make_api()
        view = login_view(page, api)
        assert self._get_username(view).value == "alice"
        assert self._get_password(view).value == "secret"

    def test_language_selector_rendered_in_overlay(self):
        view, _, _ = self._build()
        outer_stack = view.controls[0].content
        assert len(outer_stack.controls) == 2

    def test_name_tapped_gesture_detector_wired(self):
        view, _, _ = self._build()
        form = self._get_form(view)
        gesture = form.controls[1]
        assert isinstance(gesture, ft.GestureDetector)
        assert gesture.on_tap is not None


class TestRegisterView:
    def _build(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        view = register_view(page, api)
        return view, page, api

    def _get_form(self, view) -> ft.Column:
        return view.controls[0].content.controls[0].content

    def _get_username(self, view) -> ft.TextField:
        return self._get_form(view).controls[4]

    def _get_email(self, view) -> ft.TextField:
        return self._get_form(view).controls[6]

    def _get_password(self, view) -> ft.TextField:
        return self._get_form(view).controls[7]

    def _get_invite_code(self, view) -> ft.TextField:
        return self._get_form(view).controls[8]

    def _get_consent(self, view) -> ft.Row:
        return self._get_form(view).controls[11]

    def _get_error(self, view) -> ft.Text:
        return self._get_form(view).controls[12]

    def _get_register_button(self, view):
        return self._get_form(view).controls[14].controls[0]

    def _get_back_button(self, view):
        return self._get_form(view).controls[15]

    def _tick(self, view, value: bool = True) -> None:
        checkbox = self._get_consent(view).controls[0]
        checkbox.value = value
        checkbox.on_change(None)

    def test_route_is_register(self):
        view, _, _ = self._build()
        assert view.route == "/register"

    def test_back_button_navigates_to_login(self):
        view, page, _ = self._build()
        navigated = []
        page.navigate = navigated.append
        self._get_back_button(view).on_click(None)
        assert "/login" in navigated

    def test_do_register_empty_fields_shows_error(self):
        view, page, api = self._build()
        asyncio.run(self._get_register_button(view).on_click(None))
        assert self._get_error(view).visible is True
        api.register.assert_not_called()

    def test_do_register_unresolved_turnstile_shows_error(self, monkeypatch):
        class _UnresolvedTurnstile:
            resolved = False
            token = None
            control = ft.Container(visible=False)
            on_resolve = None

            def __init__(self, *a, **k):
                pass

        monkeypatch.setattr("views.auth.auth_views.TurnstileField", _UnresolvedTurnstile)
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        view = register_view(page, api)
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert self._get_error(view).visible is True

    @pytest.mark.parametrize("failure", [ApiError(400, "Username already taken"), RuntimeError("down")])
    def test_a_failed_sign_up_renews_the_verification(self, monkeypatch, failure):
        """Regression: the spent single-use token was sent again, so every
        further attempt was refused until the screen was reopened."""
        renewed = []

        class _Turnstile:
            resolved = True
            token = "spent"
            control = ft.Container(visible=False)

            def __init__(self, *a, **k):
                pass

            async def renew(self):
                renewed.append(True)

        monkeypatch.setattr("views.auth.auth_views.TurnstileField", _Turnstile)
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.register.side_effect = failure
        view = register_view(page, api)
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert renewed == [True]
        assert self._get_error(view).visible is True

    def test_do_register_success_with_confirmation_navigates(self, monkeypatch):
        navigated = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page.navigate = navigated.append
        api = make_api()
        view = register_view(page, api)
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert "/confirm-email" in navigated
        assert page._persisted_confirm_code["email"] == normalized(self._get_email(view).value)
        assert page._auth_draft["confirm_reason"] == "register"

    def test_do_register_success_without_confirmation_completes_login(self, monkeypatch):
        """email_confirmation_enabled=False → api.login then complete_login (lines 475-476)."""
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        navigated: list = []
        page = FakePage()
        page.navigate = navigated.append

        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))

        api = make_api()
        api.registration_status.return_value = {
            "registration_open": True,
            "invite_only": False,
            "email_confirmation_enabled": False,
        }
        view = register_view(page, api)

        for fn, a, k in list(tasks):
            asyncio.run(fn(*a, **k))
        tasks.clear()

        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))

        api.login.assert_called_once()
        assert any(r in navigated for r in ["/home", "/library", "/welcome"])

    def test_do_register_api_error_shows_detail(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.register.side_effect = ApiError(400, "Username already taken")
        view = register_view(page, api)
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert "Username already taken" in self._get_error(view).value

    def test_do_register_exception_shows_unreachable(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.register.side_effect = httpx.ConnectError("network down")
        view = register_view(page, api)
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        error = self._get_error(view)
        assert error.visible is True
        assert "Cannot reach server" in error.value

    def test_load_status_shows_invite_code_when_invite_only(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {
            "registration_open": True,
            "invite_only": True,
            "email_confirmation_enabled": True,
        }
        view = register_view(page, api)
        invite_code = self._get_invite_code(view)
        assert invite_code.visible is False
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert invite_code.visible is True

    def test_load_status_closed_disables_form(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {
            "registration_open": False,
            "invite_only": False,
            "email_confirmation_enabled": True,
        }
        view = register_view(page, api)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert self._get_username(view).disabled is True

    def test_load_status_error_keeps_form_enabled(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.side_effect = RuntimeError("unreachable")
        view = register_view(page, api)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert self._get_username(view).disabled is False

    def test_load_status_with_turnstile_key_configures_field(self, monkeypatch):
        """load_registration_status calls turnstile.configure() when turnstile_site_key present."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {
            "registration_open": True,
            "invite_only": False,
            "email_confirmation_enabled": True,
            "turnstile_site_key": "0x4AAAAA",
        }
        api.create_turnstile_session.side_effect = RuntimeError("fail")
        register_view(page, api)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))

    def test_invite_code_required_when_visible(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {
            "registration_open": True,
            "invite_only": True,
            "email_confirmation_enabled": True,
        }
        view = register_view(page, api)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert self._get_error(view).visible is True

    def test_language_selector_in_overlay(self):
        view, _, _ = self._build()
        outer_stack = view.controls[0].content
        assert len(outer_stack.controls) == 2

    def test_consent_starts_unticked_and_register_disabled(self):
        view, _, _ = self._build()
        checkbox, label = self._get_consent(view).controls
        assert checkbox.value is False
        button = self._get_register_button(view)
        assert button.disabled is True and button.opacity == 0.5
        assert [span.text for span in label.spans] == [
            "I'm 14 or older and I accept the ",
            "Terms of Service",
            " and the ",
            "Privacy Policy",
        ]

    def test_ticking_consent_enables_register_and_unticking_disables_it(self):
        view, _, _ = self._build()
        button = self._get_register_button(view)
        self._tick(view)
        assert button.disabled is False and button.opacity == 1
        self._tick(view, False)
        assert button.disabled is True

    def test_consent_links_open_the_terms_and_privacy_pages(self, monkeypatch):
        opened = []
        monkeypatch.setattr("views.auth.consent_field.open_url", lambda page, url: opened.append(url))
        view, _, _ = self._build()
        spans = self._get_consent(view).controls[1].spans
        spans[1].on_click(None)
        spans[3].on_click(None)
        assert opened == ["https://renar.app/terms/", "https://renar.app/privacy/"]

    def test_register_without_consent_shows_error_and_sends_nothing(self):
        view, _, api = self._build()
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        asyncio.run(self._get_register_button(view).on_click(None))
        error = self._get_error(view)
        assert error.visible is True
        assert "Tick the box" in error.value
        api.register.assert_not_called()

    def test_register_sends_the_consent(self):
        view, _, api = self._build()
        self._get_username(view).value = "alice"
        self._get_email(view).value = "a@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert api.register.call_args.args[0].accepts_terms is True

    def test_register_drops_a_space_the_keyboard_put_in_the_email(self):
        view, _, api = self._build()
        self._get_username(view).value = "alice"
        self._get_email(view).value = " ana. lopez@example.com"
        self._get_password(view).value = "password1"
        self._tick(view)
        asyncio.run(self._get_register_button(view).on_click(None))
        assert api.register.call_args.args[0].email == "ana.lopez@example.com"
        assert self._get_email(view).value == "ana.lopez@example.com"

    def test_consent_is_not_saved_in_the_draft(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        view = register_view(page, make_api())
        self._tick(view)
        rebuilt = register_view(page, make_api())
        assert self._get_consent(rebuilt).controls[0].value is False

    def test_closed_registration_keeps_register_disabled_after_ticking(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        api = make_api()
        api.registration_status.return_value = {"registration_open": False}
        view = register_view(page, api)
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        self._tick(view)
        assert self._get_register_button(view).disabled is True
        assert self._get_consent(view).controls[0].disabled is True

    def test_consent_links_follow_the_app_language(self, monkeypatch):
        opened = []
        monkeypatch.setattr("views.auth.consent_field.open_url", lambda page, url: opened.append(url))
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._renar_lang = "es"
        view = register_view(page, make_api())
        spans = self._get_consent(view).controls[1].spans
        assert spans[0].text == "Tengo 14 años o más y acepto los "
        spans[1].on_click(None)
        spans[3].on_click(None)
        assert opened == ["https://renar.app/es/terms/", "https://renar.app/es/privacy/"]


@pytest.mark.parametrize("build", [login_view, register_view])
def test_signed_out_screens_keep_clear_of_the_system_bars(build):
    """Regression: the language button lay under Android's status bar."""
    page = FakePage()
    page.run_task = lambda fn, *a, **k: None
    safe = build(page, make_api()).controls[0]
    assert isinstance(safe, ft.SafeArea)
    assert safe.expand is True and safe.content.expand is True
    assert safe.avoid_intrusions_top and safe.avoid_intrusions_bottom


class TestSignedOutViewBackground:
    """Sign in and create account paint the background of the Gruvbox look on screen, the same on a cold start and
    after a switch (items 41 and 60)."""

    def _page(self, theme):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._renar_theme = theme
        page.theme_mode = THEMES[theme]["mode"]
        return page

    def test_login_view_paints_the_dark_gruvbox_background(self):
        view = login_view(self._page("gruvbox"), make_api())
        assert view.bgcolor == THEMES["gruvbox"]["bgcolor"]

    def test_register_view_paints_the_light_gruvbox_background(self):
        view = register_view(self._page("gruvbox_light"), make_api())
        assert view.bgcolor == THEMES["gruvbox_light"]["bgcolor"]


class TestSignInTidying:
    """Regressions: a failure after a right password is shown for what failed (not as
    "cannot reach"), and leaving the sign-in flow keeps the name as typed but not the
    password."""

    def test_a_failed_sign_in_after_the_token_shows_its_own_reason(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        api = make_api()
        api.me.side_effect = ApiError(500, "The server is busy, please try again")
        view = login_view(page, api)
        form = view.controls[0].content.controls[0].content
        form.controls[4].value = "alice"
        form.controls[5].value = "password"
        asyncio.run(form.controls[9].controls[0].on_click(None))
        error = form.controls[7]
        assert error.visible is True
        assert error.value == "The server is busy, please try again"

    def test_leaving_the_flow_keeps_the_name_and_drops_the_password(self):
        page = FakePage()
        navigated = []
        page.navigate = navigated.append
        page._auth_draft = {"username": "alice", "password": "pw"}
        back_to_login(page)
        assert page._auth_draft == {"username": "alice"}
        assert navigated == ["/login"]

    def test_forgetting_the_password_without_a_draft_is_harmless(self):
        page = FakePage()
        del page._auth_draft
        forget_password(page)
        assert not hasattr(page, "_auth_draft")


def _slow_login(*_args):
    # a real request takes time: the first tap is still in flight when the second one arrives
    time.sleep(0.05)


class TestDoubleSubmit:
    def _form(self, monkeypatch, api):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        view = login_view(page, api)
        form = view.controls[0].content.controls[0].content
        form.controls[4].value = "alice"
        form.controls[5].value = "password"
        return form

    def test_a_second_tap_while_the_sign_in_runs_sends_nothing(self, monkeypatch):
        api = make_api()
        api.login.side_effect = _slow_login
        login = self._form(monkeypatch, api).controls[9].controls[0]

        async def both():
            await asyncio.gather(login.on_click(None), login.on_click(None))

        asyncio.run(both())
        api.login.assert_called_once()

    def test_a_server_refused_before_the_sign_in_frees_the_form(self, monkeypatch):
        refused = AsyncMock(return_value=False)
        monkeypatch.setattr(
            "views.auth.auth_views._secret_server_field",
            lambda page, api: (ft.TextField(), lambda: None, refused),
        )
        api = make_api()
        form = self._form(monkeypatch, api)
        login = form.controls[9].controls[0]
        asyncio.run(login.on_click(None))
        refused.assert_awaited_once()
        api.login.assert_not_called()
        assert login.disabled is False
        assert form.controls[4].disabled is False

    def test_a_guarded_handler_is_not_called_while_its_form_is_busy(self):
        calls = []

        async def handler(e):
            calls.append(e)

        overlay = SimpleNamespace(visible=True)
        guarded = _ignore_while_busy(handler, overlay)
        asyncio.run(guarded("first"))
        overlay.visible = False
        asyncio.run(guarded("second"))
        assert calls == ["second"]
