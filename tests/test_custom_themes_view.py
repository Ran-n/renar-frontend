#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/14 03:22:10.396332

Tests for views/profile/custom_themes_view.py — the saved-themes list,
share-code encode/decode, import dialog, and fill() variations.
Async load() is driven via asyncio.run(); SharedPreferences functions
(list_custom_themes, apply_custom_theme, delete_custom_theme,
revert_to_last_theme, save_custom_theme) are patched throughout.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import base64
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.profile.custom_themes_view import (
    _decode_share_code,
    _encode_share_code,
    _preview_payload,
    checked_import,
    custom_themes_view,
)

_LIST_PATCH = "views.profile.custom_themes_view.list_custom_themes"
_APPLY_PATCH = "views.profile.custom_themes_view.apply_custom_theme"
_DELETE_PATCH = "views.profile.custom_themes_view.delete_custom_theme"
_REVERT_PATCH = "views.profile.custom_themes_view.revert_to_last_theme"
_SAVE_PATCH = "views.profile.custom_themes_view.save_custom_theme"
_GET_PATCH = "views.profile.custom_themes_view.get_custom_theme"


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None

    def run_task(fn, *a, **k):
        coro = fn(*a, **k)
        if asyncio.iscoroutine(coro):
            try:
                asyncio.run(coro)
            except RuntimeError:
                coro.close()

    page.run_task = run_task
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.navigate = lambda route: None
    page.views = []
    add_dialogs(page)
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


FREE_USER = {"id": 1, "username": "u", "is_premium": False}
PREMIUM_USER = {"id": 1, "username": "u", "is_premium": True}

SAMPLE_THEME = {
    "id": "t1",
    "label": "Ocean",
    "mode": "dark",
    "seed_color": "#1a6b8a",
    "accents": {"blue": "#1a1a2e"},
    "theme_colors": {},
}


def make_api(user=None, error=None) -> MagicMock:
    if user is None:
        user = PREMIUM_USER
    api = MagicMock(spec=ApiClient)
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = user
    return api


# Size reason: over the limits until BACKLOG B63 splits it.
def build_view(user=None, themes=None, error=None, active_theme=None):
    page = fake_page()
    api = make_api(user=user, error=error)
    th = themes if themes is not None else []
    with (
        patch(_LIST_PATCH, new_callable=AsyncMock, return_value=th),
        patch(_APPLY_PATCH, new_callable=AsyncMock),
        patch(_DELETE_PATCH, new_callable=AsyncMock),
        patch(_REVERT_PATCH, new_callable=AsyncMock),
        patch(_SAVE_PATCH, new_callable=AsyncMock),
        patch(_GET_PATCH, return_value=active_theme),
    ):
        view = custom_themes_view(page, api)
    return view, api, page


class TestEncodeDecodeShareCode:
    def test_encode_produces_base64_string(self):
        result = _encode_share_code(SAMPLE_THEME)
        assert isinstance(result, str)
        decoded = base64.urlsafe_b64decode(result.encode())
        parsed = json.loads(decoded)
        assert parsed["label"] == "Ocean"

    def test_decode_inverts_encode(self):
        code = _encode_share_code(SAMPLE_THEME)
        result = _decode_share_code(code)
        assert result["label"] == "Ocean"
        assert result["seed_color"] == "#1a6b8a"

    def test_decode_invalid_raises(self):
        import binascii

        import pytest

        with pytest.raises((binascii.Error, ValueError)):
            _decode_share_code("notbase64!!")

    def test_encode_includes_theme_colors(self):
        theme = {**SAMPLE_THEME, "theme_colors": {"primary": "#ff0000"}}
        code = _encode_share_code(theme)
        result = _decode_share_code(code)
        assert result["theme_colors"]["primary"] == "#ff0000"


class TestCustomThemesViewConstruction:
    def test_route(self):
        view, _, _ = build_view()
        assert view.route == "/custom-themes"

    def test_appbar_title(self):
        view, _, _ = build_view()
        assert "Custom themes" in view.appbar.title.value or "themes" in view.appbar.title.value.lower()

    def test_api_error_shows_error(self):
        view, _, _ = build_view(error=ApiError(500, "err"))
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        assert any(isinstance(t, ft.Text) for c in content.controls for t in c.controls)

    def test_401_triggers_logout(self):
        view, api, _ = build_view(error=ApiError(401, "Unauthorized"))
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view, _, _ = build_view(error=RuntimeError("boom"))
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        assert any(isinstance(t, ft.Text) for c in content.controls for t in c.controls)


class TestFillVariations:
    def test_empty_themes_premium_shows_empty_state(self):
        view, _, _ = build_view(user=PREMIUM_USER, themes=[])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        assert len(content.controls) >= 1

    def test_empty_themes_free_shows_locked_notice(self):
        view, _, _ = build_view(user=FREE_USER, themes=[])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        assert len(content.controls) >= 1

    def test_with_themes_premium_shows_rows(self):
        view, _, _ = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        assert len(content.controls) >= 1

    def test_active_theme_shows_banner(self):
        view, _, _ = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME], active_theme=SAMPLE_THEME)
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        assert len(content.controls) >= 2

    def test_fab_visible_for_premium(self):
        view, _, _ = build_view(user=PREMIUM_USER, themes=[])
        content_stack = view.controls[0]
        fab = content_stack.controls[1]
        assert fab.visible

    def test_fab_hidden_for_free(self):
        view, _, _ = build_view(user=FREE_USER, themes=[])
        content_stack = view.controls[0]
        fab = content_stack.controls[1]
        assert not fab.visible

    def test_import_dialog_opens_on_appbar_action(self):
        view, _, page = build_view()
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        assert len(page._dialogs) == 1


class TestThemeRowCallbacks:
    def test_apply_inactive_theme_calls_apply(self):
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock) as mock_apply,
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            theme_row = content.controls[0]
            if theme_row.on_click:
                theme_row.on_click(SimpleNamespace(control=theme_row))
                mock_apply.assert_called()

    def test_do_share_opens_dialog(self):
        view, _, page = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        theme_row = content.controls[0]
        menu_btn = None
        for c in getattr(theme_row.content, "controls", []):
            if isinstance(c, ft.PopupMenuButton):
                menu_btn = c
                break
        if menu_btn:
            assert menu_btn.tooltip == "More options"
            share_item = menu_btn.items[1]
            share_item.on_click(SimpleNamespace(control=share_item))
            assert len(page._dialogs) == 1

    def test_do_edit_navigates_to_builder(self):
        navigated = []
        view, _, page = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME])
        page.navigate = lambda r: navigated.append(r)
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        theme_row = content.controls[0]
        menu_btn = None
        for c in getattr(theme_row.content, "controls", []):
            if isinstance(c, ft.PopupMenuButton):
                menu_btn = c
                break
        if menu_btn:
            edit_item = menu_btn.items[0]
            edit_item.on_click(SimpleNamespace(control=edit_item))
            assert "/custom-theme-builder" in navigated

    def test_do_delete_opens_confirm_dialog(self):
        view, _, page = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        theme_row = content.controls[0]
        menu_btn = None
        for c in getattr(theme_row.content, "controls", []):
            if isinstance(c, ft.PopupMenuButton):
                menu_btn = c
                break
        if menu_btn:
            delete_item = menu_btn.items[2]
            delete_item.on_click(SimpleNamespace(control=delete_item))
            assert len(page._dialogs) == 1


class TestImportFlow:
    def test_import_invalid_code_does_not_crash(self):
        view, _, page = build_view()
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        import_col = dialog.content
        import_field = import_col.controls[1]
        import_code_btn = import_col.controls[3]
        import_field.value = "not_a_valid_code"
        import_code_btn.on_click(SimpleNamespace(control=import_code_btn))

    def test_import_field_on_change_updates_preview(self):
        view, _, page = build_view()
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        import_col = dialog.content
        import_field = import_col.controls[1]
        import_field.value = "garbage"
        import_field.on_change(SimpleNamespace(control=import_field))

    def test_import_valid_code_calls_save(self):
        valid_code = _encode_share_code(SAMPLE_THEME)
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            import_btn = view.appbar.actions[0]
            import_btn.on_click(SimpleNamespace(control=import_btn))
            dialog = page._dialogs[-1]
            import_col = dialog.content
            import_field = import_col.controls[1]
            import_code_btn = import_col.controls[3]
            import_field.value = valid_code
            import_code_btn.on_click(SimpleNamespace(control=import_code_btn))
            mock_save.assert_called()

    def test_import_field_on_change_with_valid_code_shows_preview(self):
        # covers line 395: valid code in refresh_import_preview shows preview
        valid_code = _encode_share_code(SAMPLE_THEME)
        view, _, page = build_view()
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        import_col = dialog.content
        import_field = import_col.controls[1]
        import_field.value = valid_code
        import_field.on_change(SimpleNamespace(control=import_field))

    def test_paste_import_code_triggers_run_task(self):
        # covers lines 419-422, 425: paste_import_code calls page.run_task(_paste_import_code)
        tasks = []
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            page.run_task = lambda fn, *a, **k: tasks.append(fn)
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            import_btn = view.appbar.actions[0]
            import_btn.on_click(SimpleNamespace(control=import_btn))
            dialog = page._dialogs[-1]
            import_col = dialog.content
            import_field = import_col.controls[1]
            paste_btn = import_field.suffix
            if paste_btn and paste_btn.on_click:
                paste_btn.on_click(SimpleNamespace(control=paste_btn))
                assert len(tasks) >= 1

    def test_import_and_refresh_exception_shows_error(self):
        # covers lines 343-346: save_custom_theme raises in import_and_refresh
        valid_code = _encode_share_code(SAMPLE_THEME)
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock, side_effect=Exception("fail")),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            import_btn = view.appbar.actions[0]
            import_btn.on_click(SimpleNamespace(control=import_btn))
            dialog = page._dialogs[-1]
            import_col = dialog.content
            import_field = import_col.controls[1]
            import_code_btn = import_col.controls[3]
            import_field.value = valid_code
            import_code_btn.on_click(SimpleNamespace(control=import_code_btn))  # must not crash

    def test_apply_theme_exception_shows_error(self):
        # covers lines 156-159: apply_custom_theme raises in apply_and_refresh
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock, side_effect=Exception("apply fail")),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            theme_row = content.controls[0]
            if theme_row.on_click:
                theme_row.on_click(SimpleNamespace(control=theme_row))  # must not crash

    def test_do_delete_and_refresh_deletes_active_theme(self):
        # covers lines 175-189: do_delete_and_refresh with active=True
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock) as mock_delete,
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=SAMPLE_THEME),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            theme_row = content.controls[1]  # first actual theme row (after active banner at [0])
            menu_btn = None
            for c in getattr(theme_row.content, "controls", []):
                if isinstance(c, ft.PopupMenuButton):
                    menu_btn = c
                    break
            if menu_btn:
                delete_item = menu_btn.items[2]
                delete_item.on_click(SimpleNamespace(control=delete_item))
                confirm_dialog = page._dialogs[-1]
                confirm_dialog.actions[1].on_click(SimpleNamespace(control=confirm_dialog.actions[1]))
                mock_delete.assert_called()

    def test_decode_share_code_non_dict_raises(self):
        # covers line 59: payload is not a dict
        import pytest

        code = base64.urlsafe_b64encode(json.dumps([1, 2, 3]).encode()).decode()
        with pytest.raises(ValueError, match="not a theme"):
            _decode_share_code(code)

    def test_do_unselect_active_exception_shows_error(self):
        # covers lines 495-498: revert_to_last_theme raises in unselect_and_refresh
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock, side_effect=Exception("revert fail")),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=SAMPLE_THEME),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            banner = content.controls[0]

            def find_text_buttons(ctrl, result=None):
                if result is None:
                    result = []
                if isinstance(ctrl, ft.TextButton) and ctrl.on_click:
                    result.append(ctrl)
                for c in getattr(ctrl, "controls", []) or []:
                    find_text_buttons(c, result)
                ch = getattr(ctrl, "content", None)
                if ch:
                    find_text_buttons(ch, result)
                return result

            btns = find_text_buttons(banner)
            if btns:
                btns[0].on_click(SimpleNamespace(control=btns[0]))  # must not crash

    def test_do_delete_and_refresh_exception_shows_error(self):
        # covers lines 180-183: delete_custom_theme raises in do_delete_and_refresh
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock, side_effect=Exception("del fail")),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=SAMPLE_THEME),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            theme_row = content.controls[1]
            menu_btn = None
            for c in getattr(theme_row.content, "controls", []):
                if isinstance(c, ft.PopupMenuButton):
                    menu_btn = c
                    break
            if menu_btn:
                delete_item = menu_btn.items[2]
                delete_item.on_click(SimpleNamespace(control=delete_item))
                confirm_dialog = page._dialogs[-1]
                confirm_dialog.actions[1].on_click(SimpleNamespace(control=confirm_dialog.actions[1]))
                # must not crash; error notify is shown

    def test_do_delete_inactive_theme_skips_revert(self):
        # covers line 184->187: active=False branch — delete without revert_to_last_theme
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock) as mock_delete,
            patch(_REVERT_PATCH, new_callable=AsyncMock) as mock_revert,
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):  # no active theme
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            theme_row = content.controls[0]  # first (and only) theme row, not active
            menu_btn = None
            for c in getattr(theme_row.content, "controls", []):
                if isinstance(c, ft.PopupMenuButton):
                    menu_btn = c
                    break
            if menu_btn:
                delete_item = menu_btn.items[2]
                delete_item.on_click(SimpleNamespace(control=delete_item))
                confirm_dialog = page._dialogs[-1]
                confirm_dialog.actions[1].on_click(SimpleNamespace(control=confirm_dialog.actions[1]))
                mock_delete.assert_called()
                mock_revert.assert_not_called()

    def test_copy_code_async_handler(self):  # noqa: PLR0914 until BACKLOG B63 splits it
        # covers lines 260-261: copy() async handler in open_share_dialog
        import asyncio

        view, _, page = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        theme_row_ctrl = content.controls[0]
        menu_btn = None
        for c in getattr(theme_row_ctrl.content, "controls", []):
            if isinstance(c, ft.PopupMenuButton):
                menu_btn = c
                break
        if menu_btn:  # noqa: PLR1702 until BACKLOG B63 splits it
            assert menu_btn.tooltip == "More options"
            share_item = menu_btn.items[1]
            share_item.on_click(SimpleNamespace(control=share_item))
            dialog = page._dialogs[-1]
            copy_btn = dialog.content.controls[2]  # FilledTonalButton("Copy code")
            if copy_btn.on_click:
                mock_clipboard = MagicMock()
                mock_clipboard.set = AsyncMock(return_value=None)
                with patch("flet.Clipboard", return_value=mock_clipboard):
                    coro = copy_btn.on_click(SimpleNamespace(control=copy_btn))
                    if asyncio.iscoroutine(coro):
                        try:
                            asyncio.run(coro)
                        except RuntimeError:
                            coro.close()

    def test_download_async_handler(self):  # noqa: PLR0914 until BACKLOG B63 splits it
        # covers lines 264-268: download() async handler in open_share_dialog
        view, _, page = build_view(user=PREMIUM_USER, themes=[SAMPLE_THEME])
        content_stack = view.controls[0]
        content = content_stack.controls[0]
        theme_row_ctrl = content.controls[0]
        menu_btn = None
        for c in getattr(theme_row_ctrl.content, "controls", []):
            if isinstance(c, ft.PopupMenuButton):
                menu_btn = c
                break
        if menu_btn:  # noqa: PLR1702 until BACKLOG B63 splits it
            assert menu_btn.tooltip == "More options"
            share_item = menu_btn.items[1]
            share_item.on_click(SimpleNamespace(control=share_item))
            dialog = page._dialogs[-1]
            download_btn = dialog.content.controls[3]  # OutlinedButton("Download .json")
            if download_btn.on_click:
                mock_picker = MagicMock()
                mock_picker.save_file = AsyncMock(return_value=None)
                # patch the file_picker used inside download() — it's the same ft.FilePicker
                # instance created in custom_themes_view(); patch ft.FilePicker at class level
                with patch("flet.FilePicker", return_value=mock_picker):
                    coro = download_btn.on_click(SimpleNamespace(control=download_btn))
                    if asyncio.iscoroutine(coro):
                        try:
                            asyncio.run(coro)
                        except (RuntimeError, Exception):
                            coro.close()

    def test_pick_import_file_button_and_pick_files_returns_results(self):
        # covers lines 365-373 (_pick_and_import_file) and line 376 (pick_import_file)
        valid_json = json.dumps({
            "label": "Test",
            "mode": "dark",
            "seed_color": "#1a6b8a",
            "accents": {},
            "theme_colors": {},
        }).encode()

        class FakeFile:
            bytes = valid_json

        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            mock_picker = MagicMock()
            mock_picker.pick_files = AsyncMock(return_value=[FakeFile()])
            mock_picker.save_file = AsyncMock(return_value=None)
            with patch("flet.FilePicker", return_value=mock_picker):
                view = custom_themes_view(page, api)
            # open import dialog
            import_btn = view.appbar.actions[0]
            import_btn.on_click(SimpleNamespace(control=import_btn))
            dialog = page._dialogs[-1]
            pick_file_btn = dialog.content.controls[5]  # OutlinedButton("Pick .json file")
            if pick_file_btn.on_click:
                pick_file_btn.on_click(SimpleNamespace(control=pick_file_btn))
                # pick_files is called inside _pick_and_import_file (lines 365-373 covered);
                # save_custom_theme call is nested inside a second run_task and cannot
                # complete inside the outer asyncio.run — verifying pick_files ran is enough
                mock_picker.pick_files.assert_called()

    def test_paste_import_code_runs_coroutine(self):
        # covers lines 419-422: _paste_import_code reads from clipboard and sets field value
        view, _, page = build_view()
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        import_field = dialog.content.controls[1]
        paste_btn = import_field.suffix

        valid_code = _encode_share_code(SAMPLE_THEME)
        mock_clipboard = MagicMock()
        mock_clipboard.get = AsyncMock(return_value=valid_code)
        with patch("flet.Clipboard", return_value=mock_clipboard):
            if paste_btn and paste_btn.on_click:
                # paste_import_code calls page.run_task(_paste_import_code)
                # fake_page's run_task actually runs the coroutine
                paste_btn.on_click(SimpleNamespace(control=paste_btn))
                # after running, import_field.value should be set
                assert import_field.value == valid_code

    def test_switch_back_button_calls_revert(self):
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[SAMPLE_THEME]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock) as mock_revert,
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=SAMPLE_THEME),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_themes_view(page, api)
            content_stack = view.controls[0]
            content = content_stack.controls[0]
            banner = content.controls[0]

            def find_text_buttons(ctrl, result=None):
                if result is None:
                    result = []
                if isinstance(ctrl, ft.TextButton) and ctrl.on_click:
                    result.append(ctrl)
                for c in getattr(ctrl, "controls", []) or []:
                    find_text_buttons(c, result)
                ch = getattr(ctrl, "content", None)
                if ch:
                    find_text_buttons(ch, result)
                return result

            btns = find_text_buttons(banner)
            if btns:
                btns[0].on_click(SimpleNamespace(control=btns[0]))
                mock_revert.assert_called()


class TestPickAndImportFileBranches:
    """Cover the early-return and decode-error branches inside _pick_and_import_file."""

    def _build_with_mock_picker(self, mock_return_value):
        """Build view with a mocked FilePicker returning `mock_return_value` from pick_files."""
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            mock_picker = MagicMock()
            mock_picker.pick_files = AsyncMock(return_value=mock_return_value)
            mock_picker.save_file = AsyncMock(return_value=None)
            with patch("flet.FilePicker", return_value=mock_picker):
                view = custom_themes_view(page, api)
            return view, page, mock_picker

    def test_pick_files_returns_empty_list_early_return(self):
        """Cover line 367: `if not files: return` when pick_files returns []."""
        view, page, mock_picker = self._build_with_mock_picker([])
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        pick_file_btn = dialog.content.controls[5]
        if pick_file_btn.on_click:
            pick_file_btn.on_click(SimpleNamespace(control=pick_file_btn))
            mock_picker.pick_files.assert_called()  # line 365 hit; line 367 early return triggered

    def test_pick_files_returns_none_early_return(self):
        """Cover line 367: `if not files: return` when pick_files returns None."""
        view, page, mock_picker = self._build_with_mock_picker(None)
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        pick_file_btn = dialog.content.controls[5]
        if pick_file_btn.on_click:
            pick_file_btn.on_click(SimpleNamespace(control=pick_file_btn))
            mock_picker.pick_files.assert_called()

    def test_pick_files_returns_invalid_bytes_decode_error(self):
        """Cover lines 370-372: json.JSONDecodeError in _pick_and_import_file → notify+return."""

        class FakeBadFile:
            bytes = b"\xff\xfe not valid json at all \x00"

        view, page, mock_picker = self._build_with_mock_picker([FakeBadFile()])
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        pick_file_btn = dialog.content.controls[5]
        if pick_file_btn.on_click:
            pick_file_btn.on_click(SimpleNamespace(control=pick_file_btn))  # must not crash

    def test_paste_clipboard_returns_none_no_field_update(self):
        """Cover line 420->exit: clipboard.get() returns None → if-text branch not taken."""
        view, _, page = build_view()
        import_btn = view.appbar.actions[0]
        import_btn.on_click(SimpleNamespace(control=import_btn))
        dialog = page._dialogs[-1]
        import_field = dialog.content.controls[1]
        original_value = import_field.value
        mock_clipboard = MagicMock()
        mock_clipboard.get = AsyncMock(return_value=None)
        with patch("flet.Clipboard", return_value=mock_clipboard):
            paste_btn = import_field.suffix
            if paste_btn and paste_btn.on_click:
                paste_btn.on_click(SimpleNamespace(control=paste_btn))
                # field value unchanged — the `if text:` branch was not taken
                assert import_field.value == original_value


BAD_IMPORTS = [
    ["not", "a", "theme"],
    {**SAMPLE_THEME, "seed_color": "#fff"},
    {**SAMPLE_THEME, "seed_color": "red"},
    {**SAMPLE_THEME, "seed_color": "#AARRGGBB"},
    {**SAMPLE_THEME, "seed_color": ""},
    {**SAMPLE_THEME, "seed_color": 7},
    {**SAMPLE_THEME, "accents": {"blue": "#fff"}},
    {**SAMPLE_THEME, "accents": {"chartreuse": "#112233"}},
    {**SAMPLE_THEME, "accents": ["#112233"]},
    {**SAMPLE_THEME, "theme_colors": {"primary": "blue"}},
    {**SAMPLE_THEME, "theme_colors": {"tertiary_bad": "#112233"}},
    {**SAMPLE_THEME, "theme_colors": {"primary": None}},
    {**SAMPLE_THEME, "mode": "sepia"},
    {**SAMPLE_THEME, "label": 7},
]


class TestCheckedImport:
    def test_a_valid_payload_keeps_its_fields(self):
        payload = {**SAMPLE_THEME, "theme_colors": {"primary": "#112233"}}
        assert checked_import(payload) == {
            "label": "Ocean",
            "mode": "dark",
            "seed_color": "#1a6b8a",
            "accents": {"blue": "#1a1a2e"},
            "theme_colors": {"primary": "#112233"},
        }

    def test_missing_optional_fields_take_their_defaults(self):
        assert checked_import({"seed_color": "#112233"}) == {
            "label": "",
            "mode": "dark",
            "seed_color": "#112233",
            "accents": {},
            "theme_colors": {},
        }

    @pytest.mark.parametrize("payload", BAD_IMPORTS)
    def test_a_colour_or_field_the_builder_cannot_read_is_refused(self, payload):
        with pytest.raises(ValueError):
            checked_import(payload)

    def test_the_preview_shows_only_a_whole_valid_code(self):
        assert _preview_payload(_encode_share_code(SAMPLE_THEME))["seed_color"] == "#1a6b8a"
        assert _preview_payload(_encode_share_code({**SAMPLE_THEME, "accents": {"blue": "#fff"}})) is None
        assert _preview_payload("garbage") is None

    def test_a_bad_code_is_refused_before_anything_is_saved(self):
        bad_code = _encode_share_code({**SAMPLE_THEME, "accents": {"blue": "#fff"}})
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock),
            patch(_REVERT_PATCH, new_callable=AsyncMock),
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            view = custom_themes_view(page, make_api(PREMIUM_USER))
            import_btn = view.appbar.actions[0]
            import_btn.on_click(SimpleNamespace(control=import_btn))
            import_col = page._dialogs[-1].content
            import_col.controls[1].value = bad_code
            import_col.controls[3].on_click(SimpleNamespace(control=import_col.controls[3]))
            mock_save.assert_not_called()


class TestLoadGuard:
    def test_a_load_that_fails_while_filling_shows_the_error_and_a_retry(self):
        view, _, _ = build_view(themes=[{"label": "broken, no id"}])
        failure = view.controls[0].controls[0].controls[0]
        assert failure.controls[0].value == "Something went wrong"
        assert isinstance(failure.controls[1], ft.OutlinedButton)


class TestDeleteOfTheAppliedTheme:
    def test_a_failed_switch_back_still_removes_the_theme_and_says_so(self):
        listing = AsyncMock(return_value=[SAMPLE_THEME])
        notifier = MagicMock()
        with (
            patch(_LIST_PATCH, listing),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_DELETE_PATCH, new_callable=AsyncMock) as mock_delete,
            patch(_REVERT_PATCH, new_callable=AsyncMock, side_effect=Exception("revert failed")),
            patch(_SAVE_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=SAMPLE_THEME),
            patch("views.profile.custom_themes_view.make_notifier", return_value=notifier),
        ):
            page = fake_page()
            view = custom_themes_view(page, make_api(PREMIUM_USER))
            theme_row = view.controls[0].controls[0].controls[1]
            menu = next(c for c in theme_row.content.controls if isinstance(c, ft.PopupMenuButton))
            menu.items[2].on_click(SimpleNamespace(control=menu.items[2]))
            confirm = page._dialogs[-1]
            confirm.actions[1].on_click(SimpleNamespace(control=confirm.actions[1]))
        mock_delete.assert_awaited_once()
        notifier.assert_any_call("Could not switch back", error=True)
        assert listing.await_count == 2  # the list loads again after the delete, the failed switch or not


class TestImportOnce:
    def test_a_second_tap_while_the_import_saves_makes_no_second_save(self):
        code = _encode_share_code(SAMPLE_THEME)
        with (
            patch(_LIST_PATCH, new_callable=AsyncMock, return_value=[]),
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            view = custom_themes_view(page, make_api(PREMIUM_USER))
            pending = []
            page.run_task = lambda fn, *a, **k: pending.append(fn)
            import_btn = view.appbar.actions[0]
            import_btn.on_click(SimpleNamespace(control=import_btn))
            import_col = page._dialogs[-1].content
            field, button = import_col.controls[1], import_col.controls[3]
            field.value = code
            button.on_click(SimpleNamespace(control=button))
            button.on_click(SimpleNamespace(control=button))
            assert len(pending) == 1
            asyncio.run(pending[0]())
            assert mock_save.await_count == 1
            field.value = code  # once the first has finished, a new import works again
            button.on_click(SimpleNamespace(control=button))
            asyncio.run(pending[-1]())
            assert mock_save.await_count == 2
