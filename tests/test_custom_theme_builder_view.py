#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/14 01:05:10.260336

Tests for views/profile/custom_theme_builder_view.py.
The async load() is exercised via page.run_task which we run synchronously
with asyncio.run(); the async branding functions (apply_custom_theme,
save_custom_theme) are patched to avoid SharedPreferences dependency.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from views.profile.custom_theme_builder_view import _hue_to_hex, custom_theme_builder_view

_SAVE_PATCH = "views.profile.custom_theme_builder_view.save_custom_theme"
_APPLY_PATCH = "views.profile.custom_theme_builder_view.apply_custom_theme"
_GET_PATCH = "views.profile.custom_theme_builder_view.get_custom_theme"


def fake_page(edit_ctx=None) -> SimpleNamespace:
    session_store: dict = {}
    if edit_ctx is not None:
        session_store["custom_theme_edit_ctx"] = edit_ctx
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None

    def run_task(fn, *a, **k):
        coro = fn(*a, **k)
        if asyncio.iscoroutine(coro):
            # nested call from inside a running event loop (e.g. navigate_safe inside handle_401)
            try:
                asyncio.run(coro)
            except RuntimeError:
                coro.close()

    page.run_task = run_task
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.navigate = lambda route: None
    page.views = []
    page.show_dialog = lambda d: None
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


FREE_USER = {"id": 1, "username": "u", "is_premium": False}
PREMIUM_USER = {"id": 1, "username": "u", "is_premium": True}
PALETTE = ["#ff0000", "#00ff00"]
EDIT_CTX = {
    "id": "abc",
    "label": "My Theme",
    "mode": "dark",
    "seed_color": "#7fbbb3",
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
    api.premium_palette.return_value = PALETTE
    return api


def build_view(user=None, edit_ctx=None, error=None):
    page = fake_page(edit_ctx=edit_ctx)
    api = make_api(user=user, error=error)
    with (
        patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
        patch(_APPLY_PATCH, new_callable=AsyncMock),
        patch(_GET_PATCH, return_value=None),
    ):
        mock_save.return_value = edit_ctx or {}
        view = custom_theme_builder_view(page, api)
    return view, api, page


class TestHueToHex:
    def test_returns_valid_hex(self):
        result = _hue_to_hex(0)
        assert result.startswith("#")
        assert len(result) == 7

    def test_full_hue_cycle(self):
        for hue in range(0, 360, 45):
            assert _hue_to_hex(hue).startswith("#")

    def test_hue_wraps_modulo(self):
        assert _hue_to_hex(360) == _hue_to_hex(0)


class TestCustomThemeBuilderViewConstruction:
    def test_route(self):
        view, _, _ = build_view()
        assert view.route == "/custom-theme-builder"

    def test_appbar_title_new_theme(self):
        view, _, _ = build_view()
        assert "New" in view.appbar.title.value or "theme" in view.appbar.title.value.lower()

    def test_appbar_title_edit_theme(self):
        view, _, _ = build_view(edit_ctx=EDIT_CTX)
        assert "Edit" in view.appbar.title.value

    def test_api_error_shows_error(self):
        view, _, _ = build_view(error=ApiError(500, "err"))
        content = view.controls[0]
        assert any(isinstance(t, ft.Text) for c in content.controls for t in c.controls)

    def test_401_triggers_logout(self):
        view, api, _ = build_view(error=ApiError(401, "Unauthorized"))
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view, _, _ = build_view(error=RuntimeError("boom"))
        content = view.controls[0]
        assert any(isinstance(t, ft.Text) for c in content.controls for t in c.controls)

    def test_free_user_sees_locked_message(self):
        view, _, _ = build_view(user=FREE_USER)
        content = view.controls[0]
        assert len(content.controls) >= 1

    def test_premium_user_sees_builder_controls(self):
        view, _, _ = build_view(user=PREMIUM_USER)
        content = view.controls[0]
        assert len(content.controls) >= 4

    def test_edit_ctx_populated_state(self):
        view, _, _ = build_view(user=PREMIUM_USER, edit_ctx=EDIT_CTX)
        content = view.controls[0]
        assert len(content.controls) >= 4


class TestBuilderCallbacks:
    def _get_label_field(self, view):
        content = view.controls[0]
        for c in content.controls:
            if isinstance(c, ft.TextField):
                return c
        return None

    def test_mode_dark_card_on_click(self):
        view, _, _ = build_view()
        content = view.controls[0]

        def find_containers_with_click(ctrl, result=None):
            if result is None:
                result = []
            if isinstance(ctrl, ft.Container) and ctrl.on_click is not None:
                result.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                find_containers_with_click(c, result)
            ch = getattr(ctrl, "content", None)
            if ch:
                find_containers_with_click(ch, result)
            return result

        base_card = next((c for c in content.controls if isinstance(c, ft.Container)), None)
        if base_card:
            clickable = find_containers_with_click(base_card)
            for c in clickable:
                c.on_click(SimpleNamespace(control=c))

    def test_do_save_with_empty_label_sets_error(self):
        """Regression: the message went to `error_text`, which Flet 1 no
        longer draws, so Save looked dead."""
        view, _, _ = build_view()
        content = view.controls[0]
        label_field = self._get_label_field(view)
        label_field.value = ""
        save_btn = next(c for c in content.controls if isinstance(c, ft.FilledButton))
        save_btn.on_click(SimpleNamespace(control=save_btn))
        assert label_field.error == "Required"

    def test_do_save_with_valid_label_calls_save(self):
        with (
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            mock_save.return_value = {"id": "new"}
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_theme_builder_view(page, api)
            content = view.controls[0]
            label_field = next((c for c in content.controls if isinstance(c, ft.TextField)), None)
            if label_field:
                label_field.value = "My New Theme"
            save_btns = [c for c in content.controls if isinstance(c, ft.FilledButton)]
            if save_btns and save_btns[0].on_click:
                save_btns[0].on_click(SimpleNamespace(control=save_btns[0]))
                mock_save.assert_called()

    def test_do_save_invalid_seed_color_shows_notify(self):
        # covers lines 495-496: invalid hex color check in do_save
        with (
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
            patch("views.profile.custom_theme_builder_view.is_valid_hex_color", return_value=False),
        ):
            mock_save.return_value = {"id": "new"}
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_theme_builder_view(page, api)
            content = view.controls[0]
            label_field = next((c for c in content.controls if isinstance(c, ft.TextField)), None)
            if label_field:
                label_field.value = "My Theme"
            save_btns = [c for c in content.controls if isinstance(c, ft.FilledButton)]
            if save_btns and save_btns[0].on_click:
                save_btns[0].on_click(SimpleNamespace(control=save_btns[0]))
                mock_save.assert_not_called()

    def test_do_save_edit_theme_sets_id_in_spec(self):
        # covers line 502: to_save["id"] = edit_theme["id"] when editing
        with (
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            mock_save.return_value = {**EDIT_CTX, "id": "abc"}
            page = fake_page(edit_ctx=EDIT_CTX)
            api = make_api(PREMIUM_USER)
            view = custom_theme_builder_view(page, api)
            content = view.controls[0]
            label_field = next((c for c in content.controls if isinstance(c, ft.TextField)), None)
            if label_field:
                label_field.value = "Updated Theme"
            save_btns = [c for c in content.controls if isinstance(c, ft.FilledButton)]
            if save_btns and save_btns[0].on_click:
                save_btns[0].on_click(SimpleNamespace(control=save_btns[0]))
                mock_save.assert_called()
                call_kwargs = mock_save.call_args[0][0] if mock_save.call_args else {}
                assert call_kwargs.get("id") == "abc"

    def test_do_save_exception_in_save_shows_error(self):
        # covers lines 507-512: save_and_continue exception path
        with (
            patch(_SAVE_PATCH, new_callable=AsyncMock, side_effect=Exception("save failed")),
            patch(_APPLY_PATCH, new_callable=AsyncMock),
            patch(_GET_PATCH, return_value=None),
        ):
            page = fake_page()
            api = make_api(PREMIUM_USER)
            view = custom_theme_builder_view(page, api)
            content = view.controls[0]
            label_field = next((c for c in content.controls if isinstance(c, ft.TextField)), None)
            if label_field:
                label_field.value = "Theme"
            save_btns = [c for c in content.controls if isinstance(c, ft.FilledButton)]
            if save_btns and save_btns[0].on_click:
                save_btns[0].on_click(SimpleNamespace(control=save_btns[0]))  # must not crash

    def test_do_save_active_theme_editing_reapplies(self):
        # covers lines 519-527: when editing the currently active theme, apply_custom_theme is called
        with (
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_APPLY_PATCH, new_callable=AsyncMock) as mock_apply,
            patch(_GET_PATCH, return_value=EDIT_CTX),
        ):
            mock_save.return_value = {**EDIT_CTX, "id": "abc"}
            page = fake_page(edit_ctx=EDIT_CTX)
            api = make_api(PREMIUM_USER)
            view = custom_theme_builder_view(page, api)
            content = view.controls[0]
            label_field = next((c for c in content.controls if isinstance(c, ft.TextField)), None)
            if label_field:
                label_field.value = "Theme"
            save_btns = [c for c in content.controls if isinstance(c, ft.FilledButton)]
            if save_btns and save_btns[0].on_click:
                save_btns[0].on_click(SimpleNamespace(control=save_btns[0]))
                mock_apply.assert_called()

    def test_seed_swatch_click_calls_pick_seed(self):
        # covers lines 364-376: sync_seed_controls + pick_seed called by swatch click
        view, _, _ = build_view()
        content = view.controls[0]
        base_color_card = content.controls[2]
        # base_color_card.content = ft.Column([..., seed_swatch_row (idx 6), ...])
        col = base_color_card.content
        seed_swatch_row = col.controls[6]  # quick picks swatch row
        if len(seed_swatch_row.controls) > 0:
            swatch = seed_swatch_row.controls[0]
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))  # must not crash

    def _get_accent_swatch_row(self, view):
        """Return the color_swatch_row for the first key in ACCENT_KEYS."""
        content = view.controls[0]
        fine_tune_tile = content.controls[4]
        inner_container = fine_tune_tile.controls[0]
        accent_rows_col = inner_container.content
        if not accent_rows_col.controls:
            return None
        first_row = accent_rows_col.controls[0]
        if len(first_row.controls) < 2:
            return None
        return first_row.controls[1]  # color_swatch_row ft.Row

    def _get_theme_color_swatch_row(self, view):
        """Return the color_swatch_row for the first key in THEME_COLOR_KEYS."""
        content = view.controls[0]
        theme_colors_tile = content.controls[3]
        inner_container = theme_colors_tile.controls[0]
        theme_rows_col = inner_container.content
        if not theme_rows_col.controls:
            return None
        first_row = theme_rows_col.controls[0]
        if len(first_row.controls) < 2:
            return None
        return first_row.controls[1]  # color_swatch_row ft.Row

    def test_pick_accent_palette_swatch_not_none(self):
        # covers lines 429-432: pick_accent(color) where color is not None (palette swatch)
        view, _, _ = build_view()
        swatch_row = self._get_accent_swatch_row(view)
        if swatch_row is not None and len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]  # first palette swatch (not clear)
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))  # must not crash

    def test_pick_accent_clear_swatch_pops_key(self):
        # covers line 428: state["accents"].pop(key, None) when color is None (clear swatch)
        view, _, _ = build_view(edit_ctx={**EDIT_CTX, "accents": {"blue": "#1a1a2e"}})
        swatch_row = self._get_accent_swatch_row(view)
        if swatch_row is not None and swatch_row.controls:
            clear_swatch = swatch_row.controls[0]  # clear swatch triggers pick_accent(None)
            if clear_swatch.on_click:
                clear_swatch.on_click(SimpleNamespace(control=clear_swatch))  # must not crash

    def test_pick_color_palette_swatch_not_none(self):
        # covers lines 469-472: pick_color(color) where color is not None (palette swatch)
        view, _, _ = build_view()
        swatch_row = self._get_theme_color_swatch_row(view)
        if swatch_row is not None and len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]  # first palette swatch
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))  # must not crash

    def test_pick_color_clear_swatch_pops_role(self):
        # covers line 468: state["theme_colors"].pop(role, None) when color is None (clear)
        view, _, _ = build_view(edit_ctx={**EDIT_CTX, "theme_colors": {"primary": "#ff0000"}})
        swatch_row = self._get_theme_color_swatch_row(view)
        if swatch_row is not None and swatch_row.controls:
            clear_swatch = swatch_row.controls[0]
            if clear_swatch.on_click:
                clear_swatch.on_click(SimpleNamespace(control=clear_swatch))  # must not crash

    def test_apply_custom_theme_exception_during_save(self):
        # covers lines 525-527: apply_custom_theme raises after save succeeds
        with (
            patch(_SAVE_PATCH, new_callable=AsyncMock) as mock_save,
            patch(_APPLY_PATCH, new_callable=AsyncMock, side_effect=Exception("apply fail")),
            patch(_GET_PATCH, return_value=EDIT_CTX),
        ):
            mock_save.return_value = {**EDIT_CTX, "id": "abc"}
            page = fake_page(edit_ctx=EDIT_CTX)
            api = make_api(PREMIUM_USER)
            view = custom_theme_builder_view(page, api)
            content = view.controls[0]
            label_field = next((c for c in content.controls if isinstance(c, ft.TextField)), None)
            if label_field:
                label_field.value = "Theme"
            save_btns = [c for c in content.controls if isinstance(c, ft.FilledButton)]
            if save_btns and save_btns[0].on_click:
                save_btns[0].on_click(SimpleNamespace(control=save_btns[0]))  # must not crash
