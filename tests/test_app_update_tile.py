#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/09 21:52:55.552051
Revised: 2026/12/22 11:35:39.821013

views/profile/app_update_tile.py: the Profile "App version" tile renders
the update controller's state (none / available / downloading / ready).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from app_update import Notice, Snapshot, State
from views.profile import app_update_tile as tile_mod

REL = {"version": "0.23.0"}


def fake_ctl(snap: Snapshot):
    ctl = MagicMock()
    ctl.snapshot.return_value = snap
    return ctl


def build(ctl, channel="source"):
    page = SimpleNamespace(views=[], run_task=MagicMock(), theme_mode=ft.ThemeMode.DARK)
    with (
        patch.object(tile_mod.app_update, "controller", return_value=ctl),
        patch.object(tile_mod, "frontend_version", return_value="0.22.0"),
        patch.object(tile_mod, "build_channel", return_value=channel),
        patch.object(tile_mod, "build_identifier", return_value="1a2b3c4"),
        patch.object(tile_mod, "loading_row", return_value=ft.Row([ft.Text("spinner")])),
    ):
        tile = tile_mod.app_version_tile(page, {}, MagicMock(), lambda s: s)
    return tile, page


def test_tile_unchanged_without_controller():
    tile, _ = build(None)
    assert tile.subtitle.value == "0.22.0 · build 1a2b3c4 · Built from source"
    assert tile.trailing is None


def test_tile_unchanged_without_update():
    tile, _ = build(fake_ctl(Snapshot(State.IDLE, "0.22.0")))
    assert tile.subtitle.value == "0.22.0 · build 1a2b3c4 · Built from source"
    assert tile.trailing is None


@pytest.mark.parametrize(
    ("channel", "label"),
    [("apk", "Sideloaded APK"), ("aab", "Google Play"), ("source", "Built from source")],
)
def test_subtitle_shows_the_version_and_the_build(channel, label):
    tile, _ = build(None, channel=channel)
    assert tile.subtitle.value == f"0.22.0 · build 1a2b3c4 · {label}"


def test_the_build_label_stays_out_of_the_update_offer():
    tile, _ = build(fake_ctl(Snapshot(State.AVAILABLE, "0.22.0", REL)), channel="aab")
    assert tile.subtitle.value == "0.22.0 · 0.23.0 available"


def test_available_shows_subtitle_and_enabled_update_button():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.22.0", REL))
    tile, _ = build(ctl)
    assert tile.subtitle.value == "0.22.0 · 0.23.0 available"
    assert isinstance(tile.trailing, ft.FilledButton)
    assert tile.trailing.content == "Update" and not tile.trailing.disabled
    tile.trailing.on_click(None)
    ctl.start_download.assert_called_once()


def test_a_notice_replaces_the_offer_and_its_button():
    tile, _ = build(fake_ctl(Snapshot(State.IDLE, "0.22.0", notice=Notice.RELEASE_TOO_LARGE)))
    assert tile.subtitle.value == (
        "0.22.0 · build 1a2b3c4 · Built from source\n"
        "A newer version is larger than 200 MB, so Renar can't download it here."
    )
    assert tile.trailing is None


def test_downloading_shows_spinner_and_percent():
    tile, _ = build(fake_ctl(Snapshot(State.DOWNLOADING, "0.22.0", REL, percent=42)))
    assert tile.subtitle.value == "Downloading… 42%"
    assert not isinstance(tile.trailing, ft.FilledButton)


def test_ready_update_button_installs_without_redownload(tmp_path):
    apk = tmp_path / "renar-0.23.0-arm64-v8a.apk"
    ctl = fake_ctl(Snapshot(State.READY, "0.22.0", REL, 100, apk))
    tile, page = build(ctl)
    tile.trailing.on_click(None)
    ctl.start_download.assert_not_called()
    assert page.run_task.call_args.args[0] is tile_mod.run_install


def test_ready_says_how_to_get_past_play_protect(tmp_path):
    ctl = fake_ctl(Snapshot(State.READY, "0.22.0", REL, 100, tmp_path / "renar.apk"))
    tile, _ = build(ctl)
    assert tile.subtitle.value == "Checked and ready. If Play Protect blocks it, tap More details, then Install anyway."
    assert isinstance(tile.trailing, ft.FilledButton)


def test_listener_unsubscribes_once_profile_is_left():
    ctl = fake_ctl(Snapshot(State.AVAILABLE, "0.22.0", REL))
    page = SimpleNamespace(views=[], run_task=MagicMock(), theme_mode=ft.ThemeMode.DARK)
    view_ref = {"view": object()}  # not in page.views → left
    with (
        patch.object(tile_mod.app_update, "controller", return_value=ctl),
        patch.object(tile_mod, "frontend_version", return_value="0.22.0"),
    ):
        tile_mod.app_version_tile(page, view_ref, MagicMock(), lambda s: s)
    listener = ctl.subscribe.call_args.args[0]
    listener(Snapshot(State.DOWNLOADING, "0.22.0", REL, percent=10))
    ctl.unsubscribe.assert_called_once_with(listener)


def _install(raw):
    notify = MagicMock()
    installer = MagicMock()

    async def install(path):
        return raw

    installer.install = install
    import asyncio

    with patch.dict("sys.modules", {"flet_apk_installer": SimpleNamespace(ApkInstaller=lambda: installer)}):
        asyncio.run(tile_mod.run_install(None, "/x.apk", notify, lambda s: s))
    return notify


def test_install_needs_permission_explains_next_step():
    notify = _install("needs_permission")
    notify.assert_called_once_with("Allow Renar to install updates, then tap Update again.")


def test_install_error_is_reported():
    notify = _install("error:boom")
    notify.assert_called_once_with("Couldn't start the installer.", error=True)


def test_install_started_is_silent():
    assert not _install("started").called


def test_the_tile_is_titled_with_the_app_name():
    tile, _ = build(None)
    assert tile.title.value == "Renar"


def test_a_failed_check_with_no_release_says_so():
    tile, _ = build(fake_ctl(Snapshot(State.IDLE, "0.22.0", notice=Notice.CHECK_FAILED)))
    assert tile.subtitle.value == (
        "0.22.0 · build 1a2b3c4 · Built from source\nCouldn't check for updates. Try again later."
    )
    assert tile.trailing is None


def test_a_failed_check_keeps_a_known_offer_and_its_button():
    tile, _ = build(fake_ctl(Snapshot(State.AVAILABLE, "0.22.0", REL, notice=Notice.CHECK_FAILED)))
    assert tile.subtitle.value == "0.22.0 · 0.23.0 available"
    assert isinstance(tile.trailing, ft.FilledButton)
