#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:11:12.179359
Revised: 2026/12/14 18:12:12.252424

The export's Download: one at a time. A tap while a download is on its way (fetching or waiting for the save dialog) is
ignored, so a double tap never starts a second download or a second save dialog. Every way a download ends frees it.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from test_export_data_view import _controls, _fake_page, _make_api

from api_client import ApiError
from views.profile.export_data_view import export_data_view


def _view(api, *, saved_path: str | None = None):
    queued: list = []
    tasks: list = []
    page = _fake_page()
    page.run_thread = lambda fn, *a, **k: queued.append(fn)  # the download waits for its worker, as on a device
    page.run_task = lambda fn, *a: tasks.append((fn, a))
    picker = MagicMock()
    picker.save_file = AsyncMock(return_value=saved_path)
    with patch("views.profile.export_data_view.ft.FilePicker", return_value=picker):
        view = export_data_view(page, api)
    while queued:  # the view's own status load runs first: it sets the Download button up
        queued.pop(0)()
    queued.clear()
    button = next(c for c in _controls(view) if getattr(c, "tooltip", None) == "Download")
    return button, queued, tasks


def _ready_api():
    api = _make_api("ready")
    api.token = None
    api.download_export = MagicMock(return_value=("export.zip", b"data"))
    return api


def test_a_second_tap_while_the_download_is_on_its_way_starts_nothing():
    button, queued, _tasks = _view(_ready_api())
    button.on_click(None)
    button.on_click(None)
    assert len(queued) == 1


def test_a_failed_download_frees_the_button_for_the_next_tap():
    api = _ready_api()
    api.download_export.side_effect = ConnectionError("network")
    button, queued, _tasks = _view(api)
    button.on_click(None)
    queued.pop()()
    button.on_click(None)
    assert len(queued) == 1


def test_a_download_that_signs_out_frees_the_button_too():
    api = _ready_api()
    api.download_export.side_effect = ApiError(401, "expired")
    button, queued, _tasks = _view(api)
    button.on_click(None)
    with patch("views.profile.export_data_view.handle_401", return_value=True):
        queued.pop()()
    button.on_click(None)
    assert len(queued) == 1


def test_the_save_dialog_holds_the_download_until_it_closes():
    button, queued, tasks = _view(_ready_api(), saved_path=None)
    button.on_click(None)
    queued.pop()()
    assert len(tasks) == 1  # the save dialog is on its way
    button.on_click(None)
    assert queued == []  # a tap while it is open starts no second download
    save, args = tasks.pop()
    asyncio.run(save(*args))  # the dialog is closed without a file
    button.on_click(None)
    assert len(queued) == 1
