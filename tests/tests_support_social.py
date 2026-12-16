#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:30:45.606685
Revised: 2026/12/14 04:43:11.294552

Shared fakes for the block/report tests: a synchronous fake Page that
records dialogs and snackbars, and helpers to read them back.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from api_client import ApiClient


def run_now(fn, *args, **kwargs):
    """Stand-in for page.run_task: a coroutine runs to completion at once.

    Inside a running loop (a click handler under test) nothing can be run
    to completion, so that coroutine is closed unrun and the caller's own
    assertions decide what the test sees."""
    coro = fn(*args, **kwargs)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    coro.close()
    return None


def route_to_navigate(page) -> None:
    """Makes a safe navigation (page.run_task + page.push_route, as go_back and navigate_safe use) land in
    page.navigate, run at once, so a test that asserts page.navigate sees every navigation."""

    async def push_route(route: str) -> None:
        page.navigate(route)

    page.push_route = push_route
    page.run_task = run_now


class FakePage(SimpleNamespace):
    """Hashable (branding keeps a WeakKeyDictionary of pages)."""

    __hash__ = object.__hash__


def fake_page(view_routes: tuple[str, ...] = ()) -> FakePage:
    """A Page whose threads run inline and whose dialogs land in
    `page.shown` (every show_dialog, in order) and `page.open_dialogs`
    (the ones not popped yet)."""
    session_store: dict = {}
    page = FakePage()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    route_to_navigate(page)
    page.navigated = []
    page.navigate = lambda route: page.navigated.append(route)
    page.views = [SimpleNamespace(route=r) for r in view_routes]
    page.height = 850
    page.width = 480
    page.session = SimpleNamespace(
        store=SimpleNamespace(set=lambda k, v: session_store.__setitem__(k, v), get=lambda k: session_store.get(k))
    )
    page.shown = []
    page.open_dialogs = []

    def show_dialog(dialog):
        dialog.open = True
        page.shown.append(dialog)
        if not isinstance(dialog, ft.SnackBar):
            page.open_dialogs.append(dialog)

    def update(*args):
        page.open_dialogs[:] = [dialog for dialog in page.open_dialogs if dialog.open]

    page.show_dialog = show_dialog
    page.update = update
    return page


def make_api() -> MagicMock:
    """MagicMock spec'd against the real client, so a renamed or removed
    ApiClient method fails the test instead of returning a fresh Mock."""
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = False
    return api


def alert_dialogs(page) -> list[ft.AlertDialog]:
    return [d for d in page.shown if isinstance(d, ft.AlertDialog)]


def snackbars(page) -> list[ft.SnackBar]:
    return [d for d in page.shown if isinstance(d, ft.SnackBar)]


def snackbar_texts(page) -> list[str]:
    return [s.content.value for s in snackbars(page)]


def menu_labels(menu: ft.PopupMenuButton) -> list[str]:
    return [item.content.value for item in menu.items]


def menu_item(menu: ft.PopupMenuButton, label: str) -> ft.PopupMenuItem:
    return next(item for item in menu.items if item.content.value == label)
