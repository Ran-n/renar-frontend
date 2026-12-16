#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:22:13.275039
Revised: 2026/12/14 01:08:18.580766

Tests for views/ui.py: ended sessions, double taps, labels of icon controls.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

import branding
from api_client import ApiError, StaleSessionError
from i18n import tr
from views import ui


class FakePage:
    def __init__(self, lang: str = "en"):
        self._renar_lang = lang
        self.theme_mode = ft.ThemeMode.LIGHT
        self.threads: list = []
        self.run_thread = self.threads.append
        self.run_task = MagicMock()
        self.update = MagicMock()
        self.show_dialog = MagicMock()
        self.views: list = []


class TestAnswersOfAnEndedSession:
    def test_they_are_dropped_without_ending_the_new_one(self):
        page, api = FakePage(), MagicMock()
        assert ui.handle_401(page, api, StaleSessionError()) is True
        api.logout.assert_not_called()
        page.run_task.assert_not_called()

    def test_an_action_shows_nothing(self):
        page, on_error, on_success = FakePage(), MagicMock(), MagicMock()

        def action():
            raise StaleSessionError

        ui.run_action(page, MagicMock(), action, on_error=on_error, unreachable_msg="x", on_success=on_success)
        page.threads[0]()
        on_error.assert_not_called()
        on_success.assert_not_called()


class TestDoubleTap:
    def _tap(self, page, action, button):
        with patch.object(ui, "update_with_row"):
            ui.run_action(page, MagicMock(), action, on_error=MagicMock(), unreachable_msg="x", busy_control=button)

    def _finish(self, page):
        with patch.object(ui, "update_with_row"):
            page.threads.pop(0)()

    def test_the_second_tap_is_dropped_before_the_first_one_even_starts(self):
        # it was only guarded once the worker ran: two reviews were posted
        page, button, action = FakePage(), ft.IconButton(), MagicMock()
        self._tap(page, action, button)
        self._tap(page, action, button)
        assert len(page.threads) == 1
        self._finish(page)
        action.assert_called_once_with()

    @pytest.mark.parametrize("error", [None, ApiError(500, "no"), OSError("down")])
    def test_the_button_works_again_afterwards(self, error):
        page, button = FakePage(), ft.IconButton()
        self._tap(page, MagicMock(side_effect=error), button)
        self._finish(page)
        self._tap(page, MagicMock(), button)
        assert len(page.threads) == 1

    def test_it_can_be_tried_again_from_the_error_callback(self):
        page, button, retry = FakePage(), ft.IconButton(), MagicMock()
        with patch.object(ui, "update_with_row"):
            ui.run_action(
                page,
                MagicMock(),
                MagicMock(side_effect=ApiError(500, "no")),
                on_error=lambda msg: self._tap(page, retry, button),
                unreachable_msg="x",
                busy_control=button,
            )
        self._finish(page)
        self._finish(page)
        retry.assert_called_once_with()

    def test_a_button_its_caller_disabled_first_still_runs(self):
        page, button = FakePage(), ft.IconButton(disabled=True)
        self._tap(page, MagicMock(), button)
        assert len(page.threads) == 1


class TestExpiredSessionInThePicker:
    def test_the_premium_check_signs_out(self):
        page, api = FakePage(), MagicMock()
        api.me.side_effect = ApiError(401, "expired")
        notify = MagicMock()
        with patch.object(ui, "make_notifier", return_value=notify):
            _open_picker(page, api)
            page.threads[0]()
        api.logout.assert_called_once_with()
        notify.assert_not_called()

    def test_loading_the_choices_signs_out(self):
        page, api = FakePage(), MagicMock()
        api.me.return_value = {"is_premium": True}
        expired = MagicMock(side_effect=ApiError(401, "expired"))
        _open_picker(page, api, alternates=expired)
        page.threads.pop(0)()
        page.threads.pop(0)()
        expired.assert_called_once_with()
        api.logout.assert_called_once_with()


def _open_picker(page, api, **given):
    texts = ("locked_title", "locked_text", "dialog_title", "success_text")
    required = {name: name for name in texts}
    required |= {"preview_width": 10, "preview_height": 10, "alternates": None}
    required |= {"apply_alternate": MagicMock(), "on_changed": MagicMock()}
    ui.open_alternate_image_picker(page, api, **(required | given))


class TestLabels:
    """Controls that are only an icon or a color need a name of their own."""

    @pytest.mark.parametrize("lang", ["en", "gl"])
    def test_back_button(self, lang):
        page = FakePage(lang)
        assert ui.back_button(page, "/home").tooltip == tr(page)("Back")

    def test_a_color_is_named_by_its_code(self):
        assert ui.color_swatch("#ff0000", False, lambda c: None).tooltip == "#ff0000"

    def test_the_clear_slot_of_a_picker_is_named(self):
        page = FakePage("gl")
        row = ui.synced_color_swatch_row(page, ["#ff0000"], None, lambda c: None)
        assert [c.tooltip for c in row.controls[:2]] == [tr(page)("Default"), "#ff0000"]

    def test_without_a_clear_slot_the_first_color_keeps_its_name(self):
        row = ui.synced_color_swatch_row(FakePage(), ["#ff0000"], None, lambda c: None, allow_clear=False)
        assert row.controls[0].tooltip == "#ff0000"


class TestHomeButton:
    def test_only_the_shown_looks_frames_are_loaded(self):
        loaded = []
        with patch.object(branding, "_frames", side_effect=lambda name: loaded.append(name) or [("src", 1)]):
            ui.home_button(SimpleNamespace(theme_mode=ft.ThemeMode.DARK, navigate=MagicMock()))
        assert loaded == ["DRAW_LOGO_FRAMES"]

    def test_the_mark_takes_the_look_of_the_page(self):
        page = SimpleNamespace(theme_mode=ft.ThemeMode.LIGHT, navigate=MagicMock())
        with (
            patch.object(branding, "_frames", return_value=[("src", 1)]),
            patch.object(branding, "LOGO_B64", "dark-img"),
            patch.object(branding, "LOGO_LIGHT_B64", "light-img"),
        ):
            mark = ui.home_button(page).content
        assert mark._look is branding.Look.LIGHT
        assert mark.content.content.src == "light-img"

    def test_a_switch_to_the_look_it_already_shows_leaves_the_mark_alone(self):
        page = SimpleNamespace(theme_mode=ft.ThemeMode.LIGHT, navigate=MagicMock())
        with (
            patch.object(branding, "_frames", return_value=[("src", 1)]),
            patch.object(branding, "LOGO_B64", "dark-img"),
            patch.object(branding, "LOGO_LIGHT_B64", "light-img"),
        ):
            mark = ui.home_button(page).content
        with patch.object(mark, "set_look") as set_look:
            mark.look_changed(branding.Look.LIGHT)
        set_look.assert_not_called()


class TestOverlayAfterASignOut:
    def test_a_restore_that_signs_out_releases_the_overlay(self):
        page, api = FakePage(), MagicMock()
        api.me.return_value = {"is_premium": True}
        restore = MagicMock(side_effect=ApiError(401, "expired"))
        _open_picker(page, api, clear_custom=restore, restore_label="Restore")
        page.threads.pop(0)()
        dialog = page.show_dialog.call_args.args[0]
        overlay = dialog.content.controls[1]
        restore_button = dialog.content.controls[0].controls[0].controls[0]
        restore_button.on_click(None)
        assert overlay.visible is True
        page.threads.pop(0)()
        assert overlay.visible is False
        restore.assert_called_once_with()
        api.logout.assert_called_once_with()
