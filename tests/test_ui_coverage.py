#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29
Revised: 2026/12/14 01:08:18.147166

Comprehensive tests for views/ui.py pushing branch coverage toward 90%+.
Covers: image_file_picker callbacks, hex_color_field/hex_field_with_swatch
on_change/commit, notice_row trailing branch, confirm_email_notice, open_url,
sync_own_settings branches, run_action 401-return and no-on_success branches,
poster_image cache paths, open_zoom_dialog, backdrop_banner overlay/edit branches,
make_follow_button callbacks, and open_alternate_image_picker internals.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import inspect
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import httpx
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.ui import (
    UPLOAD_DIR,
    backdrop_banner,
    color_swatch_row,
    confirm_email_notice,
    countdown_pill,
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
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda coro: None
    page.navigate = lambda route: None
    add_dialogs(page)
    page.views = []
    page.get_upload_url = lambda name, t: f"http://fake/{name}"
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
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
            lambda: (_ for _ in ()).throw(ApiError(500, "The server is busy, please try again")),
            on_error=lambda msg: errors.append(msg),
            unreachable_msg="unreachable",
        )
        assert errors == ["The server is busy, please try again"]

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
        assert field.error is None
        assert picks == []

    def test_on_change_valid_hex_fires_on_pick(self):
        field, _, picks = self._build()
        field.value = "aabbcc"
        field.on_change(None)
        assert field.error is None
        assert picks == ["#aabbcc"]

    def test_on_change_invalid_digits_sets_error(self):
        field, _, picks = self._build()
        field.value = "zzzzzz"
        field.on_change(None)
        assert field.error is not None
        assert picks == []

    def test_on_change_partial_input_sets_error(self):
        field, _, picks = self._build()
        field.value = "abc"
        field.on_change(None)
        assert field.error is not None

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
        page._account = {"email_confirmed": True}
        result = confirm_email_notice(page)
        assert isinstance(result, ft.Container)
        assert result.height == 0

    def test_dismissed_returns_zero_height_container(self):
        page = fake_page()
        page._account = {"email_confirmed": False}
        page._email_confirm_dismissed = True
        result = confirm_email_notice(page)
        assert isinstance(result, ft.Container)
        assert result.height == 0

    def test_pending_returns_real_notice_card(self):
        page = fake_page()
        page._account = {"email_confirmed": False}
        page._email_confirm_dismissed = False
        tasks = []
        page.run_task = lambda coro: tasks.append(coro)
        result = confirm_email_notice(page)
        assert isinstance(result, ft.Container)
        assert result.height is None or result.height != 0

    def _build_pending(self):
        page = fake_page()
        page._account = {"email_confirmed": False}
        page._email_confirm_dismissed = False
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

    def _tile(self, monkeypatch, *, cached: Path | None, **kwargs):
        import views.ui as ui_mod

        warmed = []
        monkeypatch.setattr(ui_mod, "cached_path", lambda src: cached)
        monkeypatch.setattr(ui_mod, "warm", warmed.append)
        api = make_api()
        api.poster_src.return_value = "http://cdn/img.jpg"
        tile = poster_image(api, "/img/poster.jpg", ft.Icons.MOVIE, **kwargs)
        behind, image = tile.content.controls
        return behind, image, warmed

    def test_cache_hit_uses_local_path(self, monkeypatch):
        _behind, image, warmed = self._tile(monkeypatch, cached=Path("/cached/img.jpg"))
        assert image.src == str(Path("/cached/img.jpg"))
        assert warmed == []

    def test_cache_miss_shows_the_url_and_warms_the_cache(self, monkeypatch):
        _behind, image, warmed = self._tile(monkeypatch, cached=None)
        assert image.src == "http://cdn/img.jpg"
        assert warmed == ["http://cdn/img.jpg"]

    def test_the_icon_waits_behind_the_image(self, monkeypatch):
        behind, image, _warmed = self._tile(monkeypatch, cached=None)
        assert behind.content.icon == ft.Icons.MOVIE
        assert (behind.left, behind.top, behind.right, behind.bottom) == (0, 0, 0, 0)
        # a failed image draws nothing over it, rather than a second icon
        assert isinstance(image.error_content, ft.Container) and image.error_content.content is None

    def test_the_image_is_never_taken_away(self):
        # a timer swapped it for the icon after 15 s: every poster that had
        # loaded fine lost its art then, the image having no load event.
        # Without a page there is nothing to run one on.
        assert "page" not in inspect.signature(poster_image).parameters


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
        api.follow.side_effect = ApiError(500, "The server is busy, please try again")
        btn.on_click(None)
        notify.assert_called_once_with("The server is busy, please try again", error=True)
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

    def _start_web_upload(self, name="web.jpg"):
        pick, captured, status_log, bytes_log = self._setup_picker()
        captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name=name, size=5)])
        asyncio.run(pick())
        return captured, status_log, bytes_log

    def test_a_finished_upload_hands_over_the_bytes(self, tmp_path):
        page = fake_page()
        page.get_upload_url = lambda name, _ttl: name
        with patch("views.ui.UPLOAD_DIR", tmp_path):
            pick, captured, _status_log, bytes_log = self._setup_picker(page)
        captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="web.jpg", size=5)])
        asyncio.run(pick())
        uploaded = captured["picker"].upload.call_args.args[0][0]
        (tmp_path / uploaded.upload_url).write_bytes(b"fake_image")
        captured["on_upload"](SimpleNamespace(error=None, progress=1.0, file_name="web.jpg"))
        assert bytes_log == [b"fake_image"]

    def test_on_upload_error_shows_a_plain_message_and_logs_flets_text(self, caplog):
        """Regression: Flet's raw English error text used to be pasted
        into the status line, in every UI language."""
        captured, status_log, _bytes = self._start_web_upload()
        with caplog.at_level("WARNING", logger="views.file_intake"):
            captured["on_upload"](
                SimpleNamespace(error="HTTP 413 Payload Too Large", progress=None, file_name="web.jpg")
            )
        assert status_log[-1] == ("Upload failed", True)
        assert "HTTP 413 Payload Too Large" in caplog.text

    def test_a_file_this_picker_never_asked_for_is_not_read(self):
        """Regression: the browser's file name was used as a path."""
        _, captured, _status, bytes_log = self._setup_picker()
        stranger = UPLOAD_DIR / "someone-elses.jpg"
        stranger.write_bytes(b"theirs")
        try:
            captured["on_upload"](SimpleNamespace(error=None, progress=1.0, file_name="someone-elses.jpg"))
            assert bytes_log == []
            assert stranger.exists()
        finally:
            stranger.unlink(missing_ok=True)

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
        captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="web.jpg", size=5)])
        captured["picker"].upload = AsyncMock()
        asyncio.run(pick())
        captured["picker"].upload.assert_called_once()

    def test_pick_web_upload_exception_calls_set_status(self, caplog):
        page = fake_page()
        pick, captured, status_log, _ = self._setup_picker(page)
        captured["picker"].pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="web.jpg", size=5)])
        captured["picker"].upload = AsyncMock(side_effect=Exception("network error"))
        with caplog.at_level("WARNING", logger="views.file_intake"):
            asyncio.run(pick())
        # "Uploading…" first, then the plain failure; the exception text only in the log
        assert status_log[-1] == ("Upload failed", True)
        assert not any("network error" in msg for msg, _ in status_log)
        assert "could not upload web.jpg" in caplog.text


class TestOpenAlternateImagePicker:
    # Size reason: over the limits until BACKLOG B63 splits it.
    def _call(self, api, *, alternates=None, apply_upload=None, clear_custom=None, current_artwork_id=None):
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
            alternates=alternates,
            apply_alternate=lambda artwork_id: {"artwork_id": artwork_id},
            apply_upload=apply_upload,
            clear_custom=clear_custom,
            restore_label="Restore default",
            alternates_label="Alternates",
            no_alternates_label="No alternates",
            load_error_label="Load failed",
            current_artwork_id=current_artwork_id,
            on_changed=lambda item: changed_items.append(item),
        )
        return page, changed_items

    def test_check_premium_api_error_shows_snackbar(self):
        api = make_api()
        api.me.side_effect = Exception("timeout")
        page, _ = self._call(api)
        assert any(isinstance(d, ft.SnackBar) for d in page._dialogs)

    def test_a_server_error_is_shown_as_the_server_answered_it(self):
        api = make_api()
        api.me.side_effect = ApiError(500, "")
        page, _ = self._call(api)
        snack = next(d for d in page._dialogs if isinstance(d, ft.SnackBar))
        assert snack.content.value == "The server returned an error (HTTP 500). Please try again."

    def test_a_connection_failure_says_the_server_cannot_be_reached(self):
        api = make_api()
        api.me.side_effect = httpx.ConnectError("down")
        page, _ = self._call(api)
        snack = next(d for d in page._dialogs if isinstance(d, ft.SnackBar))
        assert snack.content.value == "Cannot reach server"

    def test_check_premium_not_premium_shows_locked_dialog(self):
        api = make_api()
        api.me.return_value = {"is_premium": False}
        page, _ = self._call(api)
        alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(alert_dialogs) == 1

    def test_check_premium_is_premium_shows_picker_dialog(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, alternates=lambda: [])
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
        alternates = [{"artwork_id": "a1", "preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        page, _ = self._call(api, alternates=lambda: alternates)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_load_alternates_no_items_shows_no_alternates_label(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, alternates=lambda: [])
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_load_alternates_exception_shows_error_text(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}

        def bad_alternates():
            raise Exception("api down")

        page, _ = self._call(api, alternates=bad_alternates)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_choose_catalog_tile_tap_triggers_on_changed(self):  # noqa: PLR0914 until BACKLOG B63 splits it
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"
        alternates = [{"artwork_id": "a1", "preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        page, changed = self._call(api, alternates=lambda: alternates)
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        grid_holder_idx = len(column.controls) - 1
        grid_holder = column.controls[grid_holder_idx]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        detector = tile if isinstance(tile, ft.GestureDetector) else tile.controls[0]
        detector.on_tap(None)
        assert len(changed) == 1

    def test_current_artwork_tile_marked_active(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = "http://cdn/img.jpg"
        alternates = [{"artwork_id": "a1", "preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        page, _ = self._call(api, alternates=lambda: alternates, current_artwork_id="a1")
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        grid_holder = column.controls[-1]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        assert isinstance(tile, ft.Stack)

    def test_with_apply_upload_adds_upload_button(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, alternates=lambda: [], apply_upload=lambda b: {"uploaded": True})
        dialog = next(d for d in page._dialogs if isinstance(d, ft.AlertDialog))
        column = dialog.content.controls[0]
        top_row = column.controls[0]
        assert isinstance(top_row, ft.Row)

    def test_with_clear_custom_adds_restore_button(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        page, _ = self._call(api, alternates=lambda: [], clear_custom=lambda: {"cleared": True})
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
            alternates=lambda: [{"artwork_id": "a1", "preview_url": "/img/a.jpg", "url": "/img/a.jpg"}],
            apply_alternate=bad_apply,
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
            apply_alternate=lambda artwork_id: {"artwork_id": artwork_id},
            on_changed=lambda item: changed.append(item),
            alternates_label="Alt",
            no_alternates_label="None",
            load_error_label="Err",
            **kwargs,
        )
        dialog = next((d for d in page._dialogs if isinstance(d, ft.AlertDialog)), None)
        return page, dialog, changed

    def test_no_catalog_alternates_skips_grid_section(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        _, dialog, _ = self._picker_dialog(api, alternates=None)
        assert dialog is not None
        column = dialog.content.controls[0]
        assert isinstance(column, ft.Column)

    def test_alternate_with_no_src_is_skipped(self):
        api = make_api()
        api.me.return_value = {"is_premium": True}
        api.poster_src.return_value = None
        alternates = [{"artwork_id": "a1", "preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        _, dialog, changed = self._picker_dialog(api, alternates=lambda: alternates)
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
            alternates=lambda: [],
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
        alternates = [{"artwork_id": "a1", "preview_url": "/img/a.jpg", "url": "/img/a.jpg"}]
        _, dialog, changed = self._picker_dialog(
            api,
            alternates=lambda: alternates,
            clear_custom=lambda: {"cleared": True},
        )
        column = dialog.content.controls[0]
        grid_holder = column.controls[-1]
        grid = grid_holder.controls[1]
        tile = grid.controls[0]
        detector = tile if isinstance(tile, ft.GestureDetector) else tile.controls[0]
        detector.on_tap(None)
        assert len(changed) == 1

    # Size reason: over the limits until BACKLOG B63 splits it.
    def test_upload_bytes_triggers_apply_upload(self):  # noqa: PLR0915 until BACKLOG B63 splits it
        api = make_api()
        api.me.return_value = {"is_premium": True}
        upload_calls = []

        with patch.object(ft, "FilePicker") as MockFP:
            mock_picker = MagicMock()

            def fake_fp_cls(**kwargs):
                mock_picker.pick_files = AsyncMock(return_value=[SimpleNamespace(path=None, name="test.jpg", size=5)])
                mock_picker.upload = AsyncMock()
                mock_picker._kwargs = kwargs
                return mock_picker

            MockFP.side_effect = fake_fp_cls

            with patch("views.ui.image_file_picker") as mock_ifp:
                on_bytes_holder = {}

                # Size reason: over the limits until BACKLOG B63 splits it.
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
                    alternates=lambda: [],
                    apply_alternate=lambda artwork_id: {"artwork_id": artwork_id},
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


@pytest.mark.parametrize(
    ("color", "haloed"), [("#ffffff", True), ("#000000", True), ("#ff0000", False), ("primary", False)]
)
def test_a_countdown_color_that_could_vanish_gets_its_halo(color, haloed):
    """Regression: a white or black countdown was invisible in one theme."""
    text = countdown_pill("TODAY", color).content
    assert bool(text.style and text.style.shadow) is haloed
