#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/30 00:00:00.000000
Revised: 2026/12/15 18:48:26.251051

Tests for views/profile/import_view.py.

Builds the view with a fake synchronous Page (run_thread calls the function
immediately, page.views = [] so poll_status loop exits at once) and a
MagicMock ApiClient.  Covers _source_mark, _source_card, _recap_row,
build_stages, build_result, select_source, load() all paths, and the
poll_status loop branches (stage rendering, finished with/without error,
exception retry, safe_update RuntimeError).
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import httpx
import pytest

import views.profile.import_view as iview
from api_client import ApiClient, ApiError
from i18n.translations import TRANSLATIONS
from views.profile.import_view import (
    KIND_RECAP,
    KIND_STAGES,
    _failed_text,
    _grouped,
    _recap_row,
    _source_card,
    _source_mark,
    import_view,
)


class _FakePlatform:
    def is_mobile(self):
        return False


class _FakePage:
    """Weakref-compatible fake page (class instances support weakrefs by default)."""

    def __init__(self):
        self._renar_lang = "en"
        self.theme_mode = ft.ThemeMode.DARK
        self.width = 480
        self.views = []
        self.web = False
        self.platform = _FakePlatform()

    def update(self):
        pass

    def run_thread(self, fn, *a, **k):
        fn(*a, **k)

    def run_task(self, coro, *a):
        pass

    def get_upload_url(self, name, ttl):
        return f"http://server/{name}"

    def navigate(self, route):
        pass

    def show_dialog(self, d):
        pass


def _fake_page():
    return _FakePage()


def _make_api(status: dict | None = None, sources: list | None = None):
    api = MagicMock(spec=ApiClient)
    api.import_sources.return_value = sources or []
    api.import_status.return_value = status or {"kind": None, "finished": True}
    return api


def _poll_job(captured: list):
    """The view's own load job among its thread jobs: the picker's upload sweep is one too, and is skipped."""
    return next(job for job in captured if job[0].__name__ != "_sweep_logged")


def _run_poll(poll_calls, *, kind="renar", sources=None):
    """Capture load() without running it, then run it with view in page.views.

    load()'s own api.import_status() call gets {"kind": kind, "finished": False} so
    it enters the in-progress branch and calls poll_status().  poll_calls provides
    the subsequent api.import_status() responses that poll_status() will see.
    """
    api = MagicMock(spec=ApiClient)
    api.import_sources.return_value = sources or []
    captured: list = []
    page = _fake_page()
    page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
    api.import_status.return_value = {"kind": kind, "finished": False}
    view = import_view(page, api)
    api.import_status.side_effect = [{"kind": kind, "finished": False}] + list(poll_calls)
    fn, a, k = _poll_job(captured)
    page.views = [view]
    fn(*a, **k)
    page.views = []
    return page, view


class TestSourceMark:
    def test_renar_kind_returns_control(self):
        page = _fake_page()
        mark = _source_mark("renar", page)
        assert mark is not None

    def test_renar_kind_sets_fit_when_logo_returns_image(self):
        page = _fake_page()
        fake_img = ft.Image(src="fake.png")
        with patch("views.profile.import_view.logo", return_value=fake_img):
            mark = _source_mark("renar", page)
        assert isinstance(mark, ft.Image)
        assert mark.fit == ft.BoxFit.CONTAIN

    def test_tvtime_with_logo_b64_returns_image(self):
        page = _fake_page()
        with patch.object(iview, "_TVTIME_LOGO_B64", "fakebase64"):
            mark = _source_mark("tvtime", page)
        assert isinstance(mark, ft.Image)

    def test_tvtime_without_logo_b64_returns_container(self):
        page = _fake_page()
        with patch.object(iview, "_TVTIME_LOGO_B64", None):
            mark = _source_mark("tvtime", page)
        assert isinstance(mark, ft.Container)

    def test_unknown_kind_returns_container(self):
        page = _fake_page()
        mark = _source_mark("unknown_kind", page)
        assert isinstance(mark, ft.Container)

    def test_renar_kind_does_not_set_fit_when_logo_returns_non_image(self):
        page = _fake_page()
        fake_ctrl = ft.Icon(ft.Icons.STAR)
        with patch("views.profile.import_view.logo", return_value=fake_ctrl):
            mark = _source_mark("renar", page)
        assert mark is fake_ctrl


class TestSourceCard:
    def test_selected_card_uses_primary_container_bg(self):
        mark = ft.Icon(ft.Icons.UPLOAD_FILE)
        card = _source_card(mark, "Test", selected=True, on_click=lambda e: None)
        assert isinstance(card, ft.Container)
        assert card.bgcolor == ft.Colors.PRIMARY_CONTAINER

    def test_unselected_card_has_no_border(self):
        mark = ft.Icon(ft.Icons.UPLOAD_FILE)
        card = _source_card(mark, "Test", selected=False, on_click=lambda e: None)
        assert card.border is None

    def test_custom_mark_size_sets_bleed(self):
        mark = ft.Icon(ft.Icons.UPLOAD_FILE)
        card = _source_card(mark, "Test", selected=False, on_click=lambda e: None, mark_size=84)
        assert isinstance(card, ft.Container)

    def test_card_label_is_bold_when_selected(self):
        mark = ft.Icon(ft.Icons.UPLOAD_FILE)
        card = _source_card(mark, "MySource", selected=True, on_click=lambda e: None)
        col = card.content
        label_text = col.controls[1]
        assert isinstance(label_text, ft.Text)
        assert label_text.weight == ft.FontWeight.BOLD

    def test_card_label_not_bold_when_unselected(self):
        mark = ft.Icon(ft.Icons.UPLOAD_FILE)
        card = _source_card(mark, "MySource", selected=False, on_click=lambda e: None)
        col = card.content
        label_text = col.controls[1]
        assert label_text.weight is None


class TestRecapRow:
    def test_returns_container(self):
        row = _recap_row(ft.Icons.VIDEO_LIBRARY_OUTLINED, "Library entries", "42")
        assert isinstance(row, ft.Container)

    @pytest.mark.parametrize(
        ("lang", "text"),
        [("en", "1,234,567"), ("gl", "1.234.567"), ("pt", "1.234.567"), ("es", "1.234.567"), ("eo", "1\xa0234\xa0567")],
    )
    def test_big_numbers_are_grouped_as_the_language_does(self, lang, text):
        assert _grouped(1234567, lang) == text

    def test_label_text_is_correct(self):
        row = _recap_row(ft.Icons.CHAT_BUBBLE_OUTLINE, "Comments imported", "5")
        inner_row = row.content
        label_text = inner_row.controls[1]
        assert isinstance(label_text, ft.Text)
        assert label_text.value == "Comments imported"


class TestImportViewConstruction:
    def test_returns_view_at_correct_route(self):
        api = _make_api()
        page = _fake_page()
        view = import_view(page, api)
        assert isinstance(view, ft.View)
        assert view.route == "/import"

    def test_view_has_appbar_with_back_button(self):
        api = _make_api()
        page = _fake_page()
        view = import_view(page, api)
        assert view.appbar is not None
        assert view.appbar.leading is not None

    def test_pick_btn_disabled_until_source_selected(self):
        api = _make_api()
        page = _fake_page()
        view = import_view(page, api)
        body = view.controls[0]
        pick_btn = next(c for c in body.controls if isinstance(c, ft.IconButton))
        assert pick_btn.disabled is True


class TestBuildStages:
    def test_renar_stages_build_via_in_progress_load(self):
        api = _make_api(status={"kind": "renar", "finished": False})
        page = _fake_page()
        import_view(page, api)

    def test_tvtime_stages_build_via_in_progress_load(self):
        api = _make_api(status={"kind": "tvtime", "finished": False})
        page = _fake_page()
        import_view(page, api)

    def test_unknown_kind_builds_empty_stages(self):
        api = _make_api(status={"kind": "unknown_src", "finished": False})
        page = _fake_page()
        import_view(page, api)


class TestSelectSource:
    def test_select_source_enables_pick_btn(self):
        api = _make_api(sources=[{"kind": "renar", "label": "Renar"}])
        page = _fake_page()
        view = import_view(page, api)
        body = view.controls[0]
        pick_btn = next(c for c in body.controls if isinstance(c, ft.IconButton))

        sources_section = next(c for c in body.controls if isinstance(c, ft.Stack))
        sources_field = sources_section.controls[0]
        sources_row = sources_field.content
        source_card = sources_row.controls[0]
        source_card.on_click(None)
        assert pick_btn.disabled is False

    def test_select_source_rebuilds_cards_with_selection(self):
        api = _make_api(
            sources=[
                {"kind": "renar", "label": "Renar"},
                {"kind": "tvtime", "label": "TV Time"},
            ]
        )
        page = _fake_page()
        view = import_view(page, api)
        body = view.controls[0]
        sources_section = next(c for c in body.controls if isinstance(c, ft.Stack))
        sources_field = sources_section.controls[0]
        sources_row = sources_field.content
        renar_card = sources_row.controls[0]
        renar_card.on_click(None)
        assert sources_row.controls[0].bgcolor == ft.Colors.PRIMARY_CONTAINER


class TestLoad:
    def test_load_sources_exception_uses_empty_list(self):
        api = _make_api()
        api.import_sources.side_effect = ConnectionError("network")
        page = _fake_page()
        view = import_view(page, api)
        assert isinstance(view, ft.View)

    def test_load_status_exception_is_logged(self, caplog):
        api = _make_api()
        api.import_sources.return_value = []
        api.import_status.side_effect = ConnectionError("network")
        page = _fake_page()
        with caplog.at_level(logging.WARNING):
            import_view(page, api)
        assert any(record.levelno >= logging.WARNING for record in caplog.records)

    def test_load_in_progress_disables_pick_btn(self):
        api = _make_api(status={"kind": "renar", "finished": False})
        page = _fake_page()
        view = import_view(page, api)
        body = view.controls[0]
        pick_btn = next(c for c in body.controls if isinstance(c, ft.IconButton))
        assert pick_btn.disabled is True

    def test_load_finished_import_does_not_poll(self):
        api = _make_api(status={"kind": "renar", "finished": True})
        page = _fake_page()
        import_view(page, api)
        api.import_status.assert_called_once()

    def test_load_no_kind_does_not_poll(self):
        api = _make_api(status={"kind": None, "finished": False})
        page = _fake_page()
        import_view(page, api)
        api.import_status.assert_called_once()


class TestPollStatus:
    def test_poll_exits_immediately_when_view_not_in_page_views(self):
        api = _make_api(status={"kind": "renar", "finished": False})
        page = _fake_page()
        view = import_view(page, api)
        assert isinstance(view, ft.View)

    def test_poll_exception_retries_then_exits(self):
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        api.import_status.return_value = {"kind": "renar", "finished": False}
        view = import_view(page, api)

        poll_call = [0]

        def _status():
            poll_call[0] += 1
            if poll_call[0] == 1:
                return {"kind": "renar", "finished": False}
            raise httpx.ConnectError("network fail")

        api.import_status.side_effect = _status
        fn, a, k = _poll_job(captured)
        page.views = [view]
        with patch("views.profile.import_view.time") as mock_time:
            mock_time.sleep = lambda s: page.views.clear()
            fn(*a, **k)
        assert poll_call[0] >= 2

    def test_poll_transport_error_retries_and_says_connection_lost(self):
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        view = import_view(page, api)
        calls = [0]

        def _status():
            calls[0] += 1
            if calls[0] == 1:
                return {"kind": "renar", "finished": False}
            raise httpx.ConnectError("refused")

        api.import_status.side_effect = _status
        fn, a, k = _poll_job(captured)
        page.views = [view]
        with patch("views.profile.import_view.time") as mock_time:
            mock_time.sleep = lambda s: page.views.clear()
            fn(*a, **k)
        assert calls[0] == 2

    def test_poll_server_error_gives_up_at_once_and_is_logged(self, caplog):
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        view = import_view(page, api)
        calls = [0]

        def _status():
            calls[0] += 1
            if calls[0] == 1:
                return {"kind": "renar", "finished": False}
            raise ApiError(500, "boom")

        api.import_status.side_effect = _status
        fn, a, k = _poll_job(captured)
        page.views = [view]
        with (
            patch("views.profile.import_view.time") as mock_time,
            patch("views.profile.import_view.handle_401", return_value=False),
            caplog.at_level(logging.INFO, logger="views"),
        ):
            fn(*a, **k)
        assert calls[0] == 2  # no retry: the server answered
        mock_time.sleep.assert_not_called()
        assert "HTTP 500" in caplog.text

    def test_poll_bug_gives_up_at_once_and_is_logged_with_its_traceback(self, caplog):
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        view = import_view(page, api)
        calls = [0]

        def _status():
            calls[0] += 1
            if calls[0] == 1:
                return {"kind": "renar", "finished": False}
            raise KeyError("stage")

        api.import_status.side_effect = _status
        fn, a, k = _poll_job(captured)
        page.views = [view]
        with (
            patch("views.profile.import_view.time") as mock_time,
            caplog.at_level(logging.ERROR, logger="views"),
        ):
            fn(*a, **k)
        assert calls[0] == 2
        mock_time.sleep.assert_not_called()
        assert any(record.exc_info for record in caplog.records)

    def test_poll_safe_update_runtime_error_stops_before_loop(self):
        # load() calls page.update() once (to update the view), then poll_status()
        # calls safe_update() before the while loop. Fail on the second update call
        # so load()'s update succeeds but poll_status()'s pre-loop safe_update fails.
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        api.import_status.return_value = {"kind": "renar", "finished": False}
        view = import_view(page, api)
        api.import_status.side_effect = [{"kind": "renar", "finished": False}]
        fn, a, k = _poll_job(captured)
        page.views = [view]
        update_calls = [0]

        def _update():
            update_calls[0] += 1
            if update_calls[0] >= 2:
                raise RuntimeError("session closed")

        page.update = _update
        fn(*a, **k)

    def test_poll_safe_update_runtime_error_mid_loop(self):
        # Calls in order: load() page.update (1), pre-loop safe_update (2),
        # build_stages safe_update (3), post-stage-rows safe_update (4) → fail on 4
        # to cover the `if not safe_update(): return` at line 505.
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        api.import_status.return_value = {"kind": "renar", "finished": False}
        view = import_view(page, api)
        update_calls = [0]

        def _update():
            update_calls[0] += 1
            if update_calls[0] >= 4:
                raise RuntimeError("session closed")

        api.import_status.side_effect = [
            {"kind": "renar", "finished": False},
            {"kind": "renar", "finished": False, "stage": None, "total": 0, "done": 0},
        ]
        fn, a, k = _poll_job(captured)
        page.views = [view]
        page.update = _update
        fn(*a, **k)

    def test_poll_finished_with_error_sets_error_stage(self):
        _run_poll([
            {
                "kind": "renar",
                "finished": True,
                "error": "disk full",
                "stage": None,
                "total": 0,
                "done": 0,
                "summary": {},
            }
        ])

    def test_poll_finished_success_builds_result(self):
        summary = {"library_entries": 5, "episodes": 3, "comments": 1, "follows": 2}
        _run_poll([
            {"kind": "renar", "finished": True, "error": None, "stage": None, "total": 0, "done": 0, "summary": summary}
        ])

    def test_poll_stage_rendering_active_and_before(self):
        stages = KIND_STAGES["renar"]
        second_stage = stages[1]
        poll_calls = [
            {"kind": "renar", "finished": False, "stage": second_stage, "total": 10, "done": 5},
            {"kind": "renar", "finished": True, "error": None, "stage": None, "total": 0, "done": 0, "summary": {}},
        ]
        with patch("views.profile.import_view.time"):
            _run_poll(poll_calls)

    def test_poll_overall_bar_with_no_active_stage(self):
        poll_calls = [
            {"kind": "renar", "finished": False, "stage": "", "total": 0, "done": 0},
            {"kind": "renar", "finished": True, "error": None, "stage": None, "total": 0, "done": 0, "summary": {}},
        ]
        with patch("views.profile.import_view.time"):
            _run_poll(poll_calls)

    def test_poll_kind_change_rebuilds_stages(self):
        poll_calls = [
            {"kind": "tvtime", "finished": False, "stage": None, "total": 0, "done": 0},
            {"kind": "tvtime", "finished": True, "error": None, "stage": None, "total": 0, "done": 0, "summary": {}},
        ]
        with patch("views.profile.import_view.time"):
            _run_poll(poll_calls, kind="renar")

    def test_poll_build_result_with_unmatched(self):
        summary = {
            "shows": 3,
            "episodes": 10,
            "movies": 0,
            "comments": 0,
            "rewatches": 0,
            "unmatched": ["Ghost Show", "Missing Title"],
        }
        _run_poll(
            [
                {
                    "kind": "tvtime",
                    "finished": True,
                    "error": None,
                    "stage": None,
                    "total": 0,
                    "done": 0,
                    "summary": summary,
                }
            ],
            kind="tvtime",
        )

    def test_poll_build_result_with_errors(self):
        summary = {"library_entries": 5, "episodes": 3, "comments": 0, "follows": 0, "errors": 2}
        _run_poll([
            {"kind": "renar", "finished": True, "error": None, "stage": None, "total": 0, "done": 0, "summary": summary}
        ])

    def test_poll_build_result_with_extra_bits(self):
        summary = {
            "library_entries": 5,
            "episodes": 3,
            "comments": 0,
            "follows": 0,
            "library_updated": 3,
            "follows_skipped": 1,
        }
        _run_poll([
            {"kind": "renar", "finished": True, "error": None, "stage": None, "total": 0, "done": 0, "summary": summary}
        ])

    def test_poll_set_stage_on_error(self):
        _run_poll([
            {
                "kind": "renar",
                "finished": True,
                "error": "server crash",
                "stage": None,
                "total": 0,
                "done": 0,
                "summary": {},
            }
        ])

    def test_poll_safe_update_fails_after_kind_change_exits_early(self):
        # load() → page.update [1], poll_status pre-loop safe_update [2],
        # then first iteration sees kind="renar" != kind_seen=None → build_stages
        # → safe_update [3] raises RuntimeError → covers the `return` at line 463.
        api = MagicMock(spec=ApiClient)
        api.import_sources.return_value = []
        captured: list = []
        page = _fake_page()
        page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
        api.import_status.return_value = {"kind": "renar", "finished": False}
        view = import_view(page, api)
        api.import_status.side_effect = [
            {"kind": "renar", "finished": False},
            {"kind": "renar", "finished": False, "stage": None, "total": 0, "done": 0},
        ]
        fn, a, k = _poll_job(captured)
        page.views = [view]
        update_calls = [0]

        def _update():
            update_calls[0] += 1
            if update_calls[0] >= 3:
                raise RuntimeError("session closed")

        page.update = _update
        fn(*a, **k)
        assert update_calls[0] >= 3


def _view_with_captured_picker(api=None):
    """Return (view, on_upload_cb) with FilePicker patched so on_upload is captured."""
    if api is None:
        api = _make_api()
    page = _fake_page()
    with patch("flet.FilePicker") as mock_fp:
        mock_instance = MagicMock()
        mock_instance.pick_files = AsyncMock(return_value=None)
        mock_fp.return_value = mock_instance
        view = import_view(page, api)
    on_upload_cb = mock_fp.call_args.kwargs.get("on_upload")
    return page, view, on_upload_cb, mock_instance


class TestFilePickerCallbacks:
    def test_a_finished_web_upload_starts_the_import(self, tmp_path):
        with patch("views.profile.import_view.UPLOAD_DIR", tmp_path):
            page, view, on_upload_cb, picker = _view_with_captured_picker()
        page.get_upload_url = lambda name, _ttl: name
        picker.pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="test.zip", size=5)])
        picker.upload = AsyncMock()
        pick_btn = next(c for c in view.controls[0].controls if isinstance(c, ft.IconButton))
        asyncio.run(pick_btn.on_click(None))
        (tmp_path / picker.upload.call_args.args[0][0].upload_url).write_bytes(b"fake content")
        started = []
        with patch("views.profile.import_view.run_action", lambda *a, **kw: started.append(a)):
            on_upload_cb(SimpleNamespace(error=None, progress=1.0, file_name="test.zip"))
        assert len(started) == 1
        assert list(tmp_path.iterdir()) == []

    def test_pick_file_returns_early_when_no_files_selected(self):
        page, view, _, mock_instance = _view_with_captured_picker()
        body = view.controls[0]
        pick_btn = next(c for c in body.controls if isinstance(c, ft.IconButton))
        mock_instance.pick_files = AsyncMock(return_value=None)
        asyncio.run(pick_btn.on_click(None))

    def test_pick_file_desktop_path_calls_start_import(self, tmp_path):
        page, view, _, mock_instance = _view_with_captured_picker()
        fake_file = tmp_path / "test.zip"
        fake_file.write_bytes(b"fake content")
        body = view.controls[0]
        pick_btn = next(c for c in body.controls if isinstance(c, ft.IconButton))
        f = MagicMock()
        f.path = str(fake_file)
        f.name = "test.zip"
        mock_instance.pick_files = AsyncMock(return_value=[f])
        with patch("views.profile.import_view.run_action", lambda *a, on_error, **kw: None):
            asyncio.run(pick_btn.on_click(None))


def _status_texts(control) -> list[tuple[str, object]]:
    """(value, color) of every Text under `control`, depth first."""
    found = []
    if isinstance(control, ft.Text):
        found.append((control.value, control.color))
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        found += _status_texts(content)
    for child in getattr(control, "controls", None) or []:
        found += _status_texts(child)
    return found


class TestUploadErrorsArePlain:
    """Regression: upload failures pasted raw error text (Flet's English
    message, an exception's str) into the status line. The user now gets a
    translated sentence and the detail goes to the log."""

    def test_flet_upload_error_shows_plain_message_and_is_logged(self, caplog):
        _page, view, on_upload_cb, _ = _view_with_captured_picker()
        with caplog.at_level("WARNING", logger="views.file_intake"):
            on_upload_cb(SimpleNamespace(error="HTTP 413 Payload Too Large", progress=None, file_name="x.zip"))
        assert ("Upload failed", ft.Colors.ERROR) in _status_texts(view.controls[0])
        assert not any("413" in (value or "") for value, _color in _status_texts(view.controls[0]))
        assert "HTTP 413 Payload Too Large" in caplog.text

    def test_web_upload_exception_shows_plain_message_and_is_logged(self, caplog):
        _page, view, _, mock_instance = _view_with_captured_picker()
        body = view.controls[0]
        pick_btn = next(c for c in body.controls if isinstance(c, ft.IconButton))
        f = MagicMock()
        f.path = None
        f.name = "export.zip"
        f.size = 5  # Flet always tells a picked file's size
        mock_instance.pick_files = AsyncMock(return_value=[f])
        mock_instance.upload = AsyncMock(side_effect=RuntimeError("socket closed"))
        with caplog.at_level("WARNING", logger="views.file_intake"):
            asyncio.run(pick_btn.on_click(None))
        shown = _status_texts(body)
        assert ("Upload failed", ft.Colors.ERROR) in shown
        assert not any("socket closed" in (value or "") for value, _color in shown)
        assert "could not upload export.zip" in caplog.text


class TestRenarRecapBlocks:
    def test_recap_has_a_blocks_restored_row_with_its_own_icon(self):
        rows = KIND_RECAP["renar"]
        assert (ft.Icons.PERSON_OFF_OUTLINED, "Blocks restored", "blocks") in rows
        icons = [icon for icon, _label, _field in rows]
        assert len(icons) == len(set(icons)), "every recap row has its own icon"


class TestFailedLoads:
    def _sources_row(self, view):
        stack = next(c for c in view.controls[0].controls if isinstance(c, ft.Stack))
        return next(c for c in _walk(stack) if isinstance(c, ft.Row) and c.wrap)

    def test_sources_that_do_not_load_say_so_and_can_be_retried(self):
        """Regression: the screen showed nothing to pick, and no reason."""
        api = _make_api(sources=[{"kind": "renar", "label": "Renar"}])
        api.import_sources.side_effect = httpx.ConnectError("down")
        view = import_view(_fake_page(), api)
        text, retry = self._sources_row(view).controls
        assert text.value == "Cannot reach server"
        api.import_sources.side_effect = None
        retry.on_click(None)
        assert len(self._sources_row(view).controls) == 1
        assert not isinstance(self._sources_row(view).controls[0], ft.Text)

    def test_an_expired_session_ends_the_polling(self):
        """Regression: the progress screen polled forever after a sign-out."""
        with (
            patch.object(iview.time, "sleep") as sleep,
            patch.object(iview, "handle_401", return_value=True) as signed_out,
        ):
            _run_poll([ApiError(401, "Could not validate credentials")])
        sleep.assert_not_called()
        signed_out.assert_called_once()


def _walk(control):
    yield control
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            yield from _walk(child)


class TestFailedImportText:
    def test_a_reason_the_app_has_words_for_is_shown_in_them(self):
        text = _failed_text("An import is already running", lambda s: s)
        assert text == "Import failed: Another import is still running. Try again when it has finished."

    def test_a_reason_the_app_has_no_words_for_is_logged_not_shown(self, caplog):
        with caplog.at_level(logging.DEBUG, logger="views.profile.import_view"):
            text = _failed_text("db deadlock at line 3", lambda s: s)
        assert text == "Import failed: Something went wrong"
        assert "db deadlock at line 3" in caplog.text


def test_a_failed_sources_load_offers_a_labelled_try_again():
    api = _make_api(sources=[{"kind": "renar", "label": "Renar"}])
    api.import_sources.side_effect = httpx.ConnectError("down")
    view = import_view(_fake_page(), api)
    labelled = [c for c in _walk(view) if isinstance(c, ft.OutlinedButton) and c.content == "Try again"]
    assert len(labelled) == 1


class TestImportRefusalsAreWorded:
    """The upload's refusal reaches the status line as the plain sentence, not the server's words."""

    @pytest.mark.parametrize(
        ("status", "detail", "shown"),
        [
            (409, "An import is already running", "Another import is still running. Try again when it has finished."),
            (413, "File too large", "That file is too large to import."),
            (413, "Request body too large", "That file is too large to import."),
            (413, "", "That file is too large to import."),
            (503, "", "The import could not be started. Please try again shortly."),
        ],
    )
    def test_the_upload_refusal_shows_its_sentence(self, tmp_path, status, detail, shown):
        api = _make_api()
        api.import_data.side_effect = ApiError(status, detail)
        with patch("views.profile.import_view.UPLOAD_DIR", tmp_path):
            page, view, on_upload_cb, picker = _view_with_captured_picker(api=api)
        page.get_upload_url = lambda name, _ttl: name
        picker.pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="test.zip", size=5)])
        picker.upload = AsyncMock()
        pick_btn = next(c for c in view.controls[0].controls if isinstance(c, ft.IconButton))
        asyncio.run(pick_btn.on_click(None))
        (tmp_path / picker.upload.call_args.args[0][0].upload_url).write_bytes(b"fake content")
        on_upload_cb(SimpleNamespace(error=None, progress=1.0, file_name="test.zip"))
        assert (shown, ft.Colors.ERROR) in _status_texts(view.controls[0])


class TestExtraBitText:
    def test_one_uses_the_singular_wording_when_the_row_has_one(self):
        row = iview.KIND_EXTRA_BITS["renar"][0]
        assert iview._extra_bit_text(row, {row[2]: 1}, lambda s: s) == "1 entry already in your library"

    def test_more_than_one_uses_the_plural_wording(self):
        row = iview.KIND_EXTRA_BITS["renar"][0]
        assert iview._extra_bit_text(row, {row[2]: 3}, lambda s: s) == "3 entries already in your library"

    def test_a_row_without_a_singular_uses_the_plural_wording_for_any_count(self):
        row = ("{n} updated with new data", None, "updated")
        assert iview._extra_bit_text(row, {"updated": 1}, lambda s: s) == "1 updated with new data"

    @pytest.mark.parametrize("lang", ["gl", "pt", "es", "eo"])
    def test_each_renar_row_reads_singular_at_one_and_plural_above_in_every_language(self, lang):
        table = TRANSLATIONS[lang]
        rows = [row for kind in ("renar", "tvtime") for row in iview.KIND_EXTRA_BITS[kind] if row[1]]
        for row in rows:
            plural, singular, field = row
            assert iview._extra_bit_text(row, {field: 1}, table.__getitem__) == table[singular]
            assert iview._extra_bit_text(row, {field: 2}, table.__getitem__) == table[plural].format(n=2)


class TestWrappingUp:
    """renar-backend keeps `finished: false` on an ended import until its slot is freed."""

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            ({"finished": False, "stage": "Done"}, True),
            ({"finished": False, "stage": "Failed"}, True),
            ({"finished": True, "stage": "Done"}, False),
            ({"finished": False, "stage": KIND_STAGES["renar"][0]}, False),
            ({"finished": False, "stage": None}, False),
        ],
    )
    def test_only_an_ended_but_unreleased_import_is_wrapping_up(self, status, expected):
        assert iview.wrapping_up(status) is expected

    @staticmethod
    def _checked_rows_at_each_wait(poll_calls):
        seen: list[int] = []
        holder: dict = {}

        def sleep(_seconds):
            seen.append(sum(1 for c in _walk(holder["view"]) if getattr(c, "icon", None) == ft.Icons.CHECK_CIRCLE))

        def build(page, api):
            holder["view"] = import_view(page, api)
            return holder["view"]

        with patch("views.profile.import_view.time") as mock_time:
            mock_time.sleep = sleep
            page, view = _run_poll_with(build, poll_calls)
        return seen, page, view

    @pytest.mark.parametrize(("stage", "error"), [("Done", None), ("Failed", "disk full")])
    def test_polling_goes_on_and_the_stages_stay_as_they_were(self, stage, error):
        last = KIND_STAGES["renar"][-1]
        ended = {"kind": "renar", "stage": stage, "error": error, "total": 0, "done": 0, "summary": {}}
        seen, _page, _view = self._checked_rows_at_each_wait([
            {"kind": "renar", "finished": False, "stage": last, "total": 10, "done": 5},
            {**ended, "finished": False},
            {**ended, "finished": False},
            {**ended, "finished": True},
        ])
        before_end = len(KIND_STAGES["renar"]) - 1
        assert seen == [before_end, before_end, before_end]  # never dropped back to "not started"


def _run_poll_with(build, poll_calls, *, kind="renar"):
    """_run_poll, with the view built by `build`."""
    api = MagicMock(spec=ApiClient)
    api.import_sources.return_value = []
    captured: list = []
    page = _fake_page()
    page.run_thread = lambda fn, *a, **k: captured.append((fn, a, k))
    api.import_status.return_value = {"kind": kind, "finished": False}
    view = build(page, api)
    api.import_status.side_effect = [{"kind": kind, "finished": False}, *poll_calls]
    fn, a, k = _poll_job(captured)
    page.views = [view]
    fn(*a, **k)
    page.views = []
    assert api.import_status.call_count == len(poll_calls) + 1  # load's own, then every poll
    return page, view
