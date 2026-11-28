#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 10:52:54.874511
Revised: 2026/11/25 10:53:02.997654

Tests for views/ui.py `close_dialog`: on a real Flet page a SnackBar shown over
a dialog is not closed in its place.
"""

import asyncio
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import msgpack
import pytest
from flet.controls.base_control import BaseControl
from flet.messaging.protocol import configure_encode_object_for_msgpack
from flet.messaging.session import Session
from tests_support_dialogs import add_dialogs

from api_client import ApiClient
from views.confirm_dialog import Confirmation, open_confirm_dialog
from views.title.watch_events_dialog import WatchEventsDialog, WatchScope
from views.ui import close_dialog

SRC = Path(__file__).resolve().parent.parent / "src" / "renar_frontend"


def _encode(body):
    packed = msgpack.packb(body, default=configure_encode_object_for_msgpack(BaseControl))
    return msgpack.unpackb(packed, strict_map_key=False)


class _Connection:
    def __init__(self, loop):
        self.loop = loop
        self.pubsubhub = MagicMock()
        self.sent: list = []

    def send_message(self, message):
        self.sent.append(_encode(message.body))


async def _close_under_a_snackbar():
    connection = _Connection(asyncio.get_running_loop())
    session = Session(connection)
    _encode(session.get_page_patch())
    dialog, snackbar = ft.AlertDialog(title=ft.Text("Name")), ft.SnackBar(ft.Text("Failed"))
    session.page.show_dialog(dialog)
    session.page.show_dialog(snackbar)
    await asyncio.sleep(0)
    connection.sent.clear()
    close_dialog(session.page, dialog)
    await asyncio.sleep(0)
    return dialog, snackbar, repr(connection.sent)


def test_the_dialog_is_closed_not_the_snackbar_over_it():
    dialog, snackbar, sent = asyncio.run(_close_under_a_snackbar())
    assert (dialog.open, snackbar.open) == (False, True)
    assert "'open', False" in sent  # the client is told


def test_nothing_closes_whatever_opened_last():
    calls = {p.name for p in SRC.rglob("*.py") if re.search(r"pop_dialog\(", p.read_text(encoding="utf-8"))}
    assert calls == set()


@pytest.fixture
def page():
    fake = SimpleNamespace(_renar_lang="en", update=lambda: None, theme_mode=ft.ThemeMode.DARK)
    fake.run_thread = lambda fn, *args: fn(*args)
    add_dialogs(fake)
    return fake


def _open_dialogs(page):
    return [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]


@pytest.mark.parametrize("button", [0, 1])
def test_a_question_closes_under_a_snackbar(page, button):
    open_confirm_dialog(page, Confirmation("Delete?", "For good", "Delete"), lambda: None)
    question = page._dialogs[0]
    page.show_dialog(ft.SnackBar(ft.Text("Failed")))
    question.actions[button].on_click(None)
    assert _open_dialogs(page) == []


def test_the_watch_history_closes_under_a_snackbar(page):
    api = MagicMock(spec=ApiClient)
    api.list_rewatch_events.return_value = []
    WatchEventsDialog(page, api, WatchScope(1, None, None), lambda summary: None).open("History", 300)
    dialog = page._dialogs[0]
    page.show_dialog(ft.SnackBar(ft.Text("Failed")))
    dialog.title.controls[1].on_click(None)
    assert _open_dialogs(page) == []
