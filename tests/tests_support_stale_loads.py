#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:40:47.208456
Revised: 2026/12/14 01:40:47.208456

Fake page and text helpers for the tests of loads that a newer load overtakes.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import flet as ft
from tests_support_dialogs import add_dialogs
from tests_support_social import run_now


def page_with_queue(queue: list) -> SimpleNamespace:
    """A page whose worker calls are appended to `queue` until a test runs them itself."""
    store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.height = 850
    page.width = 480
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: queue.append(fn)
    page.run_task = run_now
    page.navigate = lambda route: None
    page.push_route = AsyncMock()
    page.show_dialog = lambda d: None
    page.views = []
    page.session = SimpleNamespace(
        store=SimpleNamespace(set=lambda k, v: store.__setitem__(k, v), get=lambda k: store.get(k))
    )
    add_dialogs(page)
    return page


def texts_of(ctrl) -> list[str]:
    """Every Text value under a control, through the attributes the views nest their rows in."""
    found: list[str] = []
    if isinstance(ctrl, ft.Text):
        found.append(ctrl.value)
    for attr in ("controls", "content", "title", "subtitle"):
        value = getattr(ctrl, attr, None)
        for child in value if isinstance(value, list) else [value]:
            if child is not None and not isinstance(child, str):
                found.extend(texts_of(child))
    return found


def notif(**overrides) -> dict:
    base = {"id": 1, "title": "New episode", "body": "Show X", "read": False, "media_item_id": None}
    base.update(overrides)
    return base


def list_named(name: str) -> dict:
    return {"id": 1, "name": name, "item_count": 0, "created_at": "2026-08-24T00:00:00", "updated_at": None}
