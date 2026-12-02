#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/20 18:39:13.964548
Revised: 2026/11/30 08:44:14.493716

Tests for TurnstileField.configure()'s platform branching: inline WebView on
Android/iOS/macOS/Web vs. the system-browser fallback on Windows/Linux
desktop (flet_webview has no WebView support there — flet-dev/flet-webview#17).
"""

import asyncio
from types import SimpleNamespace

import flet as ft
import pytest
from flet_webview import JavaScriptMode, WebView

from api_params import TurnstileMode
from views.auth.turnstile_field import TurnstileField


@pytest.fixture(autouse=True)
def _stub_set_javascript_mode(monkeypatch):
    """WebView.set_javascript_mode needs a real mounted Page in its parent
    chain (webview.py's page property walks .parent looking for an actual
    ft.Page instance) — FakePage below is a duck-typed stand-in, not one, so
    the real method raises "Control must be added to the page first" here.
    Recording calls instead lets tests assert configure() actually enables
    JS on inline platforms without needing a full live control tree."""
    calls: list[JavaScriptMode] = []

    async def _fake_set_javascript_mode(self, mode: JavaScriptMode) -> None:
        calls.append(mode)

    monkeypatch.setattr(WebView, "set_javascript_mode", _fake_set_javascript_mode)
    return calls


class FakePage:
    """A desktop or phone page: `web` is False. See WebFakePage for a page served to a browser."""

    web = False

    def __init__(self, platform: ft.PagePlatform):
        self.platform = platform
        self.theme_mode = ft.ThemeMode.DARK
        self.route = "/register"
        self.ran_tasks: list[tuple] = []

    def update(self) -> None:
        pass

    def run_task(self, fn, *args) -> None:
        self.ran_tasks.append((fn, args))


class WebFakePage(FakePage):
    """A page served to a browser: `web` is True."""

    web = True


class FakeApi:
    def __init__(self):
        self.session_id = "sess-123"

    def create_turnstile_session(self) -> dict:
        return {"session_id": self.session_id}

    def turnstile_widget_url(self, session_id: str, theme: str, mode: TurnstileMode = TurnstileMode.EMBED) -> str:
        flag = "&standalone=1" if mode is TurnstileMode.STANDALONE else ""
        return f"http://api.example/auth/turnstile-widget/{session_id}?theme={theme}{flag}"


def _identity_translate(s: str) -> str:
    return s


def test_configure_uses_inline_webview_on_android(_stub_set_javascript_mode):
    page = FakePage(ft.PagePlatform.ANDROID)
    field = TurnstileField(page, _identity_translate, FakeApi())

    asyncio.run(field.configure())

    assert isinstance(field._slot.controls[0], WebView)
    assert field._slot.height == 68  # WebView needs an explicit pixel height
    assert field._slot.width == 304
    assert field.control.visible is True
    assert field.resolved is False
    assert page.ran_tasks  # poll was scheduled
    # Android WebView ships with JS disabled by default (Flutter's own
    # default, unset by flet_webview) — without this, Turnstile's api.js
    # never runs and the widget silently never renders.
    assert _stub_set_javascript_mode == [JavaScriptMode.UNRESTRICTED]


def test_configure_uses_inline_webview_on_web(_stub_set_javascript_mode):
    page = WebFakePage(ft.PagePlatform.WINDOWS)
    field = TurnstileField(page, _identity_translate, FakeApi())

    asyncio.run(field.configure())

    assert isinstance(field._slot.controls[0], WebView)
    # webview_web.dart doesn't implement set_javascript_mode at all — a real
    # browser iframe already has JS on, so this must stay Android/iOS/macOS-only.
    assert _stub_set_javascript_mode == []


def test_configure_opens_system_browser_on_windows_desktop(monkeypatch):
    opened_urls: list[str] = []
    monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", opened_urls.append)

    page = FakePage(ft.PagePlatform.WINDOWS)
    field = TurnstileField(page, _identity_translate, FakeApi())

    asyncio.run(field.configure())

    assert not isinstance(field._slot.controls[0], WebView)
    assert isinstance(field._slot.controls[0], ft.OutlinedButton)
    assert opened_urls == ["http://api.example/auth/turnstile-widget/sess-123?theme=dark&standalone=1"]
    assert field.control.visible is True
    assert field.resolved is False
    assert page.ran_tasks  # poll was still scheduled, same as inline platforms


def test_configure_button_reopens_browser_on_click(monkeypatch):
    opened_urls: list[str] = []
    monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", opened_urls.append)

    page = FakePage(ft.PagePlatform.LINUX)
    field = TurnstileField(page, _identity_translate, FakeApi())
    asyncio.run(field.configure())

    opened_urls.clear()
    field._slot.controls[0].on_click(SimpleNamespace())

    assert opened_urls == ["http://api.example/auth/turnstile-widget/sess-123?theme=dark&standalone=1"]


def test_mark_resolved_on_desktop_swaps_button_for_success_row(monkeypatch):
    monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", lambda url: None)

    page = FakePage(ft.PagePlatform.WINDOWS)
    field = TurnstileField(page, _identity_translate, FakeApi())
    asyncio.run(field.configure())
    assert isinstance(field._slot.controls[0], ft.OutlinedButton)
    assert field._slot.height == 56  # shorter than the WebView's 68px, still has breathing room
    assert field._slot.width == 304  # fixed box width — content centers against this, not itself

    field._mark_resolved("some-token")

    # _slot is itself the centering Row now (MainAxisAlignment.CENTER) — an
    # invisible leading spacer + the badge + text are its direct children,
    # not one more nested Row/Container.
    assert len(field._slot.controls) == 3
    assert field._slot.alignment == ft.MainAxisAlignment.CENTER
    assert field._slot.width == 304  # unchanged — the box itself never resizes per swapped content
    assert field.resolved is True
    assert field.token == "some-token"
    assert field._status_text.value == ""
    # Not just emptied — an empty Text still reserves its line height below
    # _slot, leaving dead space that reads as the success row sitting too
    # high in the overall box.
    assert field._status_text.visible is False


def test_mark_resolved_on_inline_platform_keeps_webview():
    page = FakePage(ft.PagePlatform.ANDROID)
    field = TurnstileField(page, _identity_translate, FakeApi())
    asyncio.run(field.configure())
    assert isinstance(field._slot.controls[0], WebView)

    field._mark_resolved("some-token")

    assert isinstance(field._slot.controls[0], WebView)  # untouched — Cloudflare's own widget shows Success!
    assert field._status_text.value == "Verified — you're human"


class TestConfigureSessionFailure:
    def test_configure_returns_without_showing_control_when_session_creation_fails(self, monkeypatch):
        """Exception from create_turnstile_session → stay invisible, resolved stays True."""
        api = FakeApi()

        def _boom():
            raise RuntimeError("network error")

        api.create_turnstile_session = _boom

        page = FakePage(ft.PagePlatform.ANDROID)
        field = TurnstileField(page, _identity_translate, api)

        asyncio.run(field.configure())

        assert field.control.visible is False
        assert field.resolved is True

    def test_configure_does_not_schedule_poll_on_session_failure(self, monkeypatch):
        api = FakeApi()
        api.create_turnstile_session = lambda: (_ for _ in ()).throw(RuntimeError("fail"))

        page = FakePage(ft.PagePlatform.ANDROID)
        field = TurnstileField(page, _identity_translate, api)

        asyncio.run(field.configure())

        assert not page.ran_tasks


class TestPollForToken:
    def _make_field(self, platform=ft.PagePlatform.WINDOWS) -> tuple:
        page = FakePage(platform)
        field = TurnstileField(page, _identity_translate, FakeApi())
        return field, page

    def test_returns_immediately_on_stale_generation(self, monkeypatch):
        """A stale generation counter means the view was rebuilt — exit without acting."""
        monkeypatch.setattr("views.auth.turnstile_field._POLL_TIMEOUT_SECONDS", 9999.0)

        async def _instant_sleep(_):
            pass

        monkeypatch.setattr("asyncio.sleep", _instant_sleep)

        field, _ = self._make_field()
        field._poll_generation = 99

        asyncio.run(field._poll_for_token("sess", 1))

        assert field.resolved is True

    def test_leaving_the_screen_stops_the_polling_without_asking_again(self, monkeypatch):
        """Regression: the poll kept asking the backend for a token after the
        user had already left the register screen, where nobody was waiting."""
        monkeypatch.setattr("views.auth.turnstile_field._POLL_INTERVAL_SECONDS", 0)
        field, page = self._make_field()
        asked: list[str] = []
        field.api.turnstile_token = lambda session_id: asked.append(session_id)
        page.route = "/home"

        asyncio.run(field._poll_for_token("sess", field._poll_generation))

        assert asked == []

    def test_one_failed_poll_does_not_end_the_check(self, monkeypatch):
        """Regression: a single lost request ended the polling for good, with
        Register refusing every sign-up from then on and nothing said why."""
        monkeypatch.setattr("views.auth.turnstile_field._POLL_INTERVAL_SECONDS", 0)
        answers = [RuntimeError("backend down"), "cf-token"]

        def _token(session_id):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        api = FakeApi()
        api.turnstile_token = _token
        page = FakePage(ft.PagePlatform.ANDROID)
        field = TurnstileField(page, _identity_translate, api)
        asyncio.run(field.configure())

        asyncio.run(field._poll_for_token("sess", field._poll_generation))

        assert field.token == "cf-token"
        assert field.resolved is True

    def test_calls_mark_resolved_when_token_returned(self, monkeypatch):
        """turnstile_token returns a truthy token → _mark_resolved fires and poll exits."""
        monkeypatch.setattr("views.auth.turnstile_field._POLL_TIMEOUT_SECONDS", 9999.0)

        api = FakeApi()
        api.turnstile_token = lambda session_id: "cf-token-xyz"

        page = FakePage(ft.PagePlatform.WINDOWS)
        monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", lambda url: None)
        field = TurnstileField(page, _identity_translate, api)
        asyncio.run(field.configure())
        field._poll_generation = 1

        asyncio.run(field._poll_for_token("sess", 1))

        assert field.resolved is True
        assert field.token == "cf-token-xyz"

    def test_sleeps_and_increments_elapsed_when_no_token(self, monkeypatch):
        """No token on first poll → sleeps and increments elapsed; exits when timeout exceeded."""
        monkeypatch.setattr("views.auth.turnstile_field._POLL_INTERVAL_SECONDS", 9999.0)
        monkeypatch.setattr("views.auth.turnstile_field._POLL_TIMEOUT_SECONDS", 1.0)
        slept: list[float] = []

        async def _record_sleep(secs):
            slept.append(secs)

        monkeypatch.setattr("asyncio.sleep", _record_sleep)

        api = FakeApi()
        api.turnstile_token = lambda session_id: None

        page = FakePage(ft.PagePlatform.WINDOWS)
        field = TurnstileField(page, _identity_translate, api)

        asyncio.run(field._poll_for_token("sess", field._poll_generation))

        assert slept, "sleep was never called"
        # Regression: the check ended without a word
        assert field.resolved is False
        assert field._status_text.value == "The verification took too long"
        assert field._slot.controls[0].content == "Try again"


class TestTryAgain:
    def _timed_out(self, monkeypatch):
        monkeypatch.setattr("views.auth.turnstile_field._POLL_TIMEOUT_SECONDS", 0)
        page = FakePage(ft.PagePlatform.ANDROID)
        field = TurnstileField(page, _identity_translate, FakeApi())
        asyncio.run(field.configure())
        asyncio.run(field._poll_for_token("sess", field._poll_generation))
        return field, page

    def test_the_button_starts_a_new_check(self, monkeypatch):
        field, page = self._timed_out(monkeypatch)
        page.ran_tasks.clear()
        field._slot.controls[0].on_click(None)
        retry, args = page.ran_tasks.pop()
        asyncio.run(retry(*args))
        assert isinstance(field._slot.controls[0], WebView)
        assert page.ran_tasks, "the new check is polled"

    def test_a_retry_that_fails_stays_retryable(self, monkeypatch):
        field, _page = self._timed_out(monkeypatch)

        def _down():
            raise RuntimeError("down")

        field.api.create_turnstile_session = _down
        asyncio.run(field.configure())
        assert field._status_text.value == "Cannot reach server"
        assert field._slot.controls[0].content == "Try again"
        assert field.resolved is False

    def test_a_replaced_check_does_not_time_the_new_one_out(self, monkeypatch):
        field, _page = self._timed_out(monkeypatch)
        stale = field._poll_generation
        asyncio.run(field.configure())
        asyncio.run(field._poll_for_token("sess", stale))
        assert isinstance(field._slot.controls[0], WebView)


class TestRenew:
    def test_drops_the_spent_token_and_starts_a_new_check(self):
        page = FakePage(ft.PagePlatform.ANDROID)
        field = TurnstileField(page, _identity_translate, FakeApi())
        asyncio.run(field.configure())
        field._mark_resolved("spent")
        asyncio.run(field.renew())
        assert field.token is None
        assert field.resolved is False

    def test_does_nothing_when_the_check_is_not_in_use(self):
        page = FakePage(ft.PagePlatform.ANDROID)
        field = TurnstileField(page, _identity_translate, FakeApi())
        asyncio.run(field.renew())
        assert field.control.visible is False
        assert field.resolved is True


class TestMarkResolvedCallback:
    def test_on_resolve_callback_called_with_true(self, monkeypatch):
        monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", lambda url: None)

        page = FakePage(ft.PagePlatform.WINDOWS)
        field = TurnstileField(page, _identity_translate, FakeApi())
        asyncio.run(field.configure())

        results: list = []
        field.on_resolve = results.append

        field._mark_resolved("tok")

        assert results == [True]

    def test_mark_resolved_records_the_token_and_marks_the_field_resolved(self, monkeypatch):
        monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", lambda url: None)

        page = FakePage(ft.PagePlatform.WINDOWS)
        field = TurnstileField(page, _identity_translate, FakeApi())
        asyncio.run(field.configure())

        field._mark_resolved("tok")

        assert field.token == "tok"
        assert field.resolved is True
