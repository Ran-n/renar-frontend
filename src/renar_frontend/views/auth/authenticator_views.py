#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:41:52.731989
Revised: 2026/12/15 18:48:23.759354

The sign-in screens after a right password, for an account whose authenticator must
be used (renar-backend): the code screen (6 digits, or one of the recovery codes; the
one-time-code autofill hint, paste works) and, for an admin who has none yet, the
set-up screen (authenticator_setup.py), which signs in once the codes are saved. A
wrong code shows the server's reason and keeps the screen; Back returns to the
password. Without a pending challenge (it expired, or the app restarted) either screen
says so and offers only Back.

A code the server accepted is spent: if the signed-in part then fails (the account
could not be read, the device could not keep the token), the screen shows why and a
press of Sign in repeats only that part, never the code.
"""

import asyncio
import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import drawing_logo
from branding.text_colors import text_error
from branding.themes import themed_view
from i18n import tr
from views.auth import login_challenge
from views.auth.auth_views import complete_login, forget_password
from views.auth.authenticator_code import code_field, typed_code
from views.auth.authenticator_setup import AuthenticatorSetup, SetupFlow
from views.ui import api_error_message, handle_401, set_field_error

_log = logging.getLogger(__name__)


def _screen(page: ft.Page, route: str, controls: list[ft.Control]) -> ft.View:
    _ = tr(page)

    def back(e):
        login_challenge.forget(page)
        forget_password(page)
        page.navigate("/login")

    form = ft.Column(
        [
            drawing_logo(72, page=page),
            *controls,
            ft.IconButton(ft.Icons.ARROW_BACK, tooltip=_("Back to login"), on_click=back),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
    )
    body = ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER)
    return themed_view(page, route=route, controls=[ft.SafeArea(body, expand=True)])


def _expired(page: ft.Page, route: str) -> ft.View:
    _ = tr(page)
    return _screen(page, route, [ft.Text(_("This sign-in has expired; sign in again"), color=text_error())])


async def _complete(page: ft.Page, api: ApiClient, error: ft.Text) -> bool:
    """The signed-in part, after the code is accepted. A failure shows its reason on
    the screen and keeps the challenge, so the next press repeats only this part."""
    _ = tr(page)
    try:
        await complete_login(page, api)
    except Exception as err:
        if not (isinstance(err, ApiError) and handle_401(page, api, err)):
            set_field_error(page, error, api_error_message(err, _))
        return False
    login_challenge.forget(page)
    _log.info("signed in after an authenticator code")
    return True


class _CodeForm:
    """The code field and Sign in. A code goes out once, even on Enter and a tap
    together; once the server accepts it, a press of Sign in repeats only the
    signed-in part."""

    def __init__(self, page: ft.Page, api: ApiClient, challenge: str):
        _ = tr(page)
        self._page, self._api, self._challenge = page, api, challenge
        self._busy = False
        self._accepted = False
        self.error = ft.Text(color=text_error(), visible=False, width=320)
        self.sign_in = ft.FilledButton(_("Sign in"), width=320, on_click=self.submit)
        self.field = code_field(_("Code"), width=320, autofocus=True, on_submit=self.submit)

    async def submit(self, e=None) -> None:
        if self._busy:
            return  # Enter and a tap together: the code goes out once
        self._busy = True
        try:
            if self._accepted or await self._send_code():
                await self._sign_in()
        finally:
            self._busy = False

    async def _send_code(self) -> bool:
        _ = tr(self._page)
        code = typed_code(self.field)
        if not code:
            set_field_error(self._page, self.error, _("Enter the code"))
            return False
        self.sign_in.disabled = True
        self._page.update()
        try:
            await asyncio.to_thread(self._api.login_with_code, self._challenge, code)
        except Exception as err:
            self.sign_in.disabled = False
            set_field_error(self._page, self.error, api_error_message(err, _))
            await self.field.focus()  # Enter took it away: the next code goes straight in
            return False
        self._accepted = True
        return True

    async def _sign_in(self) -> None:
        self.sign_in.disabled = True
        self._page.update()
        if not await _complete(self._page, self._api, self.error):
            self.sign_in.disabled = False
            self._page.update()


def code_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    challenge = login_challenge.current(page)
    if challenge is None:
        return _expired(page, login_challenge.CODE_ROUTE)
    form = _CodeForm(page, api, challenge)
    lead = ft.Text(
        _("Enter the 6-digit code from your authenticator app, or one of your recovery codes."),
        width=320,
        text_align=ft.TextAlign.CENTER,
    )
    title = ft.Text(_("Authenticator code"), size=24, weight=ft.FontWeight.BOLD)
    return _screen(page, login_challenge.CODE_ROUTE, [title, lead, form.field, form.error, form.sign_in])


def setup_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    challenge = login_challenge.current(page)
    if challenge is None:
        return _expired(page, login_challenge.SETUP_ROUTE)
    error = ft.Text(color=text_error(), visible=False, width=320)

    async def signed_in(e=None) -> bool:
        return await _complete(page, api, error)  # False when it failed: the recovery codes stay on screen to retry

    setup = AuthenticatorSetup(page, api, SetupFlow(challenge=challenge, on_finished=signed_in))
    page.run_task(setup.start)
    title = ft.Text(_("Set up an authenticator"), size=24, weight=ft.FontWeight.BOLD)
    lead = ft.Text(
        _("Your account needs an authenticator before it can sign in."), width=320, text_align=ft.TextAlign.CENTER
    )
    return _screen(page, login_challenge.SETUP_ROUTE, [title, lead, setup.control, error])
