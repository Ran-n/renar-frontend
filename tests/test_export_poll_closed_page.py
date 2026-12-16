#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:37:49.280049
Revised: 2026/12/14 01:37:49.280049
"""

import logging
from unittest.mock import patch

from test_export_data_view import _make_api, _poll_view


def test_a_closed_page_stops_the_poll_without_another_status_call(caplog):
    api = _make_api("queued")
    closed = {"on": False}

    def status():
        closed["on"] = True  # the user leaves the screen while the answer is on its way back
        return {"state": "queued", "error": ""}

    def closed_page_setup(api_, page):
        def update():
            if closed["on"]:
                raise RuntimeError("Event loop is closed")

        page.update = update
        api_.export_status.side_effect = status

    page, view, run_load = _poll_view(api, closed_page_setup)
    with patch("views.profile.export_data_view.time.sleep"), caplog.at_level(logging.INFO):
        run_load()
    assert api.export_status.call_count == 1
    assert any("session closed mid-update" in r.getMessage() for r in caplog.records)


def test_an_open_page_keeps_polling_until_the_export_is_ready(caplog):
    api = _make_api("queued")
    answers = iter([{"state": "processing", "error": ""}, {"state": "ready", "error": ""}])

    def setup(api_, page):
        api_.export_status.side_effect = lambda: next(answers)

    page, view, run_load = _poll_view(api, setup)
    with patch("views.profile.export_data_view.time.sleep"):
        run_load()
    assert api.export_status.call_count == 2
