#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:50:15.937681
Revised: 2026/12/13 23:13:45.510093

The desktop updater's failure paths at the views and the start-up: a cancelled download shows no
failure message; the banner is on the page before it listens to the updater; a failing updater start is logged and does
not stop start-up; and on macOS the folder a replacement swaps is the `.app` bundle around the exe.
"""

import logging
from pathlib import Path
from types import SimpleNamespace

import flet as ft

from update import runtime
from update.controller import Phase, Snapshot
from update.download import Reason
from update.runtime import UpdateKind
from update.store import Choices
from views import update_desktop as ud
from views import update_desktop_banner as udb


class _Page:
    """The few page members the banner touches, with no Flet session behind them."""

    def __init__(self):
        self.web = False
        self.platform = ft.PagePlatform.WINDOWS
        self.overlay: list = []

    def update(self):
        return None


def _captured_download_handler(failure=None):
    """The download tap handler, the updater it asks, and the on_done callback the handler passes to it."""
    captured: list = []
    updater = SimpleNamespace(
        start_download=lambda on_done: captured.append(on_done) or True,
        snapshot=lambda: SimpleNamespace(failure=failure),
    )
    notes: list = []
    ui = ud.Ui(SimpleNamespace(), lambda text, **kw: notes.append((text, kw)), lambda text: text)
    return ud._download_handler(ui, updater), captured, notes


# a cancelled download is the user's own choice: no failure message


def test_a_cancelled_download_shows_no_failure_message():
    start, captured, notes = _captured_download_handler()
    start()
    captured[0](Reason.CANCELLED)
    assert notes == []


def test_a_failed_download_still_shows_its_message():
    start, captured, notes = _captured_download_handler()
    start()
    captured[0](Reason.FAILED)
    assert len(notes) == 1 and notes[0][1] == {"error": True}


# the banner is on the page before it listens to the updater


class _SnapshotDuringSubscribe:
    """An updater that reports a change at once when subscribed, the way a check landing in between would."""

    def __init__(self, snap: Snapshot):
        self._snap = snap
        self.listeners: list = []
        self.skipped: list = []

    def snapshot(self) -> Snapshot:
        return self._snap

    def subscribe(self, listener) -> None:
        self.listeners.append(listener)
        listener(self._snap)

    def unsubscribe(self, listener) -> None:
        if listener in self.listeners:
            self.listeners.remove(listener)

    # the banner's handlers read these two when they are made, so the fake has them as the controller does
    def skip(self, version: str) -> None:
        self.skipped.append(version)

    def stop_skipping(self) -> None:
        self.skipped.clear()


def test_a_change_during_the_banner_start_keeps_the_banner_listening(monkeypatch):
    page = _Page()

    def update_on_page(control):  # Flet refuses an update of a control that is not on the page
        if control not in page.overlay:
            raise RuntimeError("Control must be added to the page first")

    monkeypatch.setattr(ft.Container, "update", update_on_page)
    monkeypatch.setattr(udb, "surface_colors", lambda _page: ("#ffffff", "#000000"))
    notice = Snapshot(
        Phase.IDLE, "0.27.5", None, None, 0, None, Choices(True, None), None, "0.27.5", not_installed="0.28.0"
    )
    updater = _SnapshotDuringSubscribe(notice)
    banner = udb.show_desktop_banner(ud.Ui(page, lambda *a, **k: None, lambda text: text), updater)
    assert banner in page.overlay
    assert len(updater.listeners) == 1


# a failing updater start does not stop start-up


def test_a_failing_updater_start_is_logged_and_start_up_goes_on(monkeypatch, caplog):
    import main as app_main  # the start-up module, imported for its guard around the updater's start

    def broken(*_args):
        raise RuntimeError("the updater cannot start")

    monkeypatch.setattr(app_main, "start_updater", broken)
    with caplog.at_level(logging.ERROR):
        app_main._start_updater_quietly(UpdateKind.DESKTOP, None, "cache")
    failed = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert len(failed) == 1 and failed[0].exc_info is not None


# on macOS the folder a replacement swaps is the .app bundle


def test_a_macos_exe_swaps_its_app_bundle_not_its_contents_folder():
    exe = Path("/Applications/Renar.app/Contents/MacOS/renar-frontend")
    assert runtime.install_dir_of(exe, "darwin") == Path("/Applications/Renar.app")


def test_other_systems_swap_the_folder_holding_the_exe():
    assert runtime.install_dir_of(Path("/opt/renar/renar-frontend"), "linux") == Path("/opt/renar")
    assert runtime.install_dir_of(Path("C:/Apps/Renar/renar.exe"), "win32") == Path("C:/Apps/Renar")


def test_a_macos_exe_without_a_bundle_uses_its_folder_and_logs_it(caplog):
    exe = Path("/usr/local/bin/renar-frontend")
    with caplog.at_level(logging.WARNING):
        assert runtime.install_dir_of(exe, "darwin") == Path("/usr/local/bin")
    assert any("no .app bundle" in record.getMessage() for record in caplog.records)
