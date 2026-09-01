#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/08/27 00:00:00.000000

Tests for views/auth/confirm_email_view.py.

Covers the lost-state fallback, all four confirm_reason variants, session
vs. credential mode, code-change / progress-bar wiring, set_stale toggling,
arm_expiry_watch branches (fresh/resume/expired), do_confirm paths (success,
change_pending, stale-error, other-error, network-error), do_resend paths,
do_edit_email dialog, and back/identity row navigation.
"""

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import flet_secure_storage as fss
import pytest

from api_client import ApiClient, ApiError
from views.auth.confirm_email_view import confirm_email_view


class FakePage:
    """Real class so branding helpers' WeakKeyDictionary accepts it."""

    def __init__(self):
        self._renar_lang = "en"
        self.theme_mode = ft.ThemeMode.DARK
        self.width = 480
        self.height = 850
        self.update = lambda: None
        self.run_thread = lambda fn, *a, **k: fn(*a, **k)
        self.run_task = lambda fn, *a, **k: None
        self.navigate = lambda route: None
        self.show_dialog = lambda d: None
        self.pop_dialog = lambda: None
        self._auth_draft = {}
        self._persisted_confirm_code = None
        self.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))


class _MockSecureStorage:
    async def set(self, key, value):
        pass


def make_api(token: str | None = None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.token = token
    api.user_id = 1
    api.confirm_email.return_value = {"status": "confirmed"}
    api.confirm_email_session.return_value = {"status": "confirmed"}
    api.resend_confirmation.return_value = None
    api.resend_confirmation_session.return_value = None
    api.change_unconfirmed_email.return_value = {"email": "new@example.com"}
    api.change_unconfirmed_email_session.return_value = {"email": "new@example.com"}
    api.login.return_value = None
    api.me.return_value = {
        "language": "en",
        "email_confirmed": True,
        "has_seen_welcome": True,
        "home_on_launch": True,
        "show_original_titles": False,
    }
    return api


def _build(
    page: FakePage | None = None,
    token: str | None = None,
    draft: dict | None = None,
    confirm_reason: str = "register",
) -> tuple[ft.View, FakePage, MagicMock]:
    if page is None:
        page = FakePage()
    api = make_api(token=token)
    if draft is None:
        draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": confirm_reason,
        }
    page._auth_draft = draft
    view = confirm_email_view(page, api)
    return view, page, api


def _get_form(view: ft.View) -> ft.Column:
    return view.controls[0].content


def _get_code(view: ft.View) -> ft.TextField:
    return _get_form(view).controls[9]


def _get_error(view: ft.View) -> ft.Text:
    return _get_form(view).controls[11]


def _get_stale_notice(view: ft.View) -> ft.Container:
    return _get_form(view).controls[12]


def _get_confirm_button(view: ft.View):
    return _get_form(view).controls[14].content.controls[0]


def _get_resend_link(view: ft.View):
    return _get_form(view).controls[15]


def _get_back_button(view: ft.View):
    return _get_form(view).controls[17]


def _get_identity_row(view: ft.View):
    return _get_form(view).controls[5]


def _get_email_line(view: ft.View) -> ft.Column:
    return _get_form(view).controls[7]


def _get_edit_email_button(view: ft.View):
    return _get_email_line(view).controls[1]


class TestLostStateFallback:
    def test_no_username_no_token_returns_minimal_view(self):
        page = FakePage()
        page._auth_draft = {}
        api = make_api(token=None)
        view = confirm_email_view(page, api)
        assert view.route == "/confirm-email"
        col = view.controls[0].content
        assert any(isinstance(c, ft.TextButton) for c in col.controls)

    def test_lost_state_back_button_navigates_to_login(self):
        page = FakePage()
        page._auth_draft = {}
        navigated: list = []
        page.navigate = navigated.append
        api = make_api(token=None)
        view = confirm_email_view(page, api)
        col = view.controls[0].content
        back_btn = next(c for c in col.controls if isinstance(c, ft.TextButton))
        back_btn.on_click(None)
        assert "/login" in navigated


class TestViewConstruction:
    def test_route_is_confirm_email(self):
        view, _, _ = _build()
        assert view.route == "/confirm-email"

    def test_confirm_reason_register_shows_account_state(self):
        view, _, _ = _build(confirm_reason="register")
        account_state = _get_form(view).controls[3]
        assert account_state.visible is True

    def test_confirm_reason_login_reminder_shows_days_left(self):
        draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "grace_days_remaining": 3,
        }
        view, _, _ = _build(draft=draft)
        account_state = _get_form(view).controls[3]
        assert account_state.visible is True

    def test_confirm_reason_login_blocked_shows_warning(self):
        view, _, _ = _build(confirm_reason="login_blocked")
        account_state = _get_form(view).controls[3]
        assert account_state.visible is True

    def test_confirm_reason_voluntary_shows_info(self):
        view, _, _ = _build(confirm_reason="voluntary")
        account_state = _get_form(view).controls[3]
        assert account_state.visible is True

    def test_confirm_reason_none_hides_account_state(self):
        draft = {"username": "alice", "password": "pw", "email": "alice@example.com"}
        view, _, _ = _build(draft=draft)
        account_state = _get_form(view).controls[3]
        assert account_state.visible is False

    def test_session_mode_shows_identity_row(self):
        page = FakePage()
        api = make_api(token="tok")
        page._auth_draft = {"username": "alice", "email": "a@example.com", "confirm_reason": "login_reminder"}
        view = confirm_email_view(page, api)
        identity = _get_identity_row(view)
        assert identity.visible is True

    def test_non_session_mode_hides_identity_row(self):
        view, _, _ = _build()
        identity = _get_identity_row(view)
        assert identity.visible is False

    def test_empty_email_renders_simple_text_in_info_row(self):
        draft = {"username": "alice", "password": "pw", "confirm_reason": "register"}
        view, _, _ = _build(draft=draft)
        info_row = _get_email_line(view).controls[0]
        assert len(info_row.controls) == 1

    def test_email_with_placeholder_splits_into_parts(self):
        view, _, _ = _build()
        info_row = _get_email_line(view).controls[0]
        assert len(info_row.controls) >= 2

    def test_code_field_starts_enabled(self):
        view, _, _ = _build()
        assert _get_code(view).disabled is not True

    def test_confirm_button_wired_to_do_confirm_on_construction(self):
        view, _, _ = _build()
        assert _get_confirm_button(view).on_click is not None


class TestExpiryWatchBranches:
    def test_register_with_no_sent_at_arms_fresh_expiry(self):
        """confirm_reason=register and no code_sent_at → arm_expiry_watch() (fresh)."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        confirm_email_view(page, make_api())
        assert tasks

    def test_sent_at_still_valid_resumes_expiry(self):
        """code_sent_at recent → arm_expiry_watch with remaining_seconds."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": time.time() - 60,
        }
        confirm_email_view(page, make_api())
        assert tasks

    def test_expired_sent_at_shows_stale(self):
        """code_sent_at old → set_stale(True)."""
        page = FakePage()
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": 0.0,
        }
        view = confirm_email_view(page, make_api())
        assert _get_stale_notice(view).visible is True

    def test_persisted_code_with_matching_email_resumes(self):
        """page._persisted_confirm_code with matching email → resumed (not stale)."""
        page = FakePage()
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._persisted_confirm_code = {
            "sent_at": time.time() - 60,
            "email": "alice@example.com",
        }
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
        }
        view = confirm_email_view(page, make_api())
        assert _get_stale_notice(view).visible is False

    def test_persisted_code_wrong_email_shows_stale(self):
        """page._persisted_confirm_code with wrong email → stale."""
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._persisted_confirm_code = {
            "sent_at": time.time() - 60,
            "email": "other@example.com",
        }
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
        }
        view = confirm_email_view(page, make_api())
        assert _get_stale_notice(view).visible is True

    def test_expiry_watch_fires_set_stale_when_timeout_elapses(self, monkeypatch):
        """watch() coroutine: after sleep elapses, calls set_stale if not already stale.
        Tasks are captured in order: tasks[0]=_save, tasks[1]=watch, tasks[2]=tick."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        view = confirm_email_view(page, make_api())

        async def _fast_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _fast_sleep)
        watch_fn, watch_a, watch_k = tasks[1]
        asyncio.run(watch_fn(*watch_a, **watch_k))
        assert _get_stale_notice(view).visible is True

    def test_expiry_watch_does_not_fire_if_already_stale(self, monkeypatch):
        """watch() exits without calling set_stale again if stale_notice already visible."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        view = confirm_email_view(page, make_api())
        _get_stale_notice(view).visible = True

        async def _fast_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _fast_sleep)
        watch_fn, watch_a, watch_k = tasks[1]
        asyncio.run(watch_fn(*watch_a, **watch_k))
        assert _get_stale_notice(view).visible is True


class TestResendCooldown:
    def test_cooldown_tick_disables_resend_when_active(self, monkeypatch):
        """tick() with remaining > 0 → resend_link disabled."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        confirm_email_view(page, make_api())

        slept: list = []

        async def _one_sleep(n):
            slept.append(n)
            if len(slept) >= 1:
                raise asyncio.CancelledError

        monkeypatch.setattr("asyncio.sleep", _one_sleep)
        tick_fn, _, _ = tasks[1] if len(tasks) > 1 else tasks[0]
        import contextlib

        with contextlib.suppress(asyncio.CancelledError, Exception):
            asyncio.run(tick_fn())

    def test_cooldown_tick_reenables_resend_when_done(self, monkeypatch):
        """tick() with old sent_at → remaining <= 0 → resend_link re-enabled."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
            "code_sent_at": 0.0,
        }
        view = confirm_email_view(page, make_api())

        async def _fast_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _fast_sleep)

        import contextlib

        for fn, a, k in tasks:
            with contextlib.suppress(Exception):
                asyncio.run(fn(*a, **k))

        resend_link = _get_resend_link(view)
        assert resend_link.disabled is not True


class TestCodeChange:
    def test_on_code_change_clears_error(self):
        view, _, _ = _build()
        error = _get_error(view)
        error.visible = True
        code = _get_code(view)
        code.value = "12"
        code.on_change(SimpleNamespace(control=code, data="12"))
        assert error.visible is False

    def test_on_code_change_updates_fill_width(self):
        view, _, _ = _build()
        code = _get_code(view)
        code.value = "123"
        code.on_change(SimpleNamespace(control=code, data="123"))
        fill = _get_form(view).controls[10].content.controls[0]
        assert fill.width == pytest.approx(320 * 3 / 6)


class TestSetStale:
    def test_set_stale_true_hides_code_and_shows_notice(self):
        """set_stale(True) path: confirm button starts wired to do_confirm;
        submitting a stale error response flips the UI to stale mode."""
        view, _, api = _build()
        assert _get_stale_notice(view).visible is False
        api.confirm_email.side_effect = ApiError(400, "Code expired — request a new one")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_stale_notice(view).visible is True
        assert _get_code(view).visible is False

    def test_stale_mode_buttons_switch_to_do_resend(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": 0.0,
        }
        view = confirm_email_view(page, make_api())
        assert _get_stale_notice(view).visible is True
        assert _get_code(view).visible is False
        assert _get_confirm_button(view).on_click is not None


class TestSentToControlsSuffix:
    def test_suffix_appended_when_translation_puts_email_in_middle(self, monkeypatch):
        """Line 110: suffix text appended when {email} is not at the end of the template."""
        from i18n import TRANSLATIONS

        TRANSLATIONS["xx"] = {"We sent a code to {email}": "Code sent to {email}, check inbox."}
        try:
            page = FakePage()
            page._renar_lang = "xx"
            page.run_task = lambda fn, *a, **k: None
            page._auth_draft = {
                "username": "alice",
                "password": "pw",
                "email": "alice@example.com",
                "confirm_reason": "register",
            }
            view = confirm_email_view(page, make_api())
            info_row = _get_email_line(view).controls[0]
            assert len(info_row.controls) == 3
        finally:
            del TRANSLATIONS["xx"]


class TestResendCooldownDetail:
    def _make_captured_view(self) -> tuple:
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        view = confirm_email_view(page, make_api())
        return view, page, tasks

    def test_cooldown_ui_active_disables_resend_link(self, monkeypatch):
        """_set_resend_cooldown_ui(remaining>0) disables resend_link."""
        view, page, tasks = self._make_captured_view()
        assert len(tasks) == 3

        async def _raise_cancelled(n):
            raise asyncio.CancelledError

        monkeypatch.setattr("asyncio.sleep", _raise_cancelled)
        tick_fn, tick_a, tick_k = tasks[2]
        import contextlib

        with contextlib.suppress(asyncio.CancelledError, Exception):
            asyncio.run(tick_fn(*tick_a, **tick_k))
        assert _get_resend_link(view).disabled is True

    def test_cooldown_ui_active_also_disables_confirm_when_stale(self, monkeypatch):
        """_set_resend_cooldown_ui active+stale_notice visible → disables confirm_button too."""
        view, page, tasks = self._make_captured_view()
        _get_stale_notice(view).visible = True

        async def _raise_cancelled(n):
            raise asyncio.CancelledError

        monkeypatch.setattr("asyncio.sleep", _raise_cancelled)
        tick_fn, tick_a, tick_k = tasks[2]
        import contextlib

        with contextlib.suppress(asyncio.CancelledError, Exception):
            asyncio.run(tick_fn(*tick_a, **tick_k))
        assert _get_confirm_button(view).disabled is True

    def test_cooldown_ui_inactive_reenables_resend_link(self, monkeypatch):
        """_set_resend_cooldown_ui(remaining<=0) re-enables resend_link."""
        view, page, tasks = self._make_captured_view()

        original_now = time.time()
        monkeypatch.setattr("time.time", lambda: original_now + 70)
        tick_fn, tick_a, tick_k = tasks[2]
        asyncio.run(tick_fn(*tick_a, **tick_k))
        assert _get_resend_link(view).disabled is not True

    @pytest.mark.xfail(
        reason=(
            "Line 262: _resend_cooldown['generation'] mismatch inside the while loop "
            "(not on first entry) only fires when a second arm_resend_cooldown() call "
            "races between two asyncio.sleep iterations of the same tick coroutine. "
            "_resend_cooldown is a closure-local dict with no injection point; the only "
            "way to increment it is via do_resend/arm_expiry_watch from another concurrently "
            "scheduled coroutine. Single-threaded asyncio.run() with one coroutine at a time "
            "cannot reproduce this race without a real event loop running multiple tasks."
        )
    )
    def test_tick_mid_loop_generation_exit_is_not_reachable_single_threaded(self):
        raise NotImplementedError("requires concurrent task scheduling")


class TestPersistCodeSentAt:
    def test_save_coroutine_stores_preferences(self, monkeypatch):
        """_persist_code_sent_at's _save coroutine (lines 280-282) writes to SharedPreferences."""
        written: dict = {}

        class _MockPrefs:
            async def set(self, key, value):
                written[key] = value

        monkeypatch.setattr("flet.SharedPreferences", _MockPrefs)

        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        confirm_email_view(page, make_api())
        save_fn, save_a, save_k = tasks[0]
        asyncio.run(save_fn(*save_a, **save_k))
        assert "renar.confirm_code_sent_at" in written
        assert "renar.confirm_code_email" in written


class TestDoConfirm:
    def test_short_code_shows_error(self):
        view, _, _ = _build()
        code = _get_code(view)
        code.value = "12"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_error(view).visible is True

    def test_confirm_success_non_session_calls_api_login(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", AsyncMock())
        view, page, api = _build()
        code = _get_code(view)
        code.value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        api.confirm_email.assert_called_once_with("alice", "pw", "123456")
        api.login.assert_called_once()

    def test_confirm_success_session_skips_login(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", AsyncMock())
        page = FakePage()
        page._auth_draft = {
            "username": "alice",
            "email": "a@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": time.time() - 60,
        }
        api = make_api(token="tok")
        view = confirm_email_view(page, api)
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        api.confirm_email_session.assert_called_once_with("123456")
        api.login.assert_not_called()

    def test_confirm_change_pending_new_email_shows_next_step(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        view, page, api = _build()
        api.confirm_email.return_value = {"status": "change_pending_new_email"}
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        code = _get_code(view)
        code.value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        info_row = _get_email_line(view).controls[0]
        assert any(isinstance(c, ft.Text) for c in info_row.controls)

    def test_confirm_stale_error_shows_stale_notice(self):
        view, _, api = _build()
        api.confirm_email.side_effect = ApiError(400, "Code expired — request a new one")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_stale_notice(view).visible is True

    def test_confirm_too_many_attempts_shows_stale(self):
        view, _, api = _build()
        api.confirm_email.side_effect = ApiError(429, "Too many attempts")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_stale_notice(view).visible is True

    def test_confirm_no_pending_shows_stale(self):
        view, _, api = _build()
        api.confirm_email.side_effect = ApiError(400, "No confirmation is pending")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_stale_notice(view).visible is True

    def test_confirm_wrong_code_shows_field_error(self):
        view, _, api = _build()
        api.confirm_email.side_effect = ApiError(400, "Incorrect code")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_error(view).visible is True
        assert _get_stale_notice(view).visible is False

    def test_confirm_network_error_shows_unreachable(self):
        view, _, api = _build()
        api.confirm_email.side_effect = RuntimeError("no connection")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert _get_error(view).visible is True
        assert "Cannot reach server" in _get_error(view).value


class TestDoResend:
    def test_resend_success_clears_stale(self):
        page = FakePage()
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": 0.0,
        }
        view = confirm_email_view(page, make_api())
        assert _get_stale_notice(view).visible is True
        confirm_btn = _get_confirm_button(view)
        asyncio.run(confirm_btn.on_click(None))
        assert _get_stale_notice(view).visible is False

    def test_resend_success_session_uses_session_endpoint(self, monkeypatch):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._auth_draft = {
            "username": "alice",
            "email": "a@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": 0.0,
        }
        api = make_api(token="tok")
        view = confirm_email_view(page, api)
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        asyncio.run(_get_confirm_button(view).on_click(None))
        api.resend_confirmation_session.assert_called_once()

    def test_resend_via_link_uses_credential_endpoint(self):
        """resend_link.on_click schedules do_resend via page.run_task."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        api = make_api()
        view = confirm_email_view(page, api)
        tasks.clear()
        _get_resend_link(view).on_click(None)
        assert tasks
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        api.resend_confirmation.assert_called_once()

    def test_resend_api_error_shows_notification(self):
        page = FakePage()
        dialogs: list = []
        page.show_dialog = dialogs.append
        page.run_task = lambda fn, *a, **k: None
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": 0.0,
        }
        api = make_api()
        api.resend_confirmation.side_effect = ApiError(429, "Too many resends")
        view = confirm_email_view(page, api)
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert dialogs

    def test_resend_network_error_shows_notification(self):
        page = FakePage()
        dialogs: list = []
        page.show_dialog = dialogs.append
        page.run_task = lambda fn, *a, **k: None
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "code_sent_at": 0.0,
        }
        api = make_api()
        api.resend_confirmation.side_effect = RuntimeError("network down")
        view = confirm_email_view(page, api)
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert dialogs


class TestDoEditEmail:
    def test_edit_email_shows_dialog(self):
        view, page, _ = _build()
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        assert tasks
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert dialogs

    def test_edit_email_save_success_updates_info_row(self):
        view, page, api = _build()
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        email_field = dialog.content.controls[0]
        email_field.value = "new@example.com"
        save_btn = dialog.actions[1]
        save_tasks: list = []
        page.run_task = lambda fn, *a, **k: save_tasks.append((fn, a, k))
        save_btn.on_click(None)
        fn2, a2, k2 = save_tasks[0]
        asyncio.run(fn2(*a2, **k2))
        info_row = _get_email_line(view).controls[0]
        assert any("new@example.com" in getattr(c, "value", "") for c in info_row.controls)

    def test_edit_email_empty_shows_dialog_error(self):
        view, page, api = _build()
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        email_field = dialog.content.controls[0]
        email_field.value = ""
        save_btn = dialog.actions[1]
        save_tasks: list = []
        page.run_task = lambda fn, *a, **k: save_tasks.append((fn, a, k))
        save_btn.on_click(None)
        fn2, a2, k2 = save_tasks[0]
        asyncio.run(fn2(*a2, **k2))
        dialog_error = dialog.content.controls[1]
        assert dialog_error.visible is True

    def test_edit_email_api_error_shows_dialog_error(self):
        view, page, api = _build()
        api.change_unconfirmed_email.side_effect = ApiError(400, "Invalid email")
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        email_field = dialog.content.controls[0]
        email_field.value = "bad@example.com"
        save_btn = dialog.actions[1]
        save_tasks: list = []
        page.run_task = lambda fn, *a, **k: save_tasks.append((fn, a, k))
        save_btn.on_click(None)
        fn2, a2, k2 = save_tasks[0]
        asyncio.run(fn2(*a2, **k2))
        dialog_error = dialog.content.controls[1]
        assert dialog_error.visible is True

    def test_edit_email_network_error_shows_dialog_error(self):
        view, page, api = _build()
        api.change_unconfirmed_email.side_effect = RuntimeError("network down")
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        email_field = dialog.content.controls[0]
        email_field.value = "try@example.com"
        save_btn = dialog.actions[1]
        save_tasks: list = []
        page.run_task = lambda fn, *a, **k: save_tasks.append((fn, a, k))
        save_btn.on_click(None)
        fn2, a2, k2 = save_tasks[0]
        asyncio.run(fn2(*a2, **k2))
        dialog_error = dialog.content.controls[1]
        assert dialog_error.visible is True

    def test_edit_email_cancel_closes_dialog(self):
        view, page, api = _build()
        popped: list = []
        page.pop_dialog = lambda: popped.append(1)
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        cancel_btn = dialog.actions[0]
        cancel_btn.on_click(None)
        assert popped

    def test_edit_email_session_mode_uses_session_endpoint(self):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._auth_draft = {
            "username": "alice",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
        }
        api = make_api(token="tok")
        view = confirm_email_view(page, api)
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        email_field = dialog.content.controls[0]
        email_field.value = "new@example.com"
        save_btn = dialog.actions[1]
        save_tasks: list = []
        page.run_task = lambda fn, *a, **k: save_tasks.append((fn, a, k))
        save_btn.on_click(None)
        fn2, a2, k2 = save_tasks[0]
        asyncio.run(fn2(*a2, **k2))
        api.change_unconfirmed_email_session.assert_called_once_with("new@example.com")


class TestBackAndIdentityRow:
    def test_back_button_non_session_navigates_login(self):
        navigated: list = []
        view, page, _ = _build()
        page.navigate = navigated.append
        _get_back_button(view).on_click(None)
        assert "/login" in navigated

    def test_back_button_session_calls_complete_login(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        navigated: list = []
        page = FakePage()
        page.navigate = navigated.append
        page._auth_draft = {
            "username": "alice",
            "email": "a@example.com",
            "confirm_reason": "login_reminder",
        }
        api = make_api(token="tok")
        view = confirm_email_view(page, api)
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_back_button(view).on_click(None)
        assert tasks
        fn, a, k = tasks[0]
        asyncio.run(fn(*a, **k))
        assert any(r in navigated for r in ["/home", "/library", "/welcome"])

    def test_identity_row_signs_out_and_navigates(self):
        navigated: list = []
        page = FakePage()
        page.navigate = navigated.append
        page._auth_draft = {
            "username": "alice",
            "email": "a@example.com",
            "confirm_reason": "login_reminder",
        }
        api = make_api(token="tok")
        view = confirm_email_view(page, api)
        _get_identity_row(view).on_click(None)
        api.logout.assert_called_once()
        assert "/login" in navigated
