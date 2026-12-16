#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.232604
Revised: 2026/12/14 01:30:31.920164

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

    @property
    def busy(self) -> bool:
        """True while a call runs, `on_success` included: a caller checks this before it moves its own control."""
        return self._running

    def claim(self) -> bool:
        """Take the one slot for an async action that `run` can't wrap (a coroutine). False when it is taken.
        Pair every True with `release()` in a `finally`."""
        if self._running:
            return False
        self._running = True
        return True

    def release(self) -> None:
        self._running = False

    def run(
        self,
        action: Callable[[], object],
        on_success: Callable[[], object],
        busy_control: ft.Control | None = None,
        *,
        on_error: Callable[[str], None] | None = None,
    ) -> None:
        # run_action drops a call whose busy control is still busy, without calling back: taking the flag then would
        # keep it for good
        if self._running or getattr(busy_control, "_renar_busy", False):
            return
        self._running = True

        def guarded_action() -> object:
            # a call that raises is answered through on_error or handled (a 401 sends the user to sign in), and the
            # latter calls neither callback: the flag is released here, before the exception goes on to run_action
            try:
                return action()
            except BaseException:
                self._running = False
                raise

        def failed(message: str) -> None:
            self._running = False
            (on_error or self._on_error)(message)

        def succeeded() -> None:
            try:
                on_success()
            finally:
                self._running = False

        run_action(
            self._page,
            self._api,
            guarded_action,
            on_error=failed,
            unreachable_msg=tr(self._page)("Cannot reach server"),
            on_success=succeeded,
            busy_control=busy_control,
        )
