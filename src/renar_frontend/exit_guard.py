#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:43:33.195167
Revised: 2026/11/25 09:43:59.240171

"Press back again to exit" on Android.

Flet's `page.on_view_pop` never fires for the last view left: Android's back
then closes the window at once. Only a view that says it can't be popped is
asked first, so the first view of the stack says so here, and lets go on a
second press that comes soon enough.
"""

import time

import flet as ft

from i18n import tr

# How long the hint stays up, and how soon the second press must come.
_CONFIRM_S = 2.0


class ExitGuard:
    """Asks for a second Back before the app closes from its first screen."""

    def __init__(self, page: ft.Page):
        self._page = page
        self._asked_at: float | None = None

    def protect(self) -> None:
        """Guard the first view of the stack. Call it whenever the stack changes.

        A no-op off Android: a browser and a desktop window have no such button,
        and an iPhone can't go back from its first screen.
        """
        page = self._page
        if page.web or page.platform != ft.PagePlatform.ANDROID or not page.views:
            return
        page.views[0].can_pop = False
        page.views[0].on_confirm_pop = self._confirm

    async def _confirm(self, e: ft.ControlEvent) -> None:
        now = time.monotonic()
        leaving = self._asked_at is not None and now - self._asked_at <= _CONFIRM_S
        self._asked_at = None if leaving else now
        if not leaving:
            hint = ft.Text(tr(self._page)("Press back again to exit"))
            self._page.show_dialog(ft.SnackBar(hint, duration=int(_CONFIRM_S * 1000)))
        await e.control.confirm_pop(leaving)
