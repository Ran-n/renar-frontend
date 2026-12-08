#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/16 12:00:00.000000
Revised: 2026/12/08 21:13:56.035407

views/update_actions.py: the Update tap shared by the Profile tile and the
bottom banner.
"""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from app_update import DownloadResult, Snapshot, State
from views import update_actions as actions

REL = {"version": "0.24.1"}


def tap(snap: Snapshot):
    ctl = MagicMock()
    ctl.snapshot.return_value = snap
    page = SimpleNamespace(run_task=MagicMock())
    notify = MagicMock()
    actions.update_tap_handler(page, ctl, notify, lambda s: s)(None)
    return ctl, page, notify


def test_available_tap_starts_download():
    ctl, page, _ = tap(Snapshot(State.AVAILABLE, "0.24.0", REL))
    ctl.start_download.assert_called_once()
    page.run_task.assert_not_called()


def test_ready_tap_installs_without_download():
    apk = Path("renar-0.24.1-arm64-v8a.apk")
    ctl, page, _ = tap(Snapshot(State.READY, "0.24.0", REL, 100, apk))
    ctl.start_download.assert_not_called()
    assert page.run_task.call_args.args[0] is actions.run_install
    assert page.run_task.call_args.args[2] == apk


def _done(result: DownloadResult, apk=None):
    ctl, page, notify = tap(Snapshot(State.AVAILABLE, "0.24.0", REL))
    ctl.snapshot.return_value = Snapshot(State.READY, "0.24.0", REL, 100, apk)
    ctl.start_download.call_args.kwargs["on_done"](result)
    return page, notify


def test_verified_download_goes_to_the_installer():
    page, notify = _done(DownloadResult.OK, Path("x.apk"))
    assert page.run_task.call_args.args[0] is actions.run_install
    notify.assert_not_called()


def test_damaged_download_reports_the_checksum_or_size_mismatch():
    page, notify = _done(DownloadResult.DAMAGED)
    assert (
        notify.call_args.args[0] == "The download didn't match its checksum or size, so it wasn't installed. Try again."
    )
    page.run_task.assert_not_called()


def test_unsigned_download_reports_the_signature_and_differs_from_damaged():
    page, notify = _done(DownloadResult.UNSIGNED)
    assert notify.call_args.args[0] == "The download isn't signed with Renar's release key, so it wasn't installed."
    assert notify.call_args.args[0] != actions.download_failure_text(DownloadResult.DAMAGED, lambda s: s)
    page.run_task.assert_not_called()


def test_timed_out_download_says_how_to_continue():
    _page, notify = _done(DownloadResult.TIMED_OUT)
    assert "30 minutes" in notify.call_args.args[0]


def test_refused_download_addresses_say_why():
    _page, notify = _done(DownloadResult.NOT_HTTPS)
    assert "https" in notify.call_args.args[0]


def test_a_cancelled_download_reports_nothing():
    page, notify = _done(DownloadResult.CANCELLED)
    notify.assert_not_called()
    page.run_task.assert_not_called()


def test_failed_download_reports_it():
    _page, notify = _done(DownloadResult.FAILED)
    assert "Couldn't download the update" in notify.call_args.args[0]


def test_downloading_text_and_state():
    snap = Snapshot(State.DOWNLOADING, "0.24.0", REL, percent=7)
    assert actions.is_downloading(snap)
    assert actions.downloading_text(snap, lambda s: s) == "Downloading… 7%"
    assert not actions.is_downloading(Snapshot(State.READY, "0.24.0", REL))
