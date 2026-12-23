#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:36:03.360102
Revised: 2026/12/23 12:38:54.424476

The authenticator set-up (views/auth/login_challenge.py, authenticator_setup.py,
recovery_codes.py): the challenge kept only in the session store, the QR code always
black on white, the key grouped by four, the set-up's steps and failures, and the
recovery codes shown once with Copy.
"""

import asyncio
import base64
import io
import time
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from PIL import Image
from tests_support_authenticator import SECRET, FakePage, button, of_type, texts, walk

from api_client import AUTHENTICATOR_REQUIRED, CODE_REQUIRED, ApiClient, ApiError, LoginChallenge
from views.auth import login_challenge
from views.auth.authenticator_setup import AuthenticatorSetup, SetupFlow, grouped, qr_png_b64
from views.auth.recovery_codes import recovery_codes

# ---------- login_challenge ----------


@pytest.mark.parametrize(
    ("detail", "route"),
    [(CODE_REQUIRED, login_challenge.CODE_ROUTE), (AUTHENTICATOR_REQUIRED, login_challenge.SETUP_ROUTE)],
)
def test_remember_keeps_the_challenge_and_picks_the_screen(detail, route):
    page = FakePage()
    assert login_challenge.remember(page, LoginChallenge(401, detail, "ch-1")) == route
    assert login_challenge.current(page) == "ch-1"
    login_challenge.forget(page)
    assert login_challenge.current(page) is None


# ---------- set-up helpers ----------


def test_qr_code_is_black_on_white_png():
    image = Image.open(io.BytesIO(base64.b64decode(qr_png_b64(SECRET["otpauth_uri"])))).convert("RGB")
    assert {color for _, color in image.getcolors()} == {(0, 0, 0), (255, 255, 255)}
    assert image.getpixel((0, 0)) == (255, 255, 255)


def test_key_is_grouped_by_four():
    assert grouped("ABCDEFGHIJ") == "ABCD EFGH IJ"


# ---------- AuthenticatorSetup ----------


def _setup(challenge="ch-1", begin=None, confirm=None):
    page, api = FakePage(), MagicMock(spec=ApiClient)
    api.authenticator_begin.side_effect = begin or (lambda challenge=None, password=None: SECRET)
    api.authenticator_confirm.side_effect = confirm or (lambda code, challenge=None: ["r1", "r2"])
    finished = AsyncMock()
    setup = AuthenticatorSetup(page, api, SetupFlow(challenge=challenge, on_finished=finished))
    asyncio.run(setup.start())
    return page, api, setup, finished


def test_setup_shows_qr_key_and_code_field():
    page, api, setup, _ = _setup()
    api.authenticator_begin.assert_called_once_with("ch-1")
    assert len(of_type(setup.control, ft.Image)) == 1
    assert "ABCD EFGH IJKL MNOP" in texts(setup.control)
    assert setup.code in list(walk(setup.control))


def test_the_key_row_lets_the_key_wrap_so_the_copy_button_stays_on_screen():
    _, _, setup, _ = _setup()
    key_row = next(
        c
        for c in walk(setup.control)
        if isinstance(c, ft.Row)
        and c.controls
        and isinstance(c.controls[0], ft.Text)
        and "ABCD" in (c.controls[0].value or "")
    )
    key_text, copy_button = key_row.controls
    assert key_text.expand is True
    assert isinstance(copy_button, ft.IconButton)


def _signed_in_setup(**answers):
    page, api, setup, finished = _setup(challenge=None, **answers)
    api.authenticator_begin.assert_not_called()  # nothing is asked before the password
    return page, api, setup, finished


def test_a_signed_in_user_gives_the_password_before_the_qr_code():
    _, api, setup, _ = _signed_in_setup()
    assert of_type(setup.control, ft.Image) == []
    assert setup.password.password is True
    setup.password.value = "pw-1"
    asyncio.run(setup.password.on_submit(None))
    api.authenticator_begin.assert_called_once_with(None, "pw-1")
    assert len(of_type(setup.control, ft.Image)) == 1
    assert not setup.password.value


def test_the_password_step_without_a_password_asks_for_it():
    _, api, setup, _ = _signed_in_setup()
    asyncio.run(button(setup.control, "Next").on_click(None))
    assert setup.error.value == "Enter your current password"
    api.authenticator_begin.assert_not_called()


def test_a_wrong_password_keeps_the_step_and_can_be_typed_again():
    _, api, setup, _ = _signed_in_setup(begin=ApiError(400, "Current password is incorrect"))
    setup.password.focus = AsyncMock()
    setup.password.value = "wrong"
    asyncio.run(setup.send_password(None))
    assert setup.error.visible and setup.error.value == "Current password is incorrect"
    assert setup.next_button.disabled is False
    setup.password.focus.assert_awaited_once()
    api.authenticator_begin.side_effect = lambda challenge=None, password=None: SECRET
    asyncio.run(setup.send_password(None))
    assert len(of_type(setup.control, ft.Image)) == 1


def test_enter_and_a_tap_together_send_the_password_once():
    def slow(_challenge, _password):
        time.sleep(0.05)
        return SECRET

    _, api, setup, _ = _signed_in_setup(begin=slow)
    setup.password.value = "pw-1"

    async def both():
        await asyncio.gather(setup.send_password(None), setup.send_password(None))

    asyncio.run(both())
    api.authenticator_begin.assert_called_once()


def test_setup_that_cannot_start_shows_why_and_try_again():
    _, api, setup, _ = _setup(begin=ApiError(409, "An authenticator is already on for this account"))
    assert texts(setup.control) == ["An authenticator is already on for this account"]
    button(setup.control, "Try again")
    api.authenticator_begin.side_effect = lambda challenge=None, password=None: SECRET
    asyncio.run(button(setup.control, "Try again").on_click(None))
    assert len(of_type(setup.control, ft.Image)) == 1


def test_a_secret_this_build_cannot_read_shows_why_and_try_again():
    """Regression: a bad answer left the spinner forever, with no way out."""
    _, api, setup, _ = _setup(begin=lambda challenge=None, password=None: {"secret": "ABCD EFGH"})
    assert "Something went wrong" in texts(setup.control)
    api.authenticator_begin.side_effect = lambda challenge=None, password=None: SECRET
    asyncio.run(button(setup.control, "Try again").on_click(None))
    assert "ABCD EFGH IJKL MNOP" in texts(setup.control)


def _slow_confirm(_code, _challenge=None):
    # A real request takes time: the first call is still in flight when the second tap arrives.
    time.sleep(0.05)
    return ["r1", "r2"]


def test_enter_and_a_tap_together_send_the_code_once():
    _, api, setup, _ = _setup(confirm=_slow_confirm)
    setup.code.value = "123456"

    async def both():
        await asyncio.gather(setup.confirm(None), setup.confirm(None))

    asyncio.run(both())
    api.authenticator_confirm.assert_called_once()


def test_setup_without_a_code_asks_for_it():
    page, api, setup, _ = _setup()
    asyncio.run(setup.confirm(None))
    assert setup.error.visible and setup.error.value == "Enter the code"
    api.authenticator_confirm.assert_not_called()


def test_setup_wrong_code_keeps_the_screen(monkeypatch):
    focus = AsyncMock()
    monkeypatch.setattr(ft.TextField, "focus", focus)
    page, api, setup, finished = _setup(confirm=ApiError(400, "Wrong authenticator code"))
    setup.code.value = "000 000"
    asyncio.run(setup.confirm(None))
    api.authenticator_confirm.assert_called_once_with("000000", "ch-1")
    assert setup.error.value == "Wrong authenticator code"
    assert setup.confirm_button.disabled is False
    focus.assert_awaited_once()  # Enter took the focus away; the field takes it back
    finished.assert_not_awaited()


def test_setup_right_code_shows_the_recovery_codes():
    page, api, setup, finished = _setup(challenge=None)
    setup.code.value = "123456"
    asyncio.run(setup.confirm(None))
    api.authenticator_confirm.assert_called_once_with("123456", None)
    assert {"r1", "r2", "Recovery codes"} <= set(texts(setup.control))
    asyncio.run(button(setup.control, "I saved them").on_click(None))
    finished.assert_awaited_once()


# ---------- recovery codes ----------


def test_copy_puts_every_code_on_the_clipboard():
    page, saved = FakePage(), AsyncMock()
    column = recovery_codes(page, ["aaaa-bbbb", "cccc-dddd"], saved)
    clipboard = MagicMock(set=AsyncMock())
    with patch("flet.Clipboard", return_value=clipboard):
        asyncio.run(button(column, "Copy").on_click(None))
    clipboard.set.assert_awaited_once_with("aaaa-bbbb\ncccc-dddd")
    saved.assert_not_awaited()
