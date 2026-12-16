#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:41:52.907634
Revised: 2026/12/14 18:10:58.049327

Profile › Security: the account's authenticator. Off: "Turn on" runs the set-up in
place (authenticator_setup.py). On: how many recovery codes are left, "New recovery
codes" and "Turn off", each asking for a current code in place (no dialog) before the
server acts. An account with a role must keep one (renar-backend), so for it "Turn off"
is hidden and a line says why. Once on, signing in asks for its code after the password.
"""

import asyncio
import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from branding.text_colors import text_error
from branding.themes import themed_view
from i18n import tr
from views.auth.authenticator_setup import AuthenticatorSetup, SetupFlow
from views.auth.recovery_codes import recovery_codes
from views.ui import api_error_message, back_button, handle_401, loading_row, set_field_error

_log = logging.getLogger(__name__)

ROUTE = "/security"


class _Security:
    def __init__(self, page: ft.Page, api: ApiClient):
        self.page, self.api, self._ = page, api, tr(page)
        self.body = ft.Column([loading_row(page)], spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        # True while the set-up runs: a second "Turn on" tap already on its way must not start another one
        self._setup_open = False

    def show(self, controls: list[ft.Control]) -> None:
        self.body.controls = controls
        self.page.update()

    async def load(self, e=None) -> None:
        self.show([loading_row(self.page)])
        try:
            status = await asyncio.to_thread(self.api.authenticator_status)
            controls = self._on(status) if status.get("enabled") else self._off()
        except ApiError as err:
            if not handle_401(self.page, self.api, err):
                self._failed(err)
            return
        except Exception as err:
            self._failed(err)
            return
        self.show(controls)

    def _failed(self, err: Exception) -> None:
        """The reason, and a Try again that loads the status once more."""
        _ = self._
        self.show([
            ft.Text(api_error_message(err, _), color=text_error()),
            ft.OutlinedButton(_("Try again"), icon=ft.Icons.REFRESH, on_click=self.load),
        ])

    def _off(self) -> list[ft.Control]:
        _ = self._
        return [
            ft.Text(_("Authenticator: off"), size=16, weight=ft.FontWeight.W_600),
            ft.Text(_("Turn it on and signing in asks for a code from your authenticator app after the password.")),
            ft.FilledButton(_("Turn on"), icon=ft.Icons.SECURITY, on_click=self._turn_on),
        ]

    def _on(self, status: dict) -> list[ft.Control]:
        _ = self._
        left = int(status.get("recovery_codes_left") or 0)  # null from the server counts as none
        controls = [
            ft.Text(_("Authenticator: on"), size=16, weight=ft.FontWeight.W_600),
            ft.Text(self._left_text(left)),
            ft.OutlinedButton(_("New recovery codes"), on_click=lambda e: self._ask_code(self._new_codes)),
        ]
        if status.get("required"):
            controls.append(ft.Text(_("Your account needs it, so it can't be turned off."), italic=True))
        else:
            controls.append(ft.TextButton(_("Turn off"), on_click=lambda e: self._ask_code(self._turn_off)))
        return controls

    def _left_text(self, left: int) -> str:
        """The singular for one code left, the plural for any other count."""
        if left == 1:
            return self._("1 recovery code left")
        return self._("{n} recovery codes left").format(n=left)

    async def _turn_on(self, e) -> None:
        if self._setup_open:
            return
        self._setup_open = True
        setup = AuthenticatorSetup(self.page, self.api, SetupFlow(challenge=None, on_finished=self._setup_finished))
        self.show([setup.control])
        try:
            await setup.start()
        except BaseException:
            self._setup_open = False
            raise

    async def _setup_finished(self, e=None) -> None:
        self._setup_open = False
        await self.load()

    def _ask_code(self, action: Callable) -> None:
        """A code field in place, then ``action(code)``; Cancel goes back to the status."""
        _ = self._
        field = ft.TextField(label=_("Code"), width=320, autofill_hints=[ft.AutofillHint.ONE_TIME_CODE])
        error = ft.Text(color=text_error(), visible=False, width=320)
        send = ft.FilledButton(_("Confirm"))

        async def confirm(e):
            code = (field.value or "").replace(" ", "")
            if not code:
                set_field_error(self.page, error, _("Enter the code"))
                return
            if send.disabled:  # one tap sends one code: a second would be refused as already used
                return
            send.disabled = True
            self.page.update()
            try:
                await action(code)
            except Exception as err:
                if isinstance(err, ApiError) and handle_401(self.page, self.api, err):
                    return
                send.disabled = False
                set_field_error(self.page, error, api_error_message(err, _))
                await field.focus()  # Enter took it away: the next code goes straight in

        field.on_submit = send.on_click = confirm
        buttons = ft.Row(
            [ft.TextButton(_("Cancel"), on_click=self.load), send],
            alignment=ft.MainAxisAlignment.CENTER,
        )
        self.show([ft.Text(_("Enter a current code from your authenticator app")), field, error, buttons])

    async def _new_codes(self, code: str) -> None:
        codes = await asyncio.to_thread(self.api.authenticator_new_codes, code)
        _log.info("new recovery codes made")
        self.show([recovery_codes(self.page, codes, self.load)])

    async def _turn_off(self, code: str) -> None:
        await asyncio.to_thread(self.api.authenticator_disable, code)
        _log.info("authenticator turned off")
        await self.load()


def security_view(page: ft.Page, api: ApiClient) -> ft.View:
    screen = _Security(page, api)
    page.run_task(screen.load)
    return themed_view(
        page,
        route=ROUTE,
        appbar=ft.AppBar(leading=back_button(page, "/profile"), title=ft.Text(tr(page)("Security"))),
        controls=[ft.Container(screen.body, alignment=ft.Alignment.TOP_CENTER, padding=16)],
        scroll=ft.ScrollMode.AUTO,
    )
