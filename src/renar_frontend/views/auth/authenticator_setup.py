#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:41:52.681119
Revised: 2026/12/13 22:25:39.178653

Setting up an authenticator, shared by the sign-in of an admin who has none yet (with
the sign-in's challenge) and Profile › Security (with the session): ask the server for
a new secret, show it as a QR code and as a key to type, take the first code the app
shows, then show the recovery codes once. The QR code is always black on white, in
both looks, so every scanner reads it. Nothing is turned on until the code is right.
"""

import asyncio
import base64
import io
import logging
from collections.abc import Callable
from dataclasses import dataclass

import flet as ft
import segno

from api_client import ApiClient
from branding.text_colors import text_error
from i18n import tr
from views.auth.recovery_codes import recovery_codes
from views.ui import api_error_message, loading_row, make_notifier, set_field_error

_log = logging.getLogger(__name__)


def qr_png_b64(uri: str) -> str:
    """The otpauth URI as a QR code PNG, base64 for ft.Image."""
    buf = io.BytesIO()
    segno.make(uri, error="m").save(buf, kind="png", scale=6, border=2, dark="#000000", light="#ffffff")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def grouped(secret: str) -> str:
    """The key in groups of four, easier to type: ``ABCD EFGH IJKL``."""
    return " ".join(secret[i : i + 4] for i in range(0, len(secret), 4))


@dataclass
class SetupFlow:
    """Where the set-up runs: ``challenge`` during a sign-in, None for the signed-in
    user; ``on_finished`` runs after "I saved them"."""

    challenge: str | None
    on_finished: Callable


class AuthenticatorSetup:
    """``control`` is the column to place; ``start()`` loads the new secret."""

    def __init__(self, page: ft.Page, api: ApiClient, flow: SetupFlow):
        _ = tr(page)
        self._page, self._api, self._, self._flow = page, api, _, flow
        self._busy = False
        self.control = ft.Column(
            [loading_row(page)], width=320, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER
        )
        self.code = ft.TextField(
            label=_("Code"), width=320, autofill_hints=[ft.AutofillHint.ONE_TIME_CODE], on_submit=self.confirm
        )
        self.error = ft.Text(color=text_error(), visible=False, width=320)
        self.confirm_button = ft.FilledButton(_("Turn on"), on_click=self.confirm)

    async def start(self, e=None) -> None:
        """Loads a new secret; a failure (the server's, or an answer this build cannot
        read) shows its reason and a Try again that starts over."""
        self.control.controls = [loading_row(self._page)]
        self._page.update()
        try:
            secret = await asyncio.to_thread(self._api.authenticator_begin, self._flow.challenge)
            steps = self._scan_step(secret)
        except Exception as err:
            self.control.controls = [
                ft.Text(api_error_message(err, self._), color=text_error()),
                ft.OutlinedButton(self._("Try again"), icon=ft.Icons.REFRESH, on_click=self.start),
            ]
            self._page.update()
            return
        self.control.controls = steps
        self._page.update()

    def _scan_step(self, secret: dict) -> list[ft.Control]:
        _ = self._
        notify = make_notifier(self._page)

        async def copy_key(e):
            await ft.Clipboard().set(secret["secret"])
            notify(_("Copied to clipboard"))

        return [
            ft.Text(
                _(
                    "Scan this QR code with your authenticator app, or type the key into it, "
                    "then enter the 6-digit code it shows."
                ),
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Container(
                ft.Image(src=qr_png_b64(secret["otpauth_uri"]), width=200, height=200),
                bgcolor=ft.Colors.WHITE,
                padding=8,
                border_radius=8,
            ),
            # The key is 39 characters: the text takes the row's free width and wraps, so the copy button stays on
            # screen on a phone (a bare Row let the button run off the right edge).
            ft.Row(
                [
                    ft.Text(
                        grouped(secret["secret"]),
                        font_family="monospace",
                        selectable=True,
                        expand=True,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.IconButton(ft.Icons.CONTENT_COPY, tooltip=_("Copy"), on_click=copy_key),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            self.code,
            self.error,
            self.confirm_button,
        ]

    async def confirm(self, e) -> None:
        if self._busy:
            return  # Enter and a tap together: one code goes out
        code = (self.code.value or "").replace(" ", "")
        if not code:
            set_field_error(self._page, self.error, self._("Enter the code"))
            return
        self._busy = True
        self.confirm_button.disabled = True
        self._page.update()
        try:
            codes = await asyncio.to_thread(self._api.authenticator_confirm, code, self._flow.challenge)
        except Exception as err:
            self.confirm_button.disabled = False
            set_field_error(self._page, self.error, api_error_message(err, self._))
            await self.code.focus()  # Enter took it away: the next code goes straight in
            return
        finally:
            self._busy = False
        _log.info("authenticator turned on")
        self.control.controls = [recovery_codes(self._page, codes, self._flow.on_finished)]
        self._page.update()
