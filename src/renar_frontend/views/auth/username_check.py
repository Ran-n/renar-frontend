#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 21:29:51.976294
Revised: 2026/12/14 01:02:56.290714

The line under the signup's username field that says whether the name is free
while it is typed: "Checking…", then "Available", "Taken" or the form's own
reason for an invalid name. It asks renar-backend's GET /auth/username-available,
0.5 s after the last keystroke, only for names of 3 or more characters. A newer
keystroke makes a pending check give up, and an answer for a value no longer in
the field is dropped. A failed check (no network, 429, a backend without the
route) leaves the line empty and logs a WARNING: the Register button still
checks the name, so nobody is blocked, and the line never disables it.
The e-mail field is never checked live, so the screen can't reveal who has an
account.
"""

import asyncio
import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding.text_colors import text_accent, text_error
from i18n.server_text import server_text

_log = logging.getLogger(__name__)

DEBOUNCE_S = 0.5
MIN_LENGTH = 3


class UsernameCheck:
    """``control`` is the line to place right under the username field;
    ``on_change(value)`` runs on every change of the field (and once for a
    restored draft)."""

    def __init__(self, page: ft.Page, _: Callable[[str], str], api: ApiClient):
        self._page = page
        self._ = _
        self._api = api
        self._generation = 0  # bumped by every change: a check from an older one gives up
        self.icon = ft.Icon(ft.Icons.CHECK_CIRCLE, size=16, visible=False)
        self.text = ft.Text(size=12)
        self.control = ft.Row([self.icon, self.text], width=320, spacing=4, visible=False)

    def on_change(self, value: str | None) -> None:
        self._generation += 1
        name = (value or "").strip()
        if len(name) < MIN_LENGTH:
            if self.control.visible:
                self._clear()
                self._page.update()
            return
        self._page.run_task(self.check, name, self._generation)

    async def check(self, name: str, generation: int) -> None:
        """Wait out the pause in typing, then ask; drop the answer if the
        field changed meanwhile."""
        await asyncio.sleep(DEBOUNCE_S)
        if generation != self._generation:
            return
        self._paint(self._("Checking…"), ft.Colors.ON_SURFACE_VARIANT)
        self._page.update()
        try:
            result = await asyncio.to_thread(self._api.username_available, name)
        except ApiError as err:
            _log.warning("username check refused: HTTP %s", err.status_code)
            result = None
        except Exception:
            log_api_failure(_log, "username check failed")
            result = None
        if generation != self._generation:
            return
        self._show(result)
        self._page.update()

    def _show(self, result: dict | None) -> None:
        if result is None:
            self._clear()
        elif result.get("available"):
            self._paint(self._("Available"), text_accent(self._page, "green"))
            self.icon.visible = True
        elif result.get("reason") == "taken":
            self._paint(self._("Taken"), text_error())
        elif result.get("message"):
            self._show_refusal(result["message"])
        else:
            _log.warning("username check answered without a reason: %s", result)
            self._clear()

    def _show_refusal(self, message: str) -> None:
        """The server's reason a name can't be had, in the user's language; one the app has no words for is
        logged and left off the screen (Register still answers with the full reason)."""
        shown = server_text(message, self._)
        if shown is None:
            _log.warning("username check gave a reason the app has no words for")
            self._clear()
            return
        self._paint(shown, text_error())

    def _paint(self, message: str, color: str) -> None:
        self.text.value = message
        self.text.color = color
        self.icon.color = color
        self.icon.visible = False
        self.control.visible = True

    def _clear(self) -> None:
        self.text.value = ""
        self.icon.visible = False
        self.control.visible = False
