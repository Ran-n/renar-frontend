#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/20 18:39:13.964548
Revised: 2026/08/21 12:07:16.337177

Tests for TurnstileField.configure()'s platform branching: inline WebView on
Android/iOS/macOS/Web vs. the system-browser fallback on Windows/Linux
desktop (flet_webview has no WebView support there — flet-dev/flet-webview#17).
"""

import asyncio
from types import SimpleNamespace

import flet as ft
import pytest
from flet_webview import JavaScriptMode, WebView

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
    def __init__(self, platform: ft.PagePlatform, web: bool):
        self.platform = platform
        self.web = web
        self.theme_mode = ft.ThemeMode.DARK
        self.ran_tasks: list[tuple] = []

    def update(self) -> None:
        pass

    def run_task(self, fn, *args) -> None:
        self.ran_tasks.append((fn, args))


class FakeApi:
    def __init__(self):
        self.session_id = "sess-123"

    def create_turnstile_session(self) -> dict:
        return {"session_id": self.session_id}

    def turnstile_widget_url(self, session_id: str, theme: str, *, standalone: bool = False) -> str:
        flag = "&standalone=1" if standalone else ""
        return f"http://api.example/auth/turnstile-widget/{session_id}?theme={theme}{flag}"


def _identity_translate(s: str) -> str:
    return s


def test_configure_uses_inline_webview_on_android(_stub_set_javascript_mode):
    page = FakePage(ft.PagePlatform.ANDROID, web=False)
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
    page = FakePage(ft.PagePlatform.WINDOWS, web=True)
    field = TurnstileField(page, _identity_translate, FakeApi())

    asyncio.run(field.configure())

    assert isinstance(field._slot.controls[0], WebView)
    # webview_web.dart doesn't implement set_javascript_mode at all — a real
    # browser iframe already has JS on, so this must stay Android/iOS/macOS-only.
    assert _stub_set_javascript_mode == []


def test_configure_opens_system_browser_on_windows_desktop(monkeypatch):
    opened_urls: list[str] = []
    monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", opened_urls.append)

    page = FakePage(ft.PagePlatform.WINDOWS, web=False)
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

    page = FakePage(ft.PagePlatform.LINUX, web=False)
    field = TurnstileField(page, _identity_translate, FakeApi())
    asyncio.run(field.configure())

    opened_urls.clear()
    field._slot.controls[0].on_click(SimpleNamespace())

    assert opened_urls == ["http://api.example/auth/turnstile-widget/sess-123?theme=dark&standalone=1"]


def test_mark_resolved_on_desktop_swaps_button_for_success_row(monkeypatch):
    monkeypatch.setattr("views.auth.turnstile_field.webbrowser.open", lambda url: None)

    page = FakePage(ft.PagePlatform.WINDOWS, web=False)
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
    page = FakePage(ft.PagePlatform.ANDROID, web=False)
    field = TurnstileField(page, _identity_translate, FakeApi())
    asyncio.run(field.configure())
    assert isinstance(field._slot.controls[0], WebView)

    field._mark_resolved("some-token")

    assert isinstance(field._slot.controls[0], WebView)  # untouched — Cloudflare's own widget shows Success!
    assert field._status_text.value == "Verified — you're human"
