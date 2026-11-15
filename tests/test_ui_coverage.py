#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29
Revised: 2026/11/14 11:59:52.725748

Comprehensive tests for views/ui.py pushing branch coverage toward 90%+.
Covers: image_file_picker callbacks, hex_color_field/hex_field_with_swatch
on_change/commit, notice_row trailing branch, confirm_email_notice, open_url,
sync_own_settings branches, run_action 401-return and no-on_success branches,
poster_image cache paths, open_zoom_dialog, backdrop_banner overlay/edit branches,
make_follow_button callbacks, and open_alternate_image_picker internals.
"""

import asyncio
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from views.ui import (
    UPLOAD_DIR,
    backdrop_banner,
    color_swatch_row,
    confirm_email_notice,
    hex_color_field,
    hex_field_with_swatch,
    image_file_picker,
    make_follow_button,
    notice_row,
    open_alternate_image_picker,
    open_url,
    open_zoom_dialog,
    poster_image,
    run_action,
    sync_own_settings,
)


def fake_page() -> SimpleNamespace:
    dialogs: list = []
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda coro: None
    page.navigate = lambda route: None
    page.show_dialog = lambda d: dialogs.append(d)
    page.pop_dialog = lambda: dialogs.pop() if dialogs else None
    page._dialogs = dialogs
    page.views = []
    page.get_upload_url = lambda name, t: f"http://fake/{name}"
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    page._email_confirm_pending = False
    page._email_confirm_dismissed = False
    page._email_confirm_on_confirm = None
    return page


def make_api(**overrides) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    for k, v in overrides.items():
        setattr(api, k, v)
    return api


class TestNoticeRowTrailing:
    def test_trailing_gets_expand_and_is_in_row(self):
        trailing = ft.Container(content=ft.Text("X"))
        row = notice_row(ft.Icons.INFO, ft.Colors.PRIMARY, "msg", trailing)
        assert isinstance(row, ft.Row)
        assert trailing.expand is True
        assert trailing in row.controls

    def test_without_trailing_text_gets_expand(self):
        row = notice_row(ft.Icons.INFO, ft.Colors.PRIMARY, "msg")
        text_control = row.controls[1]
        assert isinstance(text_control, ft.Text)
        assert text_control.expand is True


class TestOpenUrl:
    def test_schedules_launch_via_run_task(self):
        page = fake_page()
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)
        open_url(page, "https://example.com")
        assert len(tasks) == 1

    def test_launch_coroutine_is_runnable(self):
        page = fake_page()
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)
        open_url(page, "https://example.com")

        async def _run():
            with patch("flet.UrlLauncher") as MockLauncher:
                instance = MockLauncher.return_value
                instance.launch_url = AsyncMock()
                await tasks[0]()
                instance.launch_url.assert_called_once_with("https://example.com")

        asyncio.run(_run())


class TestSyncOwnSettings:
    def test_user_none_returns_early_without_calling_note(self):
        page = fake_page()
        calls = []
        page.note_own_settings_change = lambda u: calls.append(u)
        sync_own_settings(page, None)
        assert calls == []

    def test_note_called_when_set_and_user_not_none(self):
        page = fake_page()
        calls = []
        page.note_own_settings_change = lambda u: calls.append(u)
        sync_own_settings(page, {"theme": "gruvbox"})
        assert calls == [{"theme": "gruvbox"}]

    def test_no_note_attribute_is_a_noop(self):
        page = fake_page()
        sync_own_settings(page, {"theme": "gruvbox"})


class TestRunActionMissingBranches:
    def test_401_api_error_calls_logout_and_skips_on_error(self):
        page = fake_page()
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)
        api = MagicMock(spec=ApiClient)
        errors = []

        run_action(
            page,
            api,
            lambda: (_ for _ in ()).throw(ApiError(401, "Unauthorized")),
            on_error=lambda msg: errors.append(msg),
            unreachable_msg="unreachable",
        )
        api.logout.assert_called_once()
        assert errors == []

    def test_non_401_api_error_calls_on_error_with_detail(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        errors = []

        run_action(
            page,
            api,
            lambda: (_ for _ in ()).throw(ApiError(500, "db down")),
            on_error=lambda msg: errors.append(msg),
            unreachable_msg="unreachable",
        )
        assert errors == ["db down"]

    def test_no_on_success_still_runs_action(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        ran = []

        run_action(
            page,
            api,
            lambda: ran.append(1),
            on_error=lambda msg: None,
            unreachable_msg="unreachable",
            on_success=None,
        )
        assert ran == [1]

    def test_busy_control_enabled_and_disabled_around_action(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        ctrl = ft.IconButton()

        run_action(
            page,
            api,
            lambda: None,
            on_error=lambda msg: None,
            unreachable_msg="unreachable",
            busy_control=ctrl,
        )
        assert ctrl.disabled is False


class TestHexColorField:
    def _build(self, current=None):
        page = fake_page()
        picks = []
        field = hex_color_field(page, current, lambda v: picks.append(v))
        return field, page, picks

    def test_on_change_empty_string_clears_error(self):
        field, _, picks = self._build("#aabbcc")
        field.value = ""
        field.on_change(None)
        assert field.error_text is None
        assert picks == []

    def test_on_change_valid_hex_fires_on_pick(self):
        field, _, picks = self._build()
        field.value = "aabbcc"
        field.on_change(None)
        assert field.error_text is None
        assert picks == ["#aabbcc"]

    def test_on_change_invalid_digits_sets_error(self):
        field, _, picks = self._build()
        field.value = "zzzzzz"
        field.on_change(None)
        assert field.error_text is not None
        assert picks == []

    def test_on_change_partial_input_sets_error(self):
        field, _, picks = self._build()
        field.value = "abc"
        field.on_change(None)
        assert field.error_text is not None

    def test_clear_field_empties_value_and_triggers_on_change(self):
        field, _, picks = self._build("#aabbcc")
        suffix_btn = field.suffix_icon
        assert isinstance(suffix_btn, ft.IconButton)
        suffix_btn.on_click(None)
        assert field.value == ""

    def test_initial_value_strips_hash(self):
        field, _, _ = self._build("#ff0000")
        assert field.value == "ff0000"

    def test_initial_value_none_is_empty(self):
        field, _, _ = self._build(None)
        assert field.value == ""


class TestHexFieldWithSwatch:
    def _build(self, current=None, default_color=None):
        page = fake_page()
        picks = []
        result = hex_field_with_swatch(page, current, lambda v: picks.append(v), default_color)
        assert len(result) == 1
        wrapper = result[0]
        inner_row = wrapper.content
        preview = inner_row.controls[0]
        dot = preview.controls[0]
        field = inner_row.controls[1]
        return wrapper, dot, field, picks

    def test_commit_calls_on_pick_with_pending_value(self):
        wrapper, dot, field, picks = self._build("#aabbcc")
        dot.on_click(None)
        assert picks == ["#aabbcc"]

    def test_commit_with_none_pending_calls_on_pick_with_none(self):
        wrapper, dot, field, picks = self._build(None)
        dot.on_click(None)
        assert picks == [None]

    def test_on_change_empty_resets_dot_to_default_color(self):
        wrapper, dot, field, picks = self._build("#aabbcc", default_color="#112233")
        field.value = ""
        field.on_change(None)
        assert dot.bgcolor == "#112233"
        assert dot.opacity < 1.0

    def test_on_change_valid_hex_updates_dot_color(self):
        wrapper, dot, field, picks = self._build()
        field.value = "ff0000"
        field.on_change(None)
        assert dot.bgcolor == "#ff0000"
        assert dot.opacity == 1.0

    def test_on_change_empty_no_default_dot_opacity_is_one(self):
        wrapper, dot, field, picks = self._build("#aabbcc", default_color=None)
        field.value = ""
        field.on_change(None)
        assert dot.opacity == 1.0

    def test_set_active_changes_dot_border(self):
        wrapper, dot, field, picks = self._build()
        set_active = wrapper.data["set_active"]
        set_active(True)
        assert dot.border.top.width == 3
        set_active(False)
        assert dot.border.top.width == 2

    def test_swatch_content_with_default_color_shows_replay(self):
        wrapper, dot, field, picks = self._build(None, default_color="#aabbcc")
        assert dot.content is not None

    def test_swatch_content_no_default_shows_block(self):
        wrapper, dot, field, picks = self._build(None, default_color=None)
        assert dot.content is not None


class TestConfirmEmailNotice:
    def test_not_pending_returns_zero_height_container(self):
        page = fake_page()
        page._email_confirm_pending = False
        result = confirm_email_notice(page)
        assert isinstance(result, ft.Container)
        assert result.height == 0

    def test_dismissed_returns_zero_height_container(self):
        page = fake_page()
        page._email_confirm_pending = True
        page._email_confirm_dismissed = True
        result = confirm_email_notice(page)
        assert isinstance(result, ft.Container)
        assert result.height == 0

    def test_pending_returns_real_notice_card(self):
        page = fake_page()
        page._email_confirm_pending = True
        page._email_confirm_dismissed = False
        page._email_confirm_on_confirm = lambda: None
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)
        result = confirm_email_notice(page)
        assert isinstance(result, ft.Container)
        assert result.height is None or result.height != 0

    def _build_pending(self):
        page = fake_page()
        page._email_confirm_pending = True
        page._email_confirm_dismissed = False
        page._email_confirm_on_confirm = lambda: None
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)
        card = confirm_email_notice(page)
        card.update = lambda: None
        return page, card, tasks

    def test_pending_card_starts_invisible_for_fade_in(self):
        _, card, _ = self._build_pending()
        assert card.opacity == 0

    def test_fade_in_task_sets_opacity_to_one(self):
        _, card, tasks = self._build_pending()
        assert len(tasks) >= 1
        asyncio.run(tasks[-1]())
        assert card.opacity == 1

    def test_dismiss_sets_dismissed_flag_and_fades_card(self):
        page, card, tasks = self._build_pending()
        notice_row_ctrl = card.content
        trailing = notice_row_ctrl.controls[2]
        dismiss_btn = trailing.controls[2]
        dismiss_btn.on_click(None)
        assert page._email_confirm_dismissed is True
        assert card.opacity == 0

    def test_dismiss_collapse_coroutine_collapses_card(self):
        page, card, tasks = self._build_pending()
        notice_row_ctrl = card.content
        trailing = notice_row_ctrl.controls[2]
        dismiss_btn = trailing.controls[2]
        dismiss_btn.on_click(None)
        collapse_coro = tasks[-1]
        asyncio.run(collapse_coro())
        assert card.height == 0
        assert card.padding == 0


class TestPosterImage:
    def test_no_poster_url_returns_fallback_container(self):
        api = make_api()
        result = poster_image(api, None, ft.Icons.MOVIE)
        assert isinstance(result, ft.Container)
        assert isinstance(result.content, ft.Icon)

    def test_poster_src_returns_none_returns_fallback(self):
        api = make_api()
        api.poster_src.return_value = None
        result = poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE)
        assert isinstance(result, ft.Container)
        assert isinstance(result.content, ft.Icon)

    def test_cache_hit_uses_local_path(self, monkeypatch):
        import views.ui as ui_mod

        monkeypatch.setattr(ui_mod, "cached_path", lambda src: Path("/cached/img.jpg"))
        monkeypatch.setattr(ui_mod, "warm", lambda src: None)
        api = make_api()
        api.poster_src.return_value = "http://cdn/img.jpg"
        result = poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE)
        assert isinstance(result.content, ft.Image)
        assert result.content.src == str(Path("/cached/img.jpg"))

    def test_cache_miss_warms_and_returns_image_container(self, monkeypatch):
        import views.ui as ui_mod

        warmed = []
        monkeypatch.setattr(ui_mod, "cached_path", lambda src: None)
        monkeypatch.setattr(ui_mod, "warm", lambda src: warmed.append(src))
        api = make_api()
        api.poster_src.return_value = "http://cdn/img.jpg"
        result = poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE)
        assert warmed == ["http://cdn/img.jpg"]
        assert isinstance(result.content, ft.Image)

    def test_no_page_skips_stale_fetch_watchdog(self, monkeypatch):
        # backward compatibility: callers that don't pass `page` (most of
        # them) get the exact old behavior, no watchdog armed at all
        import views.ui as ui_mod

        monkeypatch.setattr(ui_mod, "cached_path", lambda src: None)
        monkeypatch.setattr(ui_mod, "warm", lambda src: None)
        api = make_api()
        api.poster_src.return_value = "http://cdn/img.jpg"
        result = poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE)
        assert isinstance(result.content, ft.Image)

    def test_stale_network_fetch_falls_back_after_timeout(self, monkeypatch):
        # a fetch that never resolves (the >1min Upcoming hang this guards
        # against) must degrade to the fallback icon instead of staying
        # blank forever
        import views.ui as ui_mod

        monkeypatch.setattr(ui_mod, "cached_path", lambda src: None)
        monkeypatch.setattr(ui_mod, "warm", lambda src: None)
        monkeypatch.setattr(ui_mod.asyncio, "sleep", AsyncMock(return_value=None))
        api = make_api()
        api.poster_src.return_value = "http://cdn/img.jpg"
        tasks = []
        page = fake_page()
        page.run_task = lambda coro: tasks.append(coro)
        result = poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE, page=page)
        assert isinstance(result.content, ft.Image)
        assert len(tasks) == 1
        asyncio.run(tasks[0]())
        assert isinstance(result.content, ft.Icon)

    def test_cache_hit_never_arms_watchdog(self, monkeypatch):
        # a cache hit renders instantly and can't hang — no watchdog needed
        import views.ui as ui_mod

        monkeypatch.setattr(ui_mod, "cached_path", lambda src: Path("/cached/img.jpg"))
        monkeypatch.setattr(ui_mod, "warm", lambda src: None)
        api = make_api()
        api.poster_src.return_value = "http://cdn/img.jpg"
        tasks = []
        page = fake_page()
        page.run_task = lambda coro: tasks.append(coro)
        poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE, page=page)
        assert tasks == []


class TestOpenZoomDialog:
    def test_no_src_returns_without_dialog(self):
        page = fake_page()
        api = make_api()
        open_zoom_dialog(page, api, None, 400)
        assert page._dialogs == []

    def test_no_big_url_returns_without_dialog(self):
        page = fake_page()
        api = make_api()
        api.poster_src.return_value = None
        open_zoom_dialog(page, api, "/img/poster.jpg", 400)
        assert page._dialogs == []

    def test_valid_src_shows_alert_dialog(self):
        page = fake_page()
        api = make_api()
        api.poster_src.return_value = "http://cdn/big.jpg"
        open_zoom_dialog(page, api, "/img/poster.jpg", 400)
        assert len(page._dialogs) == 1
        assert isinstance(page._dialogs[0], ft.AlertDialog)

    def test_dialog_contains_image_with_correct_width(self):
        page = fake_page()
        api = make_api()
        api.poster_src.return_value = "http://cdn/big.jpg"
        open_zoom_dialog(page, api, "/img/poster.jpg", 780)
        dialog = page._dialogs[0]
        assert dialog.content.width == 780


class TestBackdropBanner:
    def test_no_backdrop_no_edit_returns_none(self):
        page = fake_page()
        api = make_api()
        result = backdrop_banner(page, api, None)
        assert result is None

    def test_no_backdrop_with_edit_button_returns_container(self):
        page = fake_page()
        api = make_api()
        edit_btn = ft.IconButton(ft.Icons.EDIT)
        result = backdrop_banner(page, api, None, edit_button=edit_btn)
        assert isinstance(result, ft.Container)

    def test_backdrop_with_overlay_content_appends_it(self):
        page = fake_page()
        api = make_api()
        api.poster_src.return_value = None
        overlay = ft.Text("Overlay")
        result = backdrop_banner(page, api, "/img/bg.jpg", overlay_content=overlay)
        assert isinstance(result, ft.Container)

    def test_backdrop_with_edit_button_appends_it(self):
        page = fake_page()
        api = make_api()
        api.poster_src.return_value = None
        edit_btn = ft.IconButton(ft.Icons.EDIT)
        result = backdrop_banner(page, api, "/img/bg.jpg", edit_button=edit_btn)
        assert isinstance(result, ft.Container)

    def test_backdrop_url_wraps_in_gesture_detector(self):
        page = fake_page()
        api = make_api()
        api.poster_src.return_value = None
        result = backdrop_banner(page, api, "/img/bg.jpg")
        assert isinstance(result, ft.Container)
        inner = result.content
        assert isinstance(inner, ft.GestureDetector)

    def test_no_backdrop_no_gesture_detector(self):
        page = fake_page()
        api = make_api()
        edit_btn = ft.IconButton(ft.Icons.EDIT)
        result = backdrop_banner(page, api, None, edit_button=edit_btn)
        inner = result.content
        assert isinstance(inner, ft.Stack)


class TestMakeFollowButton:
    def _build(self, is_following=False):
        page = fake_page()
        api = make_api()
        notify = MagicMock()
        on_done = MagicMock()
        user = {"is_following": is_following}
        btn = make_follow_button(user, 42, api, page, lambda s: s, notify, on_done)
        return btn, api, page, notify, on_done

    def test_not_following_shows_add_icon(self):
        btn, _, _, _, _ = self._build(is_following=False)
        assert btn.icon == ft.Icons.ADD_CIRCLE_OUTLINE

    def test_following_shows_check_icon(self):
        btn, _, _, _, _ = self._build(is_following=True)
        assert btn.icon == ft.Icons.CHECK_CIRCLE

    def test_on_click_when_not_following_calls_follow(self):
        btn, api, _, _, on_done = self._build(is_following=False)
        btn.on_click(None)
        api.follow.assert_called_once_with(42)
        on_done.assert_called_once()

    def test_on_click_when_following_calls_unfollow(self):
        btn, api, _, _, on_done = self._build(is_following=True)
        btn.on_click(None)
        api.unfollow.assert_called_once_with(42)
        on_done.assert_called_once()

    def test_on_click_api_error_notifies(self):
        btn, api, _, notify, on_done = self._build(is_following=False)
        api.follow.side_effect = ApiError(500, "server error")
        btn.on_click(None)
        notify.assert_called_once_with("server error", error=True)
        on_done.assert_not_called()


class TestImageFilePicker:
    def _setup_picker(self, page=None):
        if page is None:
            page = fake_page()
        captured: dict = {}
        status_log: list = []
        bytes_log: list = []

        def fake_fp_cls(**kwargs):
            captured["on_upload"] = kwargs.get("on_upload")
            mock_picker = MagicMock()
            mock_picker.pick_files = AsyncMock()
            mock_picker.upload = AsyncMock()
            captured["picker"] = mock_picker
            return mock_picker

        with patch.object(ft, "FilePicker", side_effect=fake_fp_cls):
            pick = image_file_picker(
                page,
                lambda b: bytes_log.append(b),
                lambda msg, error=False: status_log.append((msg, error)),
                lambda s: s,
            )

        return pick, captured, status_log, bytes_log

    def test_on_upload_error_calls_set_status_with_error(self):
        _, captured, status_log, _ = self._setup_picker()
        e = SimpleNamespace(error="Upload failed", progress=0)
        captured["on_upload"](e)
        assert any(err for _, err in status_log)

    def test_on_upload_error_shows_a_plain_message_and_logs_flets_text(self, caplog):
        """Regression: Flet's raw English error text used to be pasted
        into the status line, in every UI language."""
        _, captured, status_log, _ = self._setup_picker()
        with caplog.at_level("WARNING", logger="views.ui"):
            captured["on_upload"](SimpleNamespace(error="HTTP 413 Payload Too Large", progress=0))
        assert status_log == [("Upload failed", True)]
        assert "HTTP 413 Payload Too Large" in caplog.text

    def test_on_upload_progress_not_one_is_noop(self):
        _, captured, status_log, bytes_log = self._setup_picker()
        e = SimpleNamespace(error=None, progress=0.5, file_name="x.jpg")
        captured["on_upload"](e)
        assert status_log == []
        assert bytes_log == []

    def test_on_upload_progress_one_reads_file_bytes(self):
        _, captured, status_log, bytes_log = self._setup_picker()
        tmp = UPLOAD_DIR / "test_upload.jpg"
        tmp.write_bytes(b"fake_image")
        try:
            e = SimpleNamespace(error=None, progress=1.0, file_name="test_upload.jpg")
            captured["on_upload"](e)
            assert bytes_log == [b"fake_image"]
        finally:
            if tmp.exists():
                tmp.unlink()

    def test_on_upload_progress_one_read_oserror_calls_set_status(self, caplog):
        _, captured, status_log, bytes_log = self._setup_picker()
        e = SimpleNamespace(error=None, progress=1.0, file_name="nonexistent_file_xyz.jpg")
        with caplog.at_level("WARNING", logger="views.ui"):
            captured["on_upload"](e)
        # the OSError (path and errno) is logged, not shown
        assert status_log == [("Could not read that file", True)]
        assert "could not read uploaded file" in caplog.text
        assert bytes_log == []

    def test_on_upload_unlink_failure_is_logged_not_raised(self):
        _, captured, status_log, bytes_log = self._setup_picker()
        tmp = UPLOAD_DIR / "test_unlink.jpg"
        tmp.write_bytes(b"data")
        try:
            with patch.object(Path, "unlink", side_effect=OSError("permission denied")):
                e = SimpleNamespace(error=None, progress=1.0, file_name="test_unlink.jpg")
                captured["on_upload"](e)
            assert bytes_log == [b"data"]
        finally:
            if tmp.exists():
                tmp.unlink()

    def test_pick_no_files_returned_calls_set_status(self):
        pick, captured, status_log, _ = self._setup_picker()
        captured["picker"].pick_files = AsyncMock(return_value=None)
        asyncio.run(pick())
        assert len(status_log) == 1

    def test_pick_desktop_path_reads_bytes(self):
        pick, captured, status_log, bytes_log = self._setup_picker()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as f:
            f.write(b"desktop_bytes")
            tmp_path = f.name
        try:
            captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=tmp_path, name="img.jpg")])
            asyncio.run(pick())
            assert bytes_log == [b"desktop_bytes"]
        finally:
            os.unlink(tmp_path)

    def test_pick_desktop_path_oserror_calls_set_status(self):
        pick, captured, status_log, bytes_log = self._setup_picker()
        captured["picker"].pick_files = AsyncMock(
            return_value=[SimpleNamespace(path="/nonexistent/img.jpg", name="img.jpg")]
        )
        asyncio.run(pick())
        assert any(err for _, err in status_log)

    def test_pick_web_no_path_uploads_file(self):
        page = fake_page()
        pick, captured, status_log, _ = self._setup_picker(page)
        captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="web.jpg")])
        captured["picker"].upload = AsyncMock()
        asyncio.run(pick())
        captured["picker"].upload.assert_called_once()

    def test_pick_web_upload_exception_calls_set_status(self, caplog):
        page = fake_page()
        pick, captured, status_log, _ = self._setup_picker(page)
        captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="web.jpg")])
        captured["picker"].upload = AsyncMock(side_effect=Exception("network error"))
        with caplog.at_level("WARNING", logger="views.ui"):
            asyncio.run(pick())
        # "Uploading…" first, then the plain failure; the exception text only in the log
        assert status_log[-1] == ("Upload failed", True)
        assert not any("network error" in msg for msg, _ in status_log)
        assert "could not upload web.jpg" in caplog.text


class TestOpenAlternateImagePicker:
    def _call(self, api, *, tmdb_alternates=None, apply_upload=None, clear_custom=None, current_url=None):
        page = fake_page()
        changed_items = []
        open_alternate_image_picker(
            page,
            api,
            locked_title="Premium required",
            locked_text="Upgrade to change images",
            dialog_title="Pick an image",
            success_text="Image updated",
            preview_width=100,
            preview_height=150,
            tmdb_alternates=tmdb_alternates,
            apply_tmdb=lambda url: {"url": url},
            apply_upload=apply_upload,
            clear_custom=clear_custom,
            restore_label="Restore default",
            alternates_label="Alternates",
            no_alternates_label="No alternates",
            load_error_label="Load failed",
            current_url=current_url,
            on_changed=lambda item: changed_items.append(item),
        )
        return page, changed_items

    def test_check_premium_api_error_shows_snackbar(self):
        api = make_api()
        api.me.side_effect = Exception("timeout")
        page, _ = self._call(api)
        assert any(isinstance(d, ft.SnackBar) for d in page._dialogs)

    def test_check_premium_not_premium_shows_locked_dialog(self):
        api = make_api()
        api.me.return_value = {"is_premium": False}
        page, _ = self._call(api)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) == 1

    def test_check_premium_is_premium_shows_picker_dialog(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, tmdb_alternates=lambda: [])
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) == 1

    def test_locked_dialog_has_close_button(self):
        api = make_api()
        api.me.return_value = {"is_premium": False}
        page, _ = self._call(api)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        close_btn = dialog.title.controls[1]
        assert isinstance(close_btn, ft.IconButton)
        close_btn.on_click(None)

    def test_load_alternates_with_items_builds_tiles(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"
        alternates = [{"preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        page, _ = self._call(api, tmdb_alternates=lambda: alternates)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_load_alternates_no_items_shows_no_alternates_label(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, tmdb_alternates=lambda: [])
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_load_alternates_exception_shows_error_text(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}

        def bad_alternates():
            raise Exception("api down")

        page, _ = self._call(api, tmdb_alternates=bad_alternates)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_choose_tmdb_tile_tap_triggers_on_changed(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"
        alternates = [{"preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        page, changed = self._call(api, tmdb_alternates=lambda: alternates)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        grid_holder_idx = len(column.controls) - 1
        grid_holder = column.controls[grid_holder_idx]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        detector = tile if isinstance(tile, ft.GestureDetector) else tile.controls[0]
        detector.on_tap(None)
        assert len(changed) == 1

    def test_current_url_tile_marked_active(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"
        alternates = [{"preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        page, _ = self._call(api, tmdb_alternates=lambda: alternates, current_url="/img/a.jpg")
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        grid_holder = column.controls[-1]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        assert isinstance(tile, ft.Stack)

    def test_with_apply_upload_adds_upload_button(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, tmdb_alternates=lambda: [], apply_upload=lambda b: {"uploaded": True})
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        top_row = column.controls[0]
        assert isinstance(top_row, ft.Row)

    def test_with_clear_custom_adds_restore_button(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, tmdb_alternates=lambda: [], clear_custom=lambda: {"cleared": True})
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        top_row = column.controls[0]
        assert isinstance(top_row, ft.Row)

    def test_apply_error_calls_set_status(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"

        def bad_apply(url):
            raise ApiError(500, "patch failed")

        page = fake_page()
        changed = []
        open_alternate_image_picker(
            page,
            api,
            locked_title="L",
            locked_text="T",
            dialog_title="D",
            success_text="S",
            preview_width=100,
            preview_height=150,
            tmdb_alternates=lambda: [{"preview_url": "/img/a.jpg", "url": "/img/a.jpg"}],
            apply_tmdb=bad_apply,
            on_changed=lambda item: changed.append(item),
            alternates_label="Alt",
            no_alternates_label="None",
            load_error_label="Err",
        )
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        grid_holder = column.controls[-1]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        detector = tile if isinstance(tile, ft.GestureDetector) else tile.controls[0]
        detector.on_tap(None)
        assert changed == []


class TestColorSwatchRowSetCurrent:
    def test_set_current_updates_swatch_selection(self):
        picks = []
        row = color_swatch_row("#ff0000", ["#ff0000", "#00ff00"], lambda c: picks.append(c))
        set_current = row.data["set_current"]
        set_current("#00ff00")
        ff_swatch = next(
            s for s in row.controls if isinstance(s, ft.Container) and s.data and s.data.get("color") == "#ff0000"
        )
        assert ff_swatch.border.top.width == 1

    def test_key_prefix_sets_stable_keys(self):
        row = color_swatch_row(
            None,
            ["#aabbcc"],
            lambda c: None,
            key_prefix="test",
        )
        assert row.key is not None


class TestNavigateSafeCoroutine:
    def test_go_coroutine_awaits_push_route(self):
        page = fake_page()
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)

        from views.ui import navigate_safe

        navigate_safe(page, "/library")
        assert len(tasks) == 1

        pushed = []

        async def fake_push_route(route):
            pushed.append(route)

        page.push_route = fake_push_route
        asyncio.run(tasks[0]())
        assert pushed == ["/library"]


class TestHexFieldWithSwatchInvalidDigits:
    def test_on_change_invalid_non_empty_digits_calls_field_on_change_only(self):
        page = fake_page()
        picks = []
        result = hex_field_with_swatch(page, None, lambda v: picks.append(v))
        wrapper = result[0]
        inner_row = wrapper.content
        dot = inner_row.controls[0].controls[0]
        field = inner_row.controls[1]
        original_bgcolor = dot.bgcolor
        field.value = "xyz"
        field.on_change(None)
        assert dot.bgcolor == original_bgcolor
        assert picks == []


class TestOpenAlternateImagePickerRemainingBranches:
    def _picker_dialog(self, api, **kwargs):
        page = fake_page()
        changed = []
        open_alternate_image_picker(
            page,
            api,
            locked_title="L",
            locked_text="T",
            dialog_title="D",
            success_text="S",
            preview_width=100,
            preview_height=150,
            apply_tmdb=lambda url: {"url": url},
            on_changed=lambda item: changed.append(item),
            alternates_label="Alt",
            no_alternates_label="None",
            load_error_label="Err",
            **kwargs,
        )
        dialog = next((d for d in page._dialogs if isinstance(d, ft.AlertDialog)), None)
        return page, dialog, changed

    def test_no_tmdb_alternates_skips_grid_section(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        _, dialog, _ = self._picker_dialog(api, tmdb_alternates=None)
        assert dialog is not None
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_alternate_with_no_src_is_skipped(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = None
        alternates = [{"preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        _, dialog, changed = self._picker_dialog(api, tmdb_alternates=lambda: alternates)
        assert dialog is not None
        column = dialog.content.controls[0]
        grid_holder = column.controls[-1]
        assert isinstance(grid_holder, ft.Column)
        no_alt_text = grid_holder.controls[0]
        assert isinstance(no_alt_text, ft.Text)

    def test_clear_button_triggers_apply_clear_custom(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        clear_custom_calls = []
        _, dialog, changed = self._picker_dialog(
            api,
            tmdb_alternates=lambda: [],
            clear_custom=lambda: clear_custom_calls.append(1) or {"cleared": True},
        )
        column = dialog.content.controls[0]
        top_row = column.controls[0]
        restore_btn = top_row.controls[0]
        restore_btn.on_click(None)
        assert len(clear_custom_calls) == 1
        assert len(changed) == 1

    def test_set_busy_iterates_buttons_list(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"
        alternates = [{"preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        _, dialog, changed = self._picker_dialog(
            api,
            tmdb_alternates=lambda: alternates,
            clear_custom=lambda: {"cleared": True},
        )
        column = dialog.content.controls[0]
        grid_holder = column.controls[-1]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        detector = tile if isinstance(tile, ft.GestureDetector) else tile.controls[0]
        detector.on_tap(None)
        assert len(changed) == 1

    def test_upload_bytes_triggers_apply_upload(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        upload_calls = []

        with patch.object(ft, "FilePicker") as MockFP:
            mock_picker = MagicMock()

            def fake_fp_cls(**kwargs):
                mock_picker.pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="test.jpg")])
                mock_picker.upload = AsyncMock()
                mock_picker._kwargs = kwargs
                return mock_picker

            MockFP.side_effect = fake_fp_cls

            with patch("views.ui.image_file_picker") as mock_ifp:
                on_bytes_holder = {}

                def fake_ifp(pg, on_bytes, set_status, tr_fn):
                    on_bytes_holder["fn"] = on_bytes

                    async def pick(e=None):
                        on_bytes_holder["fn"](b"raw_bytes")

                    return pick

                mock_ifp.side_effect = fake_ifp

                page2 = fake_page()
                changed2 = []
                open_alternate_image_picker(
                    page2,
                    api,
                    locked_title="L",
                    locked_text="T",
                    dialog_title="D",
                    success_text="S",
                    preview_width=100,
                    preview_height=150,
                    tmdb_alternates=lambda: [],
                    apply_tmdb=lambda url: {"url": url},
                    apply_upload=lambda raw: upload_calls.append(raw) or {"uploaded": True},
                    on_changed=lambda item: changed2.append(item),
                    alternates_label="Alt",
                    no_alternates_label="None",
                    load_error_label="Err",
                )
                dialog2 = next(d for d in page2._dialogs if isinstance(d, ft.AlertDialog))
                col2 = dialog2.content.controls[0]
                top_row2 = col2.controls[0]
                upload_btn2 = top_row2.controls[0]
                asyncio.run(upload_btn2.on_click(None))
                assert len(changed2) == 1
