#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.232604
Revised: 2026/11/25 09:42:55.621778

One action at a time, for a control that must not submit twice.

Disabling the button is not enough: the second tap is already on its way when
the first one is handled, so it is refused here, on the event loop, before
anything is sent.
"""

from collections.abc import Callable

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.ui import run_action


class SingleAction:
    """`run_action` that ignores a call while the previous one, `on_success`
    included, is still running."""

    def __init__(self, page: ft.Page, api: ApiClient, on_error: Callable[[str], None]):
        self._page = page
        self._api = api
        self._on_error = on_error
        self._running = False

    def run(
        self,
        action: Callable[[], object],
        on_success: Callable[[], object],
        busy_control: ft.Control | None = None,
    ) -> None:
        if self._running:
            return
        self._running = True

        def failed(message: str) -> None:
            self._running = False
            self._on_error(message)

        def succeeded() -> None:
            try:
                on_success()
            finally:
                self._running = False

        run_action(
            self._page,
            self._api,
            action,
            on_error=failed,
            unreachable_msg=tr(self._page)("Cannot reach server"),
            on_success=succeeded,
            busy_control=busy_control,
        )
