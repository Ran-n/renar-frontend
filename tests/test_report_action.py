#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:30:53.407193
Revised: 2026/12/13 22:48:14.591765

Tests for views/social/report_action.py, the report toggle shared by
comments, reviews and profiles: menu entry, state flip, and error paths.
"""

from unittest.mock import MagicMock

import flet as ft
import httpx
from tests_support_social import fake_page, make_api

from api_client import ApiError
from i18n import tr
from views.social.report_action import ReportCalls, report_menu_item, toggle_report


def _toggle(target: dict, api=None):
    page = fake_page()
    api = api or make_api()
    notify = MagicMock()
    on_changed = MagicMock()
    calls = ReportCalls(api.report_review, api.unreport_review, "Review reported")
    toggle_report(page, api, notify, tr(page), calls, target, on_changed)
    return api, notify, on_changed


def test_menu_item_for_an_unreported_target():
    item = report_menu_item(lambda s: s, {"reported_by_me": False}, None)
    assert item.content.value == "Report"
    assert item.icon == ft.Icons.FLAG_OUTLINED


def test_menu_item_for_a_reported_target():
    item = report_menu_item(lambda s: s, {"reported_by_me": True}, None)
    assert item.content.value == "Unreport"
    assert item.icon == ft.Icons.FLAG


def test_menu_item_defaults_to_unreported_when_the_flag_is_missing():
    """An older backend doesn't send `reported_by_me` on reviews/profiles."""
    assert report_menu_item(lambda s: s, {}, None).content.value == "Report"


def test_report_calls_api_flips_state_and_notifies():
    target = {"id": 5, "reported_by_me": False}
    api, notify, on_changed = _toggle(target)
    api.report_review.assert_called_once_with(5)
    api.unreport_review.assert_not_called()
    assert target["reported_by_me"] is True
    notify.assert_called_once_with("Review reported")
    on_changed.assert_called_once_with()


def test_unreport_calls_api_flips_state_and_notifies():
    target = {"id": 5, "reported_by_me": True}
    api, notify, on_changed = _toggle(target)
    api.unreport_review.assert_called_once_with(5)
    api.report_review.assert_not_called()
    assert target["reported_by_me"] is False
    notify.assert_called_once_with("Report removed")
    on_changed.assert_called_once_with()


def test_api_error_notifies_and_leaves_the_state_alone():
    api = make_api()
    api.report_review.side_effect = ApiError(400, "You can't report your own review")
    target = {"id": 5, "reported_by_me": False}
    api, notify, on_changed = _toggle(target, api)
    assert target["reported_by_me"] is False
    notify.assert_called_once_with("You can't report your own review", error=True)
    on_changed.assert_not_called()


def test_a_double_tap_sends_one_report():
    """The second tap lands while the first request is still on its way: it must be refused."""
    api = make_api()
    page = fake_page()
    notify = MagicMock()
    calls = ReportCalls(api.report_review, api.unreport_review, "Review reported")
    target = {"id": 9, "reported_by_me": False}
    pending = []
    page.run_thread = lambda fn, *a, **k: pending.append(fn)  # the request runs later, as on a worker
    toggle_report(page, api, notify, tr(page), calls, target, MagicMock())
    toggle_report(page, api, notify, tr(page), calls, target, MagicMock())
    for fn in pending:
        fn()
    api.report_review.assert_called_once_with(9)


def test_a_failed_report_releases_the_target_for_a_retry():
    api = make_api()
    api.report_review.side_effect = ApiError(400, "nope")
    target = {"id": 10, "reported_by_me": False}
    _toggle(target, api)
    api.report_review.side_effect = None
    api, notify, on_changed = _toggle(target, api)
    api.report_review.assert_called_with(10)
    assert target["reported_by_me"] is True


def test_unreachable_server_shows_the_generic_message():
    api = make_api()
    api.report_review.side_effect = httpx.ConnectError("boom")
    target = {"id": 5, "reported_by_me": False}
    api, notify, on_changed = _toggle(target, api)
    assert target["reported_by_me"] is False
    notify.assert_called_once_with("Cannot reach server", error=True)
    on_changed.assert_not_called()
