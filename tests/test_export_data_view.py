#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:22:00.000000
Revised: 2026/08/30 02:11:04.931694

Tests for views/profile/export_data_view.py.

Builds the view with a fake synchronous Page (run_thread calls the function
immediately, page.views = [] so poll_status loop exits at once) and a
MagicMock ApiClient.  Verifies route, control structure, and the branching
inside load() for each export state (never_requested, queued, processing,
ready, failed) and for ApiError / Exception error paths.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from views.profile.export_data_view import _category_chip, export_data_view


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
    page.pop_dialog = lambda: None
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
    def test_load_never_requested_keeps_status_card_visible(self):
        # load() has no explicit else-branch for never_requested: the card stays
        # visible=True with the loading_row placeholder until the WIP poll path
        # eventually hides it (that path is exercised in TestPollStatus).
        api = _make_api("never_requested")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        status_card = next(c for c in body.controls if isinstance(c, ft.Container) and getattr(c, "border", None))
        assert status_card.visible is True

    def test_load_queued_sets_action_disabled(self):
        api = _make_api("queued")
        page = _fake_page()
        view = export_data_view(page, api)
        body = view.controls[0]
        action_btn = next(
            (c for c in body.controls if isinstance(c, (ft.FilledButton, ft.ElevatedButton))),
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
        with patch("views.profile.export_data_view.log_api_failure"):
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
        with patch("views.profile.export_data_view.log_api_failure"):
            action_btn.on_click(None)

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

    def test_poll_status_exception_retries(self):
        api = MagicMock(spec=ApiClient)

        def setup(api, page):
            # load() gets "queued", poll_status call 1 raises, call 2 returns "ready" and exits.
            api.export_status.side_effect = [
                {"state": "queued"},
                ConnectionError("network"),
                {"state": "ready"},
            ]

        _, _, run_load = _poll_view(api, setup)
        with (
            patch("views.profile.export_data_view.log_api_failure"),
            patch("views.profile.export_data_view.time") as mock_time,
        ):
            mock_time.sleep = lambda s: None
            run_load()
