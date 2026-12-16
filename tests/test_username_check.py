#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 21:29:52.023947
Revised: 2026/12/14 01:08:17.286996

The signup's live username line (views/auth/username_check.py): the debounce,
the minimum length, stale answers dropped, each answer's text and colour, a
failed check leaving the line empty with a WARNING, the Register button never
disabled by it, and a restored draft checked once.
"""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest

from api_client import ApiClient, ApiError
from branding.text_colors import text_accent
from views.auth import username_check
from views.auth.auth_views import register_view
from views.auth.username_check import UsernameCheck


class FakePage:
    """Collects the scheduled checks instead of running them."""

    def __init__(self):
        self._renar_lang = "en"
        self.theme_mode = ft.ThemeMode.DARK
        self.width = 480
        self.height = 850
        self.web = False
        self.platform = ft.PagePlatform.WINDOWS
        self.updates = 0
        self.tasks = []
        self.run_task = lambda fn, *a, **k: self.tasks.append((fn, a))
        self.run_thread = lambda fn, *a, **k: fn(*a, **k)
        self.navigate = lambda route: None
        self.push_route = lambda route: None
        self.show_dialog = lambda d: None
        self.route = "/register"
        self._auth_draft = {}
        self.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))

    def update(self):
        self.updates += 1


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(username_check, "DEBOUNCE_S", 0)


def _checker(answer=None, error=None):
    page = FakePage()
    api = MagicMock(spec=ApiClient)
    if error is not None:
        api.username_available.side_effect = error
    else:
        api.username_available.return_value = answer
    return page, api, UsernameCheck(page, lambda s: s, api)


def _run(page):
    for fn, args in page.tasks:
        asyncio.run(fn(*args))
    page.tasks.clear()


def test_two_quick_changes_make_one_call():
    page, api, check = _checker({"available": True})
    check.on_change("ali")
    check.on_change("alice")
    _run(page)
    api.username_available.assert_called_once_with("alice")


@pytest.mark.parametrize("value", ["", "ab", "  ab  ", None])
def test_short_names_are_not_checked(value):
    page, api, check = _checker({"available": True})
    check.on_change(value)
    _run(page)
    api.username_available.assert_not_called()
    assert check.control.visible is False


def test_a_short_name_clears_a_shown_answer():
    page, _api, check = _checker({"available": True})
    check.on_change("alice")
    _run(page)
    check.on_change("al")
    assert check.control.visible is False
    assert check.text.value == ""


def test_the_name_is_trimmed_before_asking():
    page, api, check = _checker({"available": True})
    check.on_change("  alice ")
    _run(page)
    api.username_available.assert_called_once_with("alice")


def test_an_answer_for_an_older_value_is_dropped():
    page, api, check = _checker()

    def answer(name):
        check.on_change("bob")  # typed while the request was in flight
        return {"available": True}

    api.username_available.side_effect = answer
    check.on_change("alice")
    fn, args = page.tasks.pop(0)
    asyncio.run(fn(*args))
    assert check.text.value == "Checking…"


def test_checking_shows_while_the_request_runs():
    page, api, check = _checker()
    seen = []
    api.username_available.side_effect = lambda name: seen.append(check.text.value) or {"available": True}
    check.on_change("alice")
    _run(page)
    assert seen == ["Checking…"]


def test_available_is_green_with_a_check_icon():
    page, _api, check = _checker({"available": True, "reason": None, "message": None})
    check.on_change("alice")
    _run(page)
    assert check.text.value == "Available"
    assert check.text.color == text_accent(page, "green")
    assert check.icon.visible is True
    assert check.icon.icon == ft.Icons.CHECK_CIRCLE


def test_taken_is_in_the_error_colour():
    page, _api, check = _checker({"available": False, "reason": "taken", "message": None})
    check.on_change("Alice")
    _run(page)
    assert check.text.value == "Taken"
    assert check.text.color == ft.Colors.ERROR
    assert check.icon.visible is False


def test_invalid_shows_the_translated_server_message():
    page, api, _ = _checker({"available": False, "reason": "invalid", "message": "Username must not contain @"})
    check = UsernameCheck(page, lambda s: f"<{s}>", api)
    check.on_change("a@b.c")
    _run(page)
    assert check.text.value == "<Username must not contain @>"
    assert check.text.color == ft.Colors.ERROR


def test_an_answer_without_a_reason_leaves_the_line_empty(caplog):
    page, _api, check = _checker({"available": False})
    with caplog.at_level(logging.WARNING, logger=username_check.__name__):
        check.on_change("alice")
        _run(page)
    assert check.control.visible is False
    assert "without a reason" in caplog.text


@pytest.mark.parametrize(
    "error",
    [
        ApiError(404, "Not Found"),
        ApiError(429, "Too many requests"),
        httpx.ConnectError("network down"),
        RuntimeError("unexpected"),
    ],
)
def test_a_failed_check_leaves_the_line_empty_and_warns(error, caplog):
    page, _api, check = _checker(error=error)
    with caplog.at_level(logging.WARNING, logger=username_check.__name__):
        check.on_change("alice")
        _run(page)
    assert check.control.visible is False
    assert check.text.value == ""
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def _signup(page, api):
    view = register_view(page, api)
    form = view.controls[0].content.controls[0].content
    return form.controls[4], form.controls[5], form.controls[14].controls[0]


def _signup_api(answer):
    api = MagicMock(spec=ApiClient)
    api.base_url = "http://localhost:8000"
    api.token = None
    api.username_available.return_value = answer
    return api


def test_the_line_sits_under_the_username_and_never_disables_register():
    page = FakePage()
    api = _signup_api({"available": False, "reason": "taken"})
    username, line, register = _signup(page, api)
    page.tasks.clear()  # the registration-status load
    register_disabled = register.disabled
    username.value = "alice"
    username.on_change(SimpleNamespace(control=username))
    _run(page)
    assert line.controls[1].value == "Taken"
    assert register.disabled == register_disabled
    assert page._auth_draft["username"] == "alice"


def test_a_restored_draft_is_checked_once():
    page = FakePage()
    page._auth_draft = {"username": "alice"}
    api = _signup_api({"available": True})
    _username, line, _register = _signup(page, api)
    checks = [(fn, a) for fn, a in page.tasks if a and a[0] == "alice"]
    assert len(checks) == 1
    page.tasks = checks
    _run(page)
    api.username_available.assert_called_once_with("alice")
    assert line.controls[1].value == "Available"


def test_an_empty_draft_asks_nothing():
    page = FakePage()
    api = _signup_api({"available": True})
    _signup(page, api)
    assert all(not a for _fn, a in page.tasks)
