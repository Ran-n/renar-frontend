#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:36:03.652256
Revised: 2026/12/14 17:53:43.836254

The sign-in screens after a right password (views/auth/authenticator_views.py): the
code screen with an empty, a wrong and a right code, Back, the set-up screen signing
in once the codes are saved, and both screens without a challenge.
"""

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest
from tests_support_authenticator import SECRET, FakePage, button, of_type, run_tasks, texts, walk

from api_client import ApiClient, ApiError
from views.auth import authenticator_views, login_challenge

# ---------- sign-in screens ----------


@pytest.mark.parametrize("view", [authenticator_views.code_view, authenticator_views.setup_view])
def test_screens_without_a_challenge_say_it_expired(view):
    page = FakePage()
    screen = view(page, MagicMock(spec=ApiClient))
    assert "This sign-in has expired; sign in again" in texts(screen)
    assert not of_type(screen, ft.TextField)
    assert page.tasks == []


def _slow_login(*_args):
    # A real request takes time: the first call is still in flight when the second tap arrives.
    time.sleep(0.05)


def _code_screen(login=None):
    page, api = FakePage(), MagicMock(spec=ApiClient)
    page.store["login_challenge"] = "ch-1"
    if login is not None:
        api.login_with_code.side_effect = login
    screen = authenticator_views.code_view(page, api)
    field = of_type(screen, ft.TextField)[0]
    return page, api, screen, field


def test_code_screen_needs_a_code():
    page, api, screen, field = _code_screen()
    asyncio.run(field.on_submit(None))
    assert "Enter the code" in texts(screen)
    api.login_with_code.assert_not_called()


def test_code_screen_wrong_code_shows_why_and_keeps_the_challenge(monkeypatch):
    focus = AsyncMock()
    monkeypatch.setattr(ft.TextField, "focus", focus)
    page, api, screen, field = _code_screen(login=ApiError(401, "Wrong authenticator code"))
    field.value = "000000"
    asyncio.run(button(screen, "Sign in").on_click(None))
    assert "Wrong authenticator code" in texts(screen)
    assert login_challenge.current(page) == "ch-1"
    assert button(screen, "Sign in").disabled is False
    focus.assert_awaited_once()  # Enter took the focus away; the field takes it back


def test_a_failure_after_the_code_is_accepted_repeats_only_the_sign_in(monkeypatch):
    """Regression: a failed /me lost the challenge and left Sign in disabled with no message."""
    done = AsyncMock(side_effect=[ApiError(500, "The server is busy, please try again"), None])
    monkeypatch.setattr(authenticator_views, "complete_login", done)
    page, api, screen, field = _code_screen()
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    assert "The server is busy, please try again" in texts(screen)
    assert login_challenge.current(page) == "ch-1"
    assert button(screen, "Sign in").disabled is False
    asyncio.run(button(screen, "Sign in").on_click(None))
    api.login_with_code.assert_called_once_with("ch-1", "123456")  # the spent code is not sent again
    assert done.await_count == 2
    assert login_challenge.current(page) is None


def test_enter_and_a_tap_together_send_the_code_once(monkeypatch):
    monkeypatch.setattr(authenticator_views, "complete_login", AsyncMock())
    _, api, screen, field = _code_screen(login=_slow_login)
    field.value = "123456"

    async def both():
        await asyncio.gather(field.on_submit(None), button(screen, "Sign in").on_click(None))

    asyncio.run(both())
    api.login_with_code.assert_called_once()


def test_code_screen_right_code_signs_in_and_forgets_the_challenge(monkeypatch):
    done = AsyncMock()
    monkeypatch.setattr(authenticator_views, "complete_login", done)
    page, api, screen, field = _code_screen()
    field.value = "abcd-efgh"
    asyncio.run(field.on_submit(None))
    api.login_with_code.assert_called_once_with("ch-1", "abcd-efgh")
    done.assert_awaited_once_with(page, api)
    assert login_challenge.current(page) is None


def test_back_forgets_the_challenge_and_the_password():
    page, _, screen, _ = _code_screen()
    page._auth_draft = {"username": "alice", "password": "pw"}
    back = next(c for c in walk(screen) if isinstance(c, ft.IconButton))
    back.on_click(None)
    assert page.routes == ["/login"]
    assert login_challenge.current(page) is None
    assert page._auth_draft == {"username": "alice"}  # the e-mail or username stays as typed


def test_setup_sign_in_failure_shows_why_and_keeps_the_screen(monkeypatch):
    """Regression: a failed sign-in after the codes were saved had no message at all."""
    done = AsyncMock(side_effect=ApiError(500, "The server is busy, please try again"))
    monkeypatch.setattr(authenticator_views, "complete_login", done)
    page, api = FakePage(), MagicMock(spec=ApiClient)
    page.store["login_challenge"] = "ch-1"
    api.authenticator_begin.return_value = SECRET
    api.authenticator_confirm.return_value = ["r1"]
    screen = authenticator_views.setup_view(page, api)
    run_tasks(page)
    field = of_type(screen, ft.TextField)[0]
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    asyncio.run(button(screen, "I saved them").on_click(None))
    assert "The server is busy, please try again" in texts(screen)
    assert login_challenge.current(page) == "ch-1"


def test_setup_screen_signs_in_after_the_codes_are_saved(monkeypatch):
    done = AsyncMock()
    monkeypatch.setattr(authenticator_views, "complete_login", done)
    page, api = FakePage(), MagicMock(spec=ApiClient)
    page.store["login_challenge"] = "ch-1"
    api.authenticator_begin.return_value = SECRET
    api.authenticator_confirm.return_value = ["r1"]
    screen = authenticator_views.setup_view(page, api)
    run_tasks(page)
    field = of_type(screen, ft.TextField)[0]
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    api.authenticator_confirm.assert_called_once_with("123456", "ch-1")
    asyncio.run(button(screen, "I saved them").on_click(None))
    done.assert_awaited_once_with(page, api)
    assert login_challenge.current(page) is None


def test_setup_codes_can_be_saved_again_when_the_sign_in_after_them_fails(monkeypatch):
    """Regression: the failed sign-in showed its error, but "I saved them" stayed disabled, stranding the codes."""
    done = AsyncMock(side_effect=ApiError(500, "The server is busy, please try again"))
    monkeypatch.setattr(authenticator_views, "complete_login", done)
    page, api = FakePage(), MagicMock(spec=ApiClient)
    page.store["login_challenge"] = "ch-1"
    api.authenticator_begin.return_value = SECRET
    api.authenticator_confirm.return_value = ["r1"]
    screen = authenticator_views.setup_view(page, api)
    run_tasks(page)
    field = of_type(screen, ft.TextField)[0]
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    saved = button(screen, "I saved them")
    asyncio.run(saved.on_click(None))
    assert saved.disabled is False
    asyncio.run(saved.on_click(None))
    assert done.await_count == 2
    assert login_challenge.current(page) == "ch-1"  # the sign-in failed: the challenge is kept for the next try
