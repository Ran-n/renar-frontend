#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/16 12:00:00.000000
Revised: 2026/12/22 11:35:39.793537

views/update_banner.py: the bottom update banner stays until its ✕ is
tapped, downloads in place and shows the download progress.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from app_update import Snapshot, State
from views import update_banner as banner_mod

REL = {"version": "0.24.1"}


def fake_ctl(snap: Snapshot | None):
    ctl = MagicMock()
    ctl.snapshot.return_value = snap
    return ctl


def show(ctl, on_dismiss=None):
    page = SimpleNamespace(overlay=[], update=MagicMock(), run_task=MagicMock(), theme_mode=ft.ThemeMode.DARK)
    with (
        patch.object(banner_mod.app_update, "controller", return_value=ctl),
        patch.object(banner_mod, "surface_colors", return_value=("#222222", "#eeeeee")),
        patch.object(banner_mod, "loading_row", return_value=ft.Row([ft.Text("spinner")])),
    ):
        banner = banner_mod.show_update_banner(page, MagicMock(), lambda s: s, on_dismiss or MagicMock())
    return banner, page


def parts(banner):
    text, action, close = banner.content.controls
    title, status = text.controls
    return title, status, action, close


def listener_of(ctl):
    return ctl.subscribe.call_args.args[0]


def test_no_banner_without_controller():
    banner, page = show(None)
    assert banner is None and page.overlay == []


def test_no_banner_without_newer_release():
    banner, page = show(fake_ctl(Snapshot(State.IDLE, "0.24.0")))
    assert banner is None and page.overlay == []


def test_available_banner_sits_at_the_bottom_with_update_button():
    banner, page = show(fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL)))
    title, status, action, close = parts(banner)
    assert page.overlay == [banner]
    assert banner.bottom == banner_mod.BOTTOM_OFFSET and banner.left == banner.right == banner_mod.SIDE_MARGIN
    assert title.value == "Renar 0.24.1 is available"
    assert not status.visible
    assert isinstance(action.content, ft.FilledButton) and action.content.content == "Update"
    assert close.icon == ft.Icons.CLOSE


def test_update_tap_starts_download_and_banner_stays():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL))
    banner, page = show(ctl)
    parts(banner)[2].content.on_click(None)
    ctl.start_download.assert_called_once()
    assert page.overlay == [banner]


def test_progress_is_shown_while_downloading():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL))
    banner, _page = show(ctl)
    banner.update = MagicMock()
    with patch.object(banner_mod, "loading_row", return_value=ft.Row([ft.Text("spinner")])):
        listener_of(ctl)(Snapshot(State.DOWNLOADING, "0.24.0", REL, percent=42))
    _title, status, action, _close = parts(banner)
    assert status.visible and status.value == "Downloading… 42%"
    assert not isinstance(action.content, ft.FilledButton)
    banner.update.assert_called_once()


def test_ready_shows_update_button_again_to_retry_the_installer():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL))
    banner, _page = show(ctl)
    banner.update = MagicMock()
    listener_of(ctl)(Snapshot(State.READY, "0.24.0", REL, 100))
    _title, _status, action, _close = parts(banner)
    assert isinstance(action.content, ft.FilledButton)


def test_ready_says_how_to_get_past_play_protect():
    """A real phone's Play Protect blocked a verified update as "Harmful app" (TODO 88)."""
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL))
    banner, _page = show(ctl)
    banner.update = MagicMock()
    listener_of(ctl)(Snapshot(State.READY, "0.24.0", REL, 100))
    _title, status, _action, _close = parts(banner)
    assert status.visible
    assert status.value == "Checked and ready. If Play Protect blocks it, tap More details, then Install anyway."


def test_close_removes_banner_and_remembers_the_version():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL))
    on_dismiss = MagicMock()
    banner, page = show(ctl, on_dismiss)
    listener = listener_of(ctl)
    parts(banner)[3].on_click(None)
    assert page.overlay == []
    ctl.unsubscribe.assert_called_once_with(listener)
    on_dismiss.assert_called_once_with("0.24.1")


def test_banner_goes_away_when_the_release_disappears():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.24.0", REL))
    banner, page = show(ctl)
    listener_of(ctl)(Snapshot(State.IDLE, "0.24.0"))
    assert page.overlay == []
