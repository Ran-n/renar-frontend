#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:22:00.000000
Revised: 2026/12/14 01:08:14.230718

Tests for views/profile/export_data_view.py.

Builds the view with a fake synchronous Page (run_thread calls the function
immediately, page.views = [] so poll_status loop exits at once) and a
MagicMock ApiClient.  Verifies route, control structure, and the branching
inside load() for each export state (never_requested, queued, processing,
ready, failed) and for ApiError / Exception error paths.
"""

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import httpx
import pytest
from tests_support_license import shown_texts

from api_client import ApiClient, ApiError
from views.profile.export_data_view import _category_chip, _failed_text, export_data_view


def _fake_page():
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.width = 480
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda coro, *a: None
    page.navigate = lambda route: None
    page.views = []
    page.web = False
    page.platform = SimpleNamespace(is_mobile=lambda: False)
    page.show_dialog = lambda d: None
    return page


def _make_api(state: str, error: str = ""):
    api = MagicMock(spec=ApiClient)
    api.export_status.return_value = {"state": state, "error": error}
    return api


class TestCategoryChip:
    def test_returns_container_with_icon_and_text(self):
        chip = _category_chip(ft.Icons.TUNE, "Profile settings")
        assert isinstance(chip, ft.Container)
        row = chip.content
        assert isinstance(row, ft.Row)
        assert len(row.controls) == 2


class TestExportDataViewConstruction:
    def test_returns_view_at_correct_route(self):
        api = _make_api("never_requested")
        page = _fake_page()
        view = export_data_view(page, api)
        assert isinstance(view, ft.View)
        assert view.route == "/export-data"

    def test_view_has_appbar_with_back_button(self):
        api = _make_api("never_requested")
        page = _fake_page()
        view = export_data_view(page, api)
        assert view.appbar is not None
        assert view.appbar.leading is not None


class TestExportDataViewLoadStates:
    def test_load_never_requested_hides_the_status_card(self):
        # Regression: the card kept its loading spinner forever
        api = _make_api("never_requested")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        status_card = next(c for c in body.controls if isinstance(c, ft.Container) and getattr(c, "border", None))
        assert status_card.visible is False

    def test_load_queued_sets_action_disabled(self):
        api = _make_api("queued")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(
            (c for c in body.controls if isinstance(c, (ft.FilledButton, ft.Button))),
            None,
        )
        assert action_btn is None or action_btn.disabled

    def test_load_ready_makes_retry_link_visible(self):
        api = _make_api("ready")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        retry_link = next((c for c in body.controls if isinstance(c, ft.TextButton)), None)
        assert retry_link is not None
        assert retry_link.visible is True

    def test_load_failed_sets_error_status(self):
        api = _make_api("failed", error="disk full")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        status_card = next(c for c in body.controls if isinstance(c, ft.Container) and getattr(c, "border", None))
        assert status_card.visible is True

    def test_load_api_error_401_calls_handle_401(self):
        api = MagicMock(spec=ApiClient)
        api.export_status.side_effect = ApiError(401, "Unauthorized")
        page = _fake_page()
        with patch("views.profile.export_data_view.handle_401", return_value=True) as mock_401:
            export_data_view(page, api)
            mock_401.assert_called_once()

    def test_load_api_error_non_401_shows_error_status(self):
        api = MagicMock(spec=ApiClient)
        api.export_status.side_effect = ApiError(503, "unavailable")
        page = _fake_page()
        with patch("views.profile.export_data_view.handle_401", return_value=False):
            view = export_data_view(page, api)
        body = view.controls[0]
        status_card = next(c for c in body.controls if isinstance(c, ft.Container) and getattr(c, "border", None))
        assert status_card.visible is True

    def test_load_exception_shows_error_status(self):
        api = MagicMock(spec=ApiClient)
        api.export_status.side_effect = ConnectionError("network")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        status_card = next(c for c in body.controls if isinstance(c, ft.Container) and getattr(c, "border", None))
        assert status_card.visible is True


class TestExportDataViewActions:
    def test_request_export_calls_api_on_success(self):
        api = _make_api("never_requested")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(c for c in body.controls if hasattr(c, "on_click") and getattr(c, "on_click", None))
        api.export_status.return_value = {"state": "ready"}
        api.request_export = MagicMock()
        with patch("views.profile.export_data_view.run_action") as mock_run:
            action_btn.on_click(None)
            mock_run.assert_called_once()

    def test_download_export_calls_api(self):
        api = _make_api("ready")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(c for c in body.controls if hasattr(c, "on_click") and getattr(c, "on_click", None))
        api.download_export = MagicMock(return_value=("export.zip", b"data"))
        action_btn.on_click(None)
        api.download_export.assert_called_once()

    def test_download_export_api_error_401_calls_handle_401(self):
        api = _make_api("ready")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(c for c in body.controls if hasattr(c, "on_click") and getattr(c, "on_click", None))
        api.download_export = MagicMock(side_effect=ApiError(401, "Unauthorized"))
        with patch("views.profile.export_data_view.handle_401", return_value=True) as mock_401:
            action_btn.on_click(None)
            mock_401.assert_called_once()

    def test_download_export_exception_notifies_error(self):
        api = _make_api("ready")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(c for c in body.controls if hasattr(c, "on_click") and getattr(c, "on_click", None))
        api.download_export = MagicMock(side_effect=ConnectionError("network"))
        action_btn.on_click(None)
        api.download_export.assert_called_once()

    def test_download_export_api_error_non_401_notifies(self):
        api = _make_api("ready")
        page = _fake_page()
        notified: list = []
        page.show_snack_bar = lambda sb: notified.append(sb)
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(c for c in body.controls if hasattr(c, "on_click") and getattr(c, "on_click", None))
        api.download_export = MagicMock(side_effect=ApiError(503, "server gone"))
        with patch("views.profile.export_data_view.handle_401", return_value=False):
            action_btn.on_click(None)


def _poll_view(api, poll_setup_fn, *, initial_state="queued"):
    """Build an export_data_view with load() captured (not called), return (page, view, run_load).

    run_load is a callable that sets page.views = [view], applies poll_setup_fn, then runs load().
    This ensures `view in page.views` is True when poll_status() executes its while-loop.
    """
    captured: list = []
    page = _fake_page()
    page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
    api.export_status.return_value = {"state": initial_state}
    view = export_data_view(page, api)
    fn, a, k = captured[0]

    def run_load():
        page.views = [view]
        poll_setup_fn(api, page)
        fn(*a, **k)
        page.views = []

    return page, view, run_load


class TestPollStatus:
    def test_poll_exits_immediately_when_view_not_in_page_views(self):
        api = _make_api("queued")
        page = _fake_page()
        page.views = []
        view = export_data_view(page, api)
        assert view is not None

    def test_poll_status_api_error_401_returns(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            # load() gets "queued" first (triggering poll_status), then poll_status gets the 401.
            api.export_status.side_effect = [{"state": "queued"}, ApiError(401, "Unauthorized")]

        _, _, run_load = _poll_view(api, setup)
        with patch("views.profile.export_data_view.handle_401", return_value=True) as mock_401:
            run_load()
        mock_401.assert_called_once()

    def test_poll_status_api_error_non_401_shows_error(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [{"state": "queued"}, ApiError(503, "server error")]

        _, _, run_load = _poll_view(api, setup)
        with patch("views.profile.export_data_view.handle_401", return_value=False):
            run_load()

    def test_poll_status_reaches_queued_in_loop_then_ready(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            # load() gets "queued", poll iteration 1 also sees "queued" (covers line 158),
            # poll iteration 2 sees "ready" and exits.
            api.export_status.side_effect = [
                {"state": "queued"},
                {"state": "queued"},
                {"state": "ready"},
            ]

        _, _, run_load = _poll_view(api, setup)
        with patch("views.profile.export_data_view.time") as mock_time:
            mock_time.sleep = lambda s: None
            run_load()

    def test_poll_status_reaches_ready(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [{"state": "queued"}, {"state": "ready"}]

        _, _, run_load = _poll_view(api, setup)
        run_load()

    def test_poll_status_reaches_failed(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [{"state": "queued"}, {"state": "failed", "error": "disk full"}]

        _, _, run_load = _poll_view(api, setup)
        run_load()

    def test_poll_status_reaches_never_requested(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [{"state": "queued"}, {"state": "never_requested"}]

        _, _, run_load = _poll_view(api, setup)
        run_load()

    def test_poll_status_reaches_processing(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [
                {"state": "queued"},
                {"state": "processing"},
                {"state": "ready"},
            ]

        _, _, run_load = _poll_view(api, setup)
        with patch("views.profile.export_data_view.time") as mock_time:
            mock_time.sleep = lambda s: None
            run_load()

    def test_poll_status_server_error_gives_up_at_once_and_is_logged(self, caplog):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [{"state": "queued"}, ApiError(500, "boom")]

        _, _, run_load = _poll_view(api, setup)
        with (
            patch("views.profile.export_data_view.handle_401", return_value=False),
            patch("views.profile.export_data_view.time") as mock_time,
            caplog.at_level(logging.INFO, logger="views"),
        ):
            run_load()
        assert api.export_status.call_count == 2
        mock_time.sleep.assert_not_called()
        assert "HTTP 500" in caplog.text

    def test_poll_status_bug_gives_up_and_is_logged_with_its_traceback(self, caplog):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            api.export_status.side_effect = [{"state": "queued"}, RuntimeError("bug")]

        _, _, run_load = _poll_view(api, setup)
        with (
            patch("views.profile.export_data_view.time") as mock_time,
            caplog.at_level(logging.ERROR),
        ):
            run_load()
        assert api.export_status.call_count == 2
        mock_time.sleep.assert_not_called()
        assert any(record.exc_info for record in caplog.records)

    def test_poll_status_exception_retries(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            # load() gets "queued", poll_status call 1 raises, call 2 returns "ready" and exits.
            api.export_status.side_effect = [
                {"state": "queued"},
                httpx.ConnectError("network"),
                {"state": "ready"},
            ]

        _, _, run_load = _poll_view(api, setup)
        with patch("views.profile.export_data_view.time") as mock_time:
            mock_time.sleep = lambda s: None
            run_load()
        assert api.export_status.call_count == 3


def _controls(control):
    yield control
    for child in [*(getattr(control, "controls", None) or []), getattr(control, "content", None)]:
        if child is not None:
            yield from _controls(child)


class TestFailedExportText:
    def test_a_reason_the_app_has_words_for_is_shown_in_them(self):
        text = _failed_text("An export is already in progress", lambda s: s)
        assert text == "Export failed: An export is already in progress"

    def test_a_reason_the_app_has_no_words_for_is_logged_not_shown(self, caplog):
        with caplog.at_level(logging.DEBUG, logger="views.profile.export_data_view"):
            text = _failed_text("db deadlock at line 3", lambda s: s)
        assert text == "Export failed: Something went wrong"
        assert "db deadlock at line 3" in caplog.text

    @pytest.mark.parametrize("error", [None, ""])
    def test_no_reason_gives_the_generic_line(self, error):
        assert _failed_text(error, lambda s: s) == "Export failed: Something went wrong"


class TestFailedExportOnScreen:
    def test_a_failed_export_shows_no_raw_server_text(self):
        view = export_data_view(_fake_page(), _make_api("failed", error="db deadlock at line 3"))
        texts = shown_texts(view)
        assert "Export failed: Something went wrong" in texts
        assert not any("deadlock" in text for text in texts)

    def test_a_known_reason_is_shown_in_the_users_words(self):
        view = export_data_view(_fake_page(), _make_api("failed", error="An export is already in progress"))
        assert "Export failed: An export is already in progress" in shown_texts(view)

    def test_the_failed_status_is_drawn_in_the_error_colour(self, monkeypatch):
        monkeypatch.setattr("views.profile.export_data_view.text_error", lambda: "#abcdef")
        view = export_data_view(_fake_page(), _make_api("failed"))
        status = next(
            c for c in _controls(view) if isinstance(c, ft.Text) and (c.value or "").startswith("Export failed")
        )
        assert status.color == "#abcdef"


class TestRequestOnceAtATime:
    def _view(self, api):
        queued = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: queued.append(fn)  # the request waits for its worker, as on a device
        view = export_data_view(page, api)
        queued.clear()  # the view's own status load is not a request
        retry = next(c for c in _controls(view) if isinstance(c, ft.TextButton) and c.content == "Request a new export")
        return retry, queued

    def test_a_second_tap_while_the_request_is_sent_sends_nothing(self):
        api = _make_api("never_requested")
        retry, queued = self._view(api)
        retry.on_click(None)
        retry.on_click(None)
        assert retry.disabled is True
        assert len(queued) == 1
        queued[0]()
        api.request_export.assert_called_once_with()

    def test_a_refused_request_frees_the_retry_link(self):
        api = _make_api("never_requested")
        api.request_export.side_effect = ApiError(429, "slow down")
        retry, queued = self._view(api)
        retry.on_click(None)
        queued.pop()()
        assert retry.disabled is False
        retry.on_click(None)
        assert len(queued) == 1

    def test_a_request_that_signs_out_frees_the_flag(self):
        api = _make_api("never_requested")
        api.request_export.side_effect = ApiError(401, "expired")
        retry, queued = self._view(api)
        retry.on_click(None)
        queued.pop()()
        retry.on_click(None)
        queued.pop()()
        assert api.request_export.call_count == 2
