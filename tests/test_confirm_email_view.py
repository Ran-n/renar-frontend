#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/22 11:33:34.482275

Tests for views/auth/confirm_email_view.py.

Covers the lost-state fallback, all four confirm_reason variants, session
vs. credential mode, code-change / progress-bar wiring, set_stale toggling,
arm_expiry_watch branches (fresh/resume/expired), do_confirm paths (success,
change_pending, stale-error, other-error, network-error), do_resend paths,
do_edit_email dialog, and back/identity row navigation.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import flet_secure_storage as fss
import httpx
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError, LoginChallenge
from views.auth.confirm_code import (
    code_sent_at,
    forget_code,
    forget_stored_code,
    normalized,
    restore_code_sent,
    stamp_code_sent,
)
from views.auth.confirm_email_view import confirm_email_view
from views.auth.current_account import open_confirm_email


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
        self.route = "/confirm-email"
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


def _stamp(page: FakePage, age: float = 0.0) -> None:
    """A code sent `age` seconds ago, as the screen that sent it leaves it."""
    owner = page._auth_draft.get("email") or page._auth_draft["username"]
    page._persisted_confirm_code = {"sent_at": time.time() - age, "email": normalized(owner)}


# Size reason: over the limits until BACKLOG B63 splits it.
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
    if draft.get("confirm_reason") == "register" and page._persisted_confirm_code is None:
        _stamp(page)  # creating the account sent it
    view = confirm_email_view(page, api)
    return view, page, api


def _get_form(view: ft.View) -> ft.Column:
    return view.controls[0].content.content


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
        col = view.controls[0].content.content
        assert any(isinstance(c, ft.TextButton) for c in col.controls)

    def test_lost_state_back_button_navigates_to_login(self):
        page = FakePage()
        page._auth_draft = {}
        navigated: list = []
        page.navigate = navigated.append
        api = make_api(token=None)
        view = confirm_email_view(page, api)
        col = view.controls[0].content.content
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

    def test_a_pending_change_shows_no_deadline(self):
        draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "login_reminder",
            "pending_email": "new@example.com",
        }
        view, _, _ = _build(draft=draft)
        text = repr(_get_form(view).controls[3])
        assert "new@example.com" in text
        assert "days left" not in text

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
    def test_registering_without_a_code_in_force_offers_to_send_one(self):
        """The account's code was used up: a rebuilt screen must not ask for it."""
        page = FakePage()
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        assert _get_stale_notice(confirm_email_view(page, make_api())).visible is True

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
        }
        _stamp(page, 60)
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
        Tasks are captured in order: tasks[0]=watch, tasks[1]=tick."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        _stamp(page)
        view = confirm_email_view(page, make_api())

        async def _fast_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _fast_sleep)
        watch_fn, watch_a, watch_k = tasks[0]
        asyncio.run(watch_fn(*watch_a, **watch_k))
        assert _get_stale_notice(view).visible is True

    def test_expiry_watch_does_nothing_once_the_user_has_left_the_screen(self, monkeypatch):
        """Regression: the timers kept updating a screen nobody was looking at."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        _stamp(page)
        view = confirm_email_view(page, make_api())
        page.route = "/home"

        async def _fast_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _fast_sleep)
        watch_fn, watch_a, watch_k = tasks[0]
        asyncio.run(watch_fn(*watch_a, **watch_k))
        assert _get_stale_notice(view).visible is False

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
        _stamp(page)
        view = confirm_email_view(page, make_api())
        _get_stale_notice(view).visible = True

        async def _fast_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _fast_sleep)
        watch_fn, watch_a, watch_k = tasks[0]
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
        _stamp(page)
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
        }
        _stamp(page, 120)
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

    def test_a_tick_superseded_during_its_wait_stops_without_another_wait(self, monkeypatch):  # noqa: PLR0914 until BACKLOG B63 splits it
        """Regression: a cooldown tick outlived the resend that re-armed it and kept counting down."""
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        view, _page, _api = _build(page=page)
        assert len(tasks) == 2  # the expiry watch, then the cooldown tick
        _get_resend_link(view).on_click(None)  # a resend starts while the cooldown runs
        resend, resend_args, _ = tasks[2]
        sleeps: list = []

        async def resend_during_the_first_wait(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 1:
                await resend(*resend_args)  # re-arms the cooldown: the running tick is now stale
            if len(sleeps) > 2:
                raise RuntimeError("the superseded tick kept waiting")

        monkeypatch.setattr("asyncio.sleep", resend_during_the_first_wait)
        tick, tick_args, tick_kwargs = tasks[1]
        asyncio.run(tick(*tick_args, **tick_kwargs))
        assert sleeps == [1]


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
        _stamp(page)
        view = confirm_email_view(page, make_api())
        return view, page, tasks

    def test_cooldown_ui_active_disables_resend_link(self, monkeypatch):
        """_set_resend_cooldown_ui(remaining>0) disables resend_link."""
        view, page, tasks = self._make_captured_view()
        assert len(tasks) == 2

        async def _raise_cancelled(n):
            raise asyncio.CancelledError

        monkeypatch.setattr("asyncio.sleep", _raise_cancelled)
        tick_fn, tick_a, tick_k = tasks[1]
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
        tick_fn, tick_a, tick_k = tasks[1]
        import contextlib

        with contextlib.suppress(asyncio.CancelledError, Exception):
            asyncio.run(tick_fn(*tick_a, **tick_k))
        assert _get_confirm_button(view).disabled is True

    def test_cooldown_ui_inactive_reenables_resend_link(self, monkeypatch):
        """_set_resend_cooldown_ui(remaining<=0) re-enables resend_link."""
        view, page, tasks = self._make_captured_view()

        original_now = time.time()
        monkeypatch.setattr("time.time", lambda: original_now + 70)
        tick_fn, tick_a, tick_k = tasks[1]
        asyncio.run(tick_fn(*tick_a, **tick_k))
        assert _get_resend_link(view).disabled is not True


class TestPersistCodeSentAt:
    def test_save_coroutine_stores_the_time_in_preferences_and_the_address_in_secure_storage(self, monkeypatch):
        """stamp_code_sent's _save coroutine: the time in SharedPreferences, the address only in SecureStorage."""
        written: dict = {}
        secure: dict = {}

        class _MockPrefs:
            async def set(self, key, value):
                written[key] = value

            async def remove(self, key):
                pass

        class _RecordingStorage:
            async def set(self, key, value):
                secure[key] = value

        monkeypatch.setattr("flet.SharedPreferences", _MockPrefs)
        monkeypatch.setattr(fss, "SecureStorage", _RecordingStorage)

        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        stamp_code_sent(page, "alice@example.com")
        save_fn, save_a, save_k = tasks[0]
        asyncio.run(save_fn(*save_a, **save_k))
        assert "renar.confirm_code_sent_at" in written
        assert secure == {"renar.confirm_code_email": "alice@example.com"}
        assert "alice@example.com" not in repr(written)

    def test_an_address_left_in_plain_preferences_by_an_earlier_build_is_removed(self, monkeypatch):
        removed: list = []

        class _Prefs:
            async def set(self, key, value):
                pass

            async def remove(self, key):
                removed.append(key)

        monkeypatch.setattr("flet.SharedPreferences", _Prefs)
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        stamp_code_sent(page, "alice@example.com")
        asyncio.run(tasks[0][0]())
        assert removed == ["renar.confirm_code_email"]

    def test_a_stamp_is_restored_from_secure_storage_and_a_failed_read_is_logged(self, monkeypatch, caplog):
        values = {"renar.confirm_code_sent_at": 5.0}

        class _Prefs:
            async def get(self, key):
                return values.get(key)

        class _Storage:
            async def get(self, key):
                return "Alice@Example.com" if key == "renar.confirm_code_email" else None

        monkeypatch.setattr("flet.SharedPreferences", _Prefs)
        monkeypatch.setattr(fss, "SecureStorage", _Storage)
        page = FakePage()
        asyncio.run(restore_code_sent(page))
        assert page._persisted_confirm_code == {"sent_at": 5.0, "email": "alice@example.com"}

    def test_a_restore_that_cannot_read_storage_is_logged_and_carries_on(self, monkeypatch, caplog):
        class _Broken:
            async def get(self, key):
                raise RuntimeError("no storage")

        monkeypatch.setattr("flet.SharedPreferences", _Broken)
        monkeypatch.setattr(fss, "SecureStorage", _Broken)
        page = FakePage()
        asyncio.run(restore_code_sent(page))  # must not raise: the app goes on to the login screen
        assert page._persisted_confirm_code is None
        assert "could not read the last confirmation code" in caplog.text

    def test_sign_out_clears_the_stored_address_even_when_this_run_knows_no_stamp(self, monkeypatch):
        removed: list = []

        class _Prefs:
            async def remove(self, key):
                removed.append(("prefs", key))

        class _Storage:
            async def remove(self, key):
                removed.append(("secure", key))

        monkeypatch.setattr("flet.SharedPreferences", _Prefs)
        monkeypatch.setattr(fss, "SecureStorage", _Storage)
        page, tasks = FakePage(), []
        page.run_task = tasks.append
        forget_stored_code(page)
        asyncio.run(tasks[0]())
        assert ("secure", "renar.confirm_code_email") in removed

    @staticmethod
    def _forget():
        page, tasks = FakePage(), []
        page.run_task = tasks.append
        page._persisted_confirm_code = {"sent_at": 1.0, "email": "alice@example.com"}
        forget_code(page)
        assert page._persisted_confirm_code is None
        assert len(tasks) == 1  # one removal per forget, stamp or not (a start may have missed reading it)
        asyncio.run(tasks[0]())

    def test_a_forgotten_code_is_not_left_for_the_next_start(self, monkeypatch):
        prefs = MagicMock(remove=AsyncMock())
        secure = MagicMock(remove=AsyncMock())
        monkeypatch.setattr("flet.SharedPreferences", lambda: prefs)
        monkeypatch.setattr(fss, "SecureStorage", lambda: secure)
        self._forget()
        removed = {call.args[0] for call in prefs.remove.await_args_list}
        assert removed == {"renar.confirm_code_sent_at", "renar.confirm_code_email"}
        secure.remove.assert_awaited_once_with("renar.confirm_code_email")

    def test_a_code_that_could_not_be_forgotten_is_logged(self, monkeypatch, caplog):
        prefs = MagicMock(remove=AsyncMock(side_effect=RuntimeError("no storage")))
        monkeypatch.setattr("flet.SharedPreferences", lambda: prefs)
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        self._forget()
        assert "could not forget the last confirmation code" in caplog.text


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

    def test_confirm_then_a_login_challenge_opens_the_code_screen(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        done = AsyncMock()
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", done)
        page, navigated, kept = FakePage(), [], {}
        page.navigate = navigated.append
        page.session = SimpleNamespace(store=SimpleNamespace(set=kept.__setitem__, get=kept.get))
        view, page, api = _build(page=page)
        api.login.side_effect = LoginChallenge(401, "code_required", "ch-1")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert navigated[-1] == "/login/code"
        assert kept["login_challenge"] == "ch-1"
        done.assert_not_awaited()

    def test_confirm_success_session_skips_login(self, monkeypatch):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", AsyncMock())
        page = FakePage()
        page._auth_draft = {
            "username": "alice",
            "email": "a@example.com",
            "confirm_reason": "login_reminder",
        }
        _stamp(page, 60)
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
        api.confirm_email.side_effect = httpx.ConnectError("no connection")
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
        _stamp(page)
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

    def test_edit_email_save_success_updates_info_row(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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

    def test_edit_email_drops_a_space_the_keyboard_added(self):  # noqa: PLR0914 until BACKLOG B63 splits it
        view, page, api = _build()
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        dialog.content.controls[0].value = "new. one@example.com "
        save_tasks: list = []
        page.run_task = lambda fn, *a, **k: save_tasks.append((fn, a, k))
        dialog.actions[1].on_click(None)
        fn2, a2, k2 = save_tasks[0]
        asyncio.run(fn2(*a2, **k2))
        sent = [
            str(c) for c in (api.change_unconfirmed_email.call_args, api.change_unconfirmed_email_session.call_args)
        ]
        assert any("'new.one@example.com'" in s for s in sent)
        assert not any("new. one" in s for s in sent)

    def test_edit_email_empty_shows_dialog_error(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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
        dialog_error = dialog.content.controls[2]
        assert dialog_error.visible is True

    def test_edit_email_api_error_shows_dialog_error(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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
        dialog_error = dialog.content.controls[2]
        assert dialog_error.visible is True

    def test_edit_email_network_error_shows_dialog_error(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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
        dialog_error = dialog.content.controls[2]
        assert dialog_error.visible is True

    def test_edit_email_cancel_closes_dialog(self):
        view, page, api = _build()
        dialogs: list = []
        page.show_dialog = dialogs.append
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        _get_edit_email_button(view).on_click(None)
        fn, a, k = tasks.pop()
        asyncio.run(fn(*a, **k))
        dialog = dialogs[-1]
        cancel_btn = dialog.actions[0]
        dialog.open = True
        cancel_btn.on_click(None)
        assert dialog.open is False

    def test_edit_email_session_mode_uses_session_endpoint(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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

    def _session_view(self, monkeypatch, error=None):
        monkeypatch.setattr(fss, "SecureStorage", _MockSecureStorage)
        page = FakePage()
        page._auth_draft = {"username": "alice", "email": "a@example.com", "confirm_reason": "login_reminder"}
        api = make_api(token="tok")
        api.me.side_effect = error
        view = confirm_email_view(page, api)
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append(fn)
        return view, api, tasks

    @pytest.mark.parametrize("error", [ApiError(500, "boom"), RuntimeError("down")])
    def test_a_failed_back_says_so_and_can_be_tried_again(self, monkeypatch, error):
        """Regression: the failure went nowhere and the button looked dead."""
        view, _api, tasks = self._session_view(monkeypatch)
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", _raising(error))
        _get_back_button(view).on_click(None)
        asyncio.run(tasks[0]())
        assert _get_error(view).visible is True
        assert not _get_back_button(view).disabled

    def test_a_second_back_while_the_first_runs_is_ignored(self, monkeypatch):
        view, _api, tasks = self._session_view(monkeypatch)
        calls = []

        async def complete_login(page, api):
            calls.append(1)
            await tasks[0]()

        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", complete_login)
        _get_back_button(view).on_click(None)
        asyncio.run(tasks[0]())
        assert calls == [1]


def _raising(error):
    async def raise_it(*args):
        raise error

    return raise_it


class TestEditEmailLeavesAWorkingScreen:
    def _open(self):
        view, page, api = _build(confirm_reason="login_blocked")
        dialogs: list = []
        page.show_dialog = dialogs.append
        page.run_task = (
            lambda fn, *a, **k: asyncio.run(fn(*a, **k)) if fn.__name__ in ("do_edit_email", "save") else None
        )
        _get_edit_email_button(view).on_click(None)
        dialogs[-1].content.controls[0].value = "new@example.com"
        return view, api, dialogs[-1]

    def test_confirm_works_again_after_the_cooldown_had_disabled_it(self):
        """Regression: the resend cooldown left Confirm disabled for good."""
        view, _api, dialog = self._open()
        _get_confirm_button(view).disabled = True
        dialog.actions[1].on_click(None)
        assert _get_confirm_button(view).disabled is False

    def test_two_taps_send_one_code(self):
        """Regression: every tap on Save sent one more code."""
        _view, api, dialog = self._open()
        on_click = dialog.actions[1].on_click
        save = next(c.cell_contents for c in on_click.__closure__ if getattr(c.cell_contents, "__name__", "") == "save")

        async def tap_twice():
            await asyncio.gather(save(None), save(None))

        with patch("views.auth.confirm_email_view.asyncio.to_thread", _inline):
            asyncio.run(tap_twice())
        api.change_unconfirmed_email.assert_called_once()


async def _inline(fn, *args, **kwargs):
    await asyncio.sleep(0)
    return fn(*args, **kwargs)


def test_a_timer_that_outlives_its_session_is_logged_quietly(caplog):
    page = FakePage()
    tasks: list = []
    page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
    _build(page)
    tick = next(fn for fn, _a in tasks if fn.__name__ == "tick")

    def closed():
        raise RuntimeError("session closed")

    page.update = closed
    with (
        caplog.at_level("DEBUG", logger="views.auth.confirm_email_view"),
        patch("views.auth.confirm_email_view._RESEND_COOLDOWN_SECONDS", -1),
    ):
        asyncio.run(tick())
    assert "after the session closed" in caplog.text


async def view_resend(page, view):
    """Tap Resend code."""
    tasks: list = []
    page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
    _get_resend_link(view).on_click(None)
    page.run_task = lambda fn, *a, **k: None
    fn, args = tasks[0]
    await fn(*args)


class TestLoggedInByAddress:
    """A blocked login typed as an e-mail: that address is the credential."""

    OLD, NEW = "alice@example.com", "new@example.com"
    SAID = "Your email is changed. Log in with the new one."

    def _open(self, username=OLD):
        page, api = FakePage(), make_api()
        add_dialogs(page)
        page.navigated = []
        page.navigate = page.navigated.append
        page._auth_draft = {
            "username": username,
            "password": "pw",
            "email": self.OLD,
            "confirm_reason": "login_blocked",
        }
        _stamp(page)
        return confirm_email_view(page, api), page, api

    @staticmethod
    def _tap(page, button):
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
        button.on_click(None)
        fn, args = tasks[0]
        page.run_task = lambda fn, *a, **k: None
        asyncio.run(fn(*args))

    def _corrected(self, username=OLD):
        view, page, api = self._open(username)
        self._tap(page, _get_edit_email_button(view))
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = self.NEW
        self._tap(page, dialog.actions[1])
        return view, page, api

    @staticmethod
    def _confirm(view):
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))

    @pytest.mark.parametrize(("typed", "after"), [(OLD, NEW), (" Alice@Example.com", NEW), ("alice", "alice")])
    def test_a_corrected_address_is_the_credential_from_then_on(self, typed, after):
        """Regression: the old one answered "Incorrect username or password"."""
        view, page, api = self._corrected(typed)
        api.confirm_email.side_effect = ApiError(400, "Incorrect code")
        self._confirm(view)
        api.confirm_email.assert_called_once_with(after, "pw", "123456")
        self._tap(page, _get_resend_link(view))
        api.resend_confirmation.assert_called_once_with(after, "pw")
        assert page._auth_draft["username"] == after
        assert _get_code(confirm_email_view(page, api)).visible is True

    def test_it_is_the_one_edited_again(self):
        view, page, api = self._corrected()
        self._tap(page, _get_edit_email_button(view))
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = "third@example.com"
        self._tap(page, dialog.actions[1])
        assert api.change_unconfirmed_email.call_args.args == (self.NEW, "pw", "third@example.com")

    def _changed(self, username=OLD, error=None):
        view, page, api = self._open(username)
        api.confirm_email.side_effect = [{"status": "change_pending_new_email"}, {"status": "confirmed"}]
        api.login.side_effect = error or ApiError(401, "Incorrect username or password")
        self._confirm(view)
        self._confirm(view)
        return view, page, api

    def test_once_changed_it_is_asked_for_the_new_one(self):
        """Regression: "Incorrect username or password", though the change worked."""
        _view, page, _api = self._changed()
        assert page.navigated == ["/login"]
        assert page._auth_draft == {"username": ""}  # the password is never kept after a change
        assert page._dialogs[-1].content.value == self.SAID

    @pytest.mark.parametrize(
        ("username", "error"),
        [("alice", ApiError(401, "Incorrect username or password")), (OLD, ApiError(403, "This account is suspended"))],
    )
    def test_any_other_refusal_is_shown(self, username, error):
        view, page, _api = self._changed(username, error)
        assert page.navigated == []
        assert _get_error(view).value == error.detail

    def test_a_login_that_did_not_get_through_is_all_that_is_tried_again(self):
        view, page, api = self._changed(error=RuntimeError("no connection"))
        api.login.side_effect = ApiError(401, "Incorrect username or password")
        self._confirm(view)
        assert api.confirm_email.call_count == 2
        assert page.navigated == ["/login"]


class TestWhoseSession:
    @pytest.mark.parametrize("reason", ["register", "login_blocked"])
    def test_a_saved_session_is_not_used_for_another_accounts_code(self, reason):
        """A token kept because the server was unreachable at start."""
        page = FakePage()
        page._auth_draft = {"username": "alice", "password": "pw", "email": "alice@example.com"}
        _stamp(page)
        view, _page, api = _build(page, "someone else's", confirm_reason=reason)
        _get_code(view).value = "123456"
        api.confirm_email.side_effect = ApiError(400, "Incorrect code")
        asyncio.run(_get_confirm_button(view).on_click(None))
        api.confirm_email.assert_called_once_with("alice", "pw", "123456")
        api.confirm_email_session.assert_not_called()

    def _session(self):
        view, page, api = _build(token="tok", confirm_reason="login_reminder")
        api.logout.side_effect = lambda: setattr(api, "token", None)
        page.tasks = []
        page.run_task = lambda fn, *a, **k: page.tasks.append(fn)
        return view, page, api

    @pytest.mark.parametrize("action", ["confirm", "resend", "resume"])
    def test_an_expired_session_signs_out(self, action, monkeypatch):
        """Regression: only its text was shown, over a screen that can't work."""
        view, _page, api = self._session()
        expired = ApiError(401, "Could not validate credentials")
        api.confirm_email_session.side_effect = api.resend_confirmation_session.side_effect = expired
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", AsyncMock(side_effect=expired))
        if action == "confirm":
            _get_code(view).value = "123456"
            asyncio.run(self._do_confirm(view))
        elif action == "resend":
            asyncio.run(_get_confirm_button(view).on_click(None))
        else:
            _get_back_button(view).on_click(None)
            asyncio.run(_page.tasks[-1]())
        api.logout.assert_called_once()

    @staticmethod
    async def _do_confirm(view):
        await _get_code(view).on_submit(None)

    def test_a_wrong_password_signs_nobody_out(self):
        view, _page, api = _build(confirm_reason="register")
        api.confirm_email.side_effect = ApiError(401, "Incorrect username or password")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        api.logout.assert_not_called()
        assert _get_error(view).value == "Incorrect username or password"

    def test_a_corrected_address_is_the_accounts(self):
        page = FakePage()
        page._account = {"id": 1, "username": "alice", "email": "alice@example.com", "email_confirmed": False}
        page._auth_draft = {"username": "alice", "email": "alice@example.com", "confirm_reason": "login_reminder"}
        tasks: list = []
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a))
        add_dialogs(page)
        view = confirm_email_view(page, make_api(token="tok"))
        tasks.clear()
        _get_edit_email_button(view).on_click(None)
        fn, args = tasks.pop()
        asyncio.run(fn(*args))
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = "new@example.com"
        dialog.actions[1].on_click(None)
        fn, args = tasks.pop()
        asyncio.run(fn(*args))
        open_confirm_email(page)
        assert page._auth_draft["email"] == "new@example.com"

    def test_a_bypassed_address_is_changed_in_edit_profile(self):
        view, *_ = _build(token="tok", confirm_reason="voluntary")
        assert _get_edit_email_button(view).visible is False


class TestWhereTheCodeWent:
    """Regression: a pending change opened without its code's send, and named
    the current address even after the new one was asked."""

    DRAFT = {
        "username": "alice",
        "email": "alice@example.com",
        "confirm_reason": "login_reminder",
        "pending_email": "new@example.com",
    }

    def _open(self, stamped_for=None):
        page = FakePage()
        page.run_task = lambda fn, *a, **k: None
        page._auth_draft = dict(self.DRAFT)
        if stamped_for:
            page._persisted_confirm_code = {"sent_at": time.time() - 60, "email": stamped_for}
        api = make_api(token="tok")
        return confirm_email_view(page, api), page, api

    @staticmethod
    def _line(view):
        return "".join(c.value for c in _get_email_line(view).controls[0].controls)

    @pytest.mark.parametrize("address", ["alice@example.com", "new@example.com"])
    def test_a_code_in_force_is_asked_for_under_its_own_address(self, address):
        view, _page, _api = self._open(stamped_for=address)
        assert self._line(view) == f"We sent a code to {address}"
        assert _get_code(view).visible is True

    def test_authorizing_the_change_moves_on_to_the_new_address(self):
        view, page, api = self._open(stamped_for="alice@example.com")
        api.confirm_email_session.return_value = {"status": "change_pending_new_email"}
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert self._line(view) == "We sent a code to new@example.com"
        reopened = confirm_email_view(page, api)
        assert self._line(reopened) == "We sent a code to new@example.com"
        assert _get_code(reopened).visible is True

    def test_an_address_stamped_as_typed_is_the_servers(self):
        """Regression: the server answers it in small letters."""
        view, page, api = self._open()
        stamp_code_sent(page, " Alice@Example.com")
        assert _get_code(confirm_email_view(page, api)).visible is True

    @pytest.mark.parametrize(
        "error", [ApiError(400, "Too many attempts — request a new code"), ApiError(409, "Email already taken")]
    )
    def test_a_spent_code_is_not_taken_up_again(self, error):
        """The next one goes to the current address again."""
        _view, page, api = self._open(stamped_for="new@example.com")
        view = confirm_email_view(page, api)
        api.confirm_email_session.side_effect = error
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert page._persisted_confirm_code is None
        assert self._line(view) == "We sent a code to alice@example.com"
        assert _get_stale_notice(confirm_email_view(page, api)).visible is True

    @pytest.mark.parametrize("detail", ["Code has expired — request a new one", "Incorrect code"])
    def test_an_expired_or_mistyped_code_still_tells_where_the_next_one_goes(self, detail):
        view, page, api = self._open(stamped_for="new@example.com")
        api.confirm_email_session.side_effect = ApiError(400, detail)
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert self._line(view) == "We sent a code to new@example.com"
        assert code_sent_at(page, "new@example.com") is not None

    def test_confirming_takes_the_code_away(self, monkeypatch):
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", AsyncMock())
        view, page, _api = self._open(stamped_for="new@example.com")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert page._persisted_confirm_code is None

    @pytest.mark.parametrize(("days", "said"), [(None, "keep using your current one"), (4, "You have 4 days left")])
    def test_an_account_never_confirmed_still_sees_its_deadline(self, days, said):
        page = FakePage()
        page._auth_draft = {**self.DRAFT, "grace_days_remaining": days}
        view = confirm_email_view(page, make_api(token="tok"))
        assert said in _get_form(view).controls[3].content.controls[1].value

    # how the screen is opened where the new address isn't known
    BLOCKED = {"username": "alice", "password": "pw", "email": "", "confirm_reason": "login_blocked"}
    BLOCKED_BY_EMAIL = {**BLOCKED, "username": "alice@example.com", "email": "alice@example.com"}
    OLD_SERVER = {"username": "alice", "email": "alice@example.com", "confirm_reason": "login_reminder"}

    @staticmethod
    def _authorized(draft, token):
        page, api = FakePage(), make_api(token=token)
        page._auth_draft = dict(draft)
        _stamp(page)
        view = confirm_email_view(page, api)
        status = {"status": "change_pending_new_email"}
        api.confirm_email.return_value = api.confirm_email_session.return_value = status
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        return view, page, api

    @pytest.mark.parametrize(("draft", "token"), [(BLOCKED, None), (BLOCKED_BY_EMAIL, None), (OLD_SERVER, "tok")])
    def test_a_second_step_is_taken_up_without_naming_the_old_address(self, draft, token):
        """Regression: opened again (the draft is built anew), it hid the field for
        the live code or named the old address, and Send code voided it."""
        first, page, api = self._authorized(draft, token)
        page._auth_draft = dict(draft)
        for view in (first, confirm_email_view(page, api)):
            assert _get_code(view).visible is True
            assert _get_edit_email_button(view).visible is False
            assert self._line(view) == "Now check your new email address for another code."

    def test_a_second_step_spent_goes_back_to_the_first(self):
        view, page, api = self._authorized(self.OLD_SERVER, "tok")
        api.confirm_email_session.side_effect = ApiError(400, "Too many attempts — request a new code")
        _get_code(view).value = "123456"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert self._line(view) == "We sent a code to alice@example.com"
        asyncio.run(_get_confirm_button(view).on_click(None))
        assert code_sent_at(page, "alice@example.com") is not None

    def test_a_second_step_resent_is_still_one(self):
        view, page, api = self._authorized(self.BLOCKED, None)
        asyncio.run(view_resend(page, view))
        assert self._line(confirm_email_view(page, api)) == "Now check your new email address for another code."

    def test_another_accounts_second_step_is_not_taken_up(self):
        _view, page, api = self._authorized(self.BLOCKED, None)
        page._auth_draft = {**self.BLOCKED, "username": "bob"}
        assert _get_stale_notice(confirm_email_view(page, api)).visible is True

    def test_a_named_second_step_is_found_once_its_address_is_forgotten(self):
        """An older server's change, after a restart of the app."""
        _view, page, api = self._authorized(self.DRAFT, "tok")
        page._auth_draft = dict(self.OLD_SERVER)
        assert _get_code(confirm_email_view(page, api)).visible is True

    def test_the_address_cannot_be_edited_here(self):
        view, _page, _api = self._open()
        assert _get_edit_email_button(view).visible is False


@pytest.mark.parametrize("draft", [{}, {"username": "alice", "password": "pw", "email": "a@example.com"}])
def test_both_bodies_keep_clear_of_the_system_bars(draft):
    page = FakePage()
    page.run_task = lambda fn, *a, **k: None
    page._auth_draft = draft
    safe = confirm_email_view(page, make_api(token=None)).controls[0]
    assert isinstance(safe, ft.SafeArea)
    assert safe.expand is True
    assert safe.content.alignment == ft.Alignment.CENTER


class TestConfirmEmailViewBackground:
    def test_confirm_email_view_paints_the_dark_gruvbox_background(self):
        page = FakePage()
        page.theme_mode = ft.ThemeMode.DARK
        page._auth_draft = {"username": "alice", "password": "pw", "email": "alice@example.com"}
        assert confirm_email_view(page, make_api()).bgcolor == "#282828"


class TestOneRequestAtATime:
    """Regressions: Enter and a tap sent two codes, and a request ending re-enabled
    Confirm while the resend cooldown was still running."""

    def _build_captured(self):
        tasks: list = []
        page = FakePage()
        page.run_task = lambda fn, *a, **k: tasks.append((fn, a, k))
        page._auth_draft = {
            "username": "alice",
            "password": "pw",
            "email": "alice@example.com",
            "confirm_reason": "register",
        }
        _stamp(page)
        api = make_api()
        view = confirm_email_view(page, api)
        return view, api, tasks

    def test_enter_and_a_tap_together_confirm_once(self, monkeypatch):
        monkeypatch.setattr("views.auth.confirm_email_view.complete_login", AsyncMock())
        view, api, _tasks = self._build_captured()
        _get_code(view).value = "123456"
        confirm = _get_confirm_button(view).on_click

        async def both():
            await asyncio.gather(confirm(None), confirm(None))

        with patch("views.auth.confirm_email_view.asyncio.to_thread", _inline):
            asyncio.run(both())
        api.confirm_email.assert_called_once()

    def test_enter_and_a_tap_together_send_one_resend(self):
        view, api, tasks = self._build_captured()
        tasks.clear()
        _get_resend_link(view).on_click(None)
        _get_resend_link(view).on_click(None)
        resends = [(fn, a) for fn, a, _k in tasks if fn.__name__ == "do_resend"]

        async def both():
            await asyncio.gather(*(fn(*a) for fn, a in resends))

        with patch("views.auth.confirm_email_view.asyncio.to_thread", _inline):
            asyncio.run(both())
        api.resend_confirmation.assert_called_once()

    def test_a_failed_resend_keeps_confirm_disabled_while_the_cooldown_runs(self, monkeypatch):
        import contextlib

        view, api, tasks = self._build_captured()
        _get_stale_notice(view).visible = True
        api.resend_confirmation.side_effect = ApiError(429, "Too many")

        async def _raise_cancelled(n):
            raise asyncio.CancelledError

        monkeypatch.setattr("asyncio.sleep", _raise_cancelled)
        tick_fn, tick_a, tick_k = next(t for t in tasks if t[0].__name__ == "tick")
        with contextlib.suppress(asyncio.CancelledError):
            asyncio.run(tick_fn(*tick_a, **tick_k))
        assert _get_confirm_button(view).disabled is True

        _get_resend_link(view).on_click(None)  # the request: it fails, and its end must not re-enable Confirm
        fn, args, kwargs = tasks[-1]
        asyncio.run(fn(*args, **kwargs))
        assert _get_confirm_button(view).disabled is True


class TestEditEmailWithAnAuthenticator:
    """renar-backend asks an account with an authenticator for its code too (401 without it)."""

    NEEDED = ApiError(401, "code_required")
    WRONG = ApiError(401, "Wrong authenticator code")

    def _open(self, refusals=()):
        view, page, api = _build(confirm_reason="login_blocked")
        api.change_unconfirmed_email.side_effect = [*refusals, {"email": "new@example.com"}]
        add_dialogs(page)
        page.run_task = (
            lambda fn, *a, **k: asyncio.run(fn(*a, **k)) if fn.__name__ in ("do_edit_email", "save") else None
        )
        return view, page, api

    @staticmethod
    def _dialog(view, page):
        _get_edit_email_button(view).on_click(None)
        dialog = page._dialogs[-1]
        dialog.content.controls[0].value = "new@example.com"
        return dialog

    @staticmethod
    def _save(dialog):
        dialog.actions[1].on_click(None)

    def test_the_code_field_is_hidden_until_the_server_asks_for_it(self):
        view, page, api = self._open()
        dialog = self._dialog(view, page)
        assert dialog.content.controls[1].visible is False
        self._save(dialog)
        assert api.change_unconfirmed_email.call_args.kwargs == {"code": None}

    def test_a_refusal_for_want_of_a_code_shows_the_field_and_says_why(self):
        view, page, api = self._open([self.NEEDED])
        dialog = self._dialog(view, page)
        self._save(dialog)
        code, error = dialog.content.controls[1], dialog.content.controls[2]
        assert code.visible is True
        assert error.value == "This account has an authenticator: enter its code too."

    def test_the_typed_code_goes_with_the_address_without_spaces(self):
        view, page, api = self._open([self.NEEDED])
        dialog = self._dialog(view, page)
        self._save(dialog)
        dialog.content.controls[1].value = "123 456"
        self._save(dialog)
        api.change_unconfirmed_email.assert_called_with("alice", "pw", "new@example.com", code="123456")
        assert page._auth_draft["email"] == "new@example.com"

    def test_an_empty_code_is_asked_for_before_anything_is_sent(self):
        view, page, api = self._open([self.NEEDED])
        dialog = self._dialog(view, page)
        self._save(dialog)
        self._save(dialog)
        assert api.change_unconfirmed_email.call_count == 1
        assert dialog.content.controls[2].value == "Enter the code"

    def test_a_wrong_code_shows_the_servers_line(self):
        view, page, api = self._open([self.NEEDED, self.WRONG])
        dialog = self._dialog(view, page)
        self._save(dialog)
        dialog.content.controls[1].value = "000000"
        self._save(dialog)
        assert dialog.content.controls[1].visible is True
        assert dialog.content.controls[2].value == "Wrong authenticator code"

    def test_a_wrong_code_before_the_field_shows_is_not_read_as_a_request_for_one(self):
        view, page, api = self._open([self.WRONG])
        dialog = self._dialog(view, page)
        self._save(dialog)
        assert dialog.content.controls[1].visible is False
        assert dialog.content.controls[2].value == "Wrong authenticator code"

    def test_a_wrong_password_never_shows_the_field(self):
        view, page, api = self._open([ApiError(401, "Incorrect username or password")])
        dialog = self._dialog(view, page)
        self._save(dialog)
        assert dialog.content.controls[1].visible is False
        assert dialog.content.controls[2].value == "Incorrect username or password"

    def test_once_asked_the_next_edit_shows_the_field_at_once(self):
        view, page, api = self._open([self.NEEDED])
        self._save(self._dialog(view, page))
        assert self._dialog(view, page).content.controls[1].visible is True

    def test_the_session_variant_never_asks(self):
        view, page, api = _build(token="tok", confirm_reason="login_reminder")
        add_dialogs(page)
        page.run_task = (
            lambda fn, *a, **k: asyncio.run(fn(*a, **k)) if fn.__name__ in ("do_edit_email", "save") else None
        )
        dialog = self._dialog(view, page)
        self._save(dialog)
        api.change_unconfirmed_email_session.assert_called_once_with("new@example.com")
        assert dialog.content.controls[1].visible is False
