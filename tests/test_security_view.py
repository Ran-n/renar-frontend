#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:36:26.953606
Revised: 2026/12/23 12:38:54.452899

Profile › Security (views/profile/security_view.py): off shows "Turn on" and runs the
set-up in place; on shows the recovery codes left, "New recovery codes" and "Turn off"
(hidden with a reason when the account needs it); both ask for a code in place,
refuse an empty one, show a wrong one's reason without signing out, and end a session
the server says is over.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest
from tests_support_authenticator import SECRET, FakePage, button, of_type, run_tasks, texts

from api_client import ApiClient, ApiError
from views.profile import security_view

OFF = {"enabled": False, "required": False, "recovery_codes_left": 0}
ON = {"enabled": True, "required": False, "recovery_codes_left": 7}
REQUIRED = {"enabled": True, "required": True, "recovery_codes_left": 10}


def _screen(status=ON):
    page, api = FakePage(), MagicMock(spec=ApiClient)
    if isinstance(status, Exception):
        api.authenticator_status.side_effect = status
    else:
        api.authenticator_status.return_value = status
    view = security_view.security_view(page, api)
    run_tasks(page)
    return page, api, view


def _give_password(control) -> None:
    """The set-up's first step for a signed-in user."""
    field = of_type(control, ft.TextField)[0]
    field.value = "pw-1"
    asyncio.run(field.on_submit(None))


def test_off_offers_turn_on():
    _, _, view = _screen(OFF)
    assert "Authenticator: off" in texts(view)
    button(view, "Turn on")


def test_turn_on_runs_the_set_up_in_place_then_reloads():
    page, api, view = _screen(OFF)
    api.authenticator_begin.return_value = SECRET
    api.authenticator_confirm.return_value = ["r1"]
    asyncio.run(button(view, "Turn on").on_click(None))
    _give_password(view)
    api.authenticator_begin.assert_called_once_with(None, "pw-1")
    field = of_type(view, ft.TextField)[0]
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    api.authenticator_confirm.assert_called_once_with("123456", None)
    api.authenticator_status.return_value = ON
    asyncio.run(button(view, "I saved them").on_click(None))
    assert "Authenticator: on" in texts(view)


def test_on_shows_codes_left_and_turn_off():
    _, _, view = _screen(ON)
    assert {"Authenticator: on", "7 recovery codes left"} <= set(texts(view))
    button(view, "Turn off")


def test_required_hides_turn_off_and_says_why():
    _, _, view = _screen(REQUIRED)
    assert "Your account needs it, so it can't be turned off." in texts(view)
    with pytest.raises(AssertionError):
        button(view, "Turn off")


def test_load_failure_shows_why_and_a_retry_that_loads_again():
    page, api, view = _screen(ApiError(500, "The server is busy, please try again"))
    assert "The server is busy, please try again" in texts(view)
    api.authenticator_status.side_effect = None
    api.authenticator_status.return_value = ON
    asyncio.run(button(view, "Try again").on_click(None))
    assert "Authenticator: on" in texts(view)


def test_a_status_without_a_count_shows_none_left_instead_of_a_spinner():
    """Regression: a null count raised, and the screen stayed on its spinner."""
    _, _, view = _screen({"enabled": True, "required": False, "recovery_codes_left": None})
    assert "0 recovery codes left" in texts(view)


@pytest.mark.parametrize(("left", "text"), [(1, "1 recovery code left"), (2, "2 recovery codes left")])
def test_one_code_left_is_said_in_the_singular(left, text):
    _, _, view = _screen({"enabled": True, "required": False, "recovery_codes_left": left})
    assert text in texts(view)


def test_expired_session_goes_to_login():
    page, api, _ = _screen(ApiError(401, "Invalid or expired token"))
    api.logout.assert_called_once()
    assert page.routes == ["/login"]


def _ask(view, label):
    button(view, label).on_click(None)
    return of_type(view, ft.TextField)[0]


def test_turn_off_needs_a_code_then_reloads():
    page, api, view = _screen(ON)
    field = _ask(view, "Turn off")
    asyncio.run(button(view, "Confirm").on_click(None))
    assert "Enter the code" in texts(view)
    api.authenticator_disable.assert_not_called()
    api.authenticator_status.return_value = OFF
    field.value = "123 456"
    asyncio.run(field.on_submit(None))
    api.authenticator_disable.assert_called_once_with("123456")
    assert "Authenticator: off" in texts(view)


def test_wrong_code_shows_why_and_keeps_the_session(monkeypatch):
    focus = AsyncMock()
    monkeypatch.setattr(ft.TextField, "focus", focus)
    page, api, view = _screen(ON)
    api.authenticator_disable.side_effect = ApiError(400, "Wrong authenticator code")
    field = _ask(view, "Turn off")
    field.value = "000000"
    asyncio.run(field.on_submit(None))
    assert "Wrong authenticator code" in texts(view)
    api.logout.assert_not_called()
    assert button(view, "Confirm").disabled is False
    focus.assert_awaited_once()  # Enter took the focus away; the field takes it back


def test_session_over_while_asking_goes_to_login():
    page, api, view = _screen(ON)
    api.authenticator_new_codes.side_effect = ApiError(401, "Invalid or expired token")
    field = _ask(view, "New recovery codes")
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    run_tasks(page)
    api.logout.assert_called_once()
    assert page.routes == ["/login"]


def test_new_codes_are_shown_once_then_back_to_status():
    page, api, view = _screen(ON)
    api.authenticator_new_codes.return_value = ["n1", "n2"]
    field = _ask(view, "New recovery codes")
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    assert {"n1", "n2"} <= set(texts(view))
    asyncio.run(button(view, "I saved them").on_click(None))
    assert "Authenticator: on" in texts(view)


def test_cancel_goes_back_to_status():
    page, api, view = _screen(ON)
    _ask(view, "Turn off")
    asyncio.run(button(view, "Cancel").on_click(None))
    assert "Authenticator: on" in texts(view)
    api.authenticator_disable.assert_not_called()


def test_a_second_tap_while_sending_sends_nothing():
    page, api, view = _screen(ON)
    field = _ask(view, "Turn off")
    field.value = "123456"
    button(view, "Confirm").disabled = True  # the first tap's request is still out
    asyncio.run(field.on_submit(None))
    api.authenticator_disable.assert_not_called()


def test_a_second_turn_on_tap_while_the_set_up_runs_starts_no_second_one():
    page, api, view = _screen(OFF)
    api.authenticator_begin.return_value = SECRET
    turn_on = button(view, "Turn on")
    asyncio.run(turn_on.on_click(None))
    asyncio.run(turn_on.on_click(None))  # the tap that was already on its way when the first set-up opened
    assert len(of_type(view, ft.TextField)) == 1
    _give_password(view)
    api.authenticator_begin.assert_called_once()


def test_turn_on_works_again_once_the_codes_are_saved_and_the_account_is_off():
    page, api = FakePage(), MagicMock(spec=ApiClient)
    api.authenticator_status.return_value = OFF
    api.authenticator_begin.return_value = SECRET
    api.authenticator_confirm.return_value = ["r1"]
    screen = security_view._Security(page, api)
    asyncio.run(screen.load())
    asyncio.run(button(screen.body, "Turn on").on_click(None))
    _give_password(screen.body)
    field = of_type(screen.body, ft.TextField)[0]
    field.value = "123456"
    asyncio.run(field.on_submit(None))
    api.authenticator_status.return_value = ON
    asyncio.run(button(screen.body, "I saved them").on_click(None))
    api.authenticator_status.return_value = OFF
    asyncio.run(screen.load())
    asyncio.run(button(screen.body, "Turn on").on_click(None))
    _give_password(screen.body)
    assert api.authenticator_begin.call_count == 2
