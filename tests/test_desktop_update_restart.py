#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:23:53.186158
Revised: 2026/12/13 22:26:02.549738

The restart rules of the desktop updater: a restart asked for while the app is busy waits for the close, the
one rule that picks a build's updater (`update_kind`), the updater started for a run, and the "not installed" marker a
previous replacement left behind.
"""

from unittest.mock import MagicMock

import pytest
from test_desktop_update_controller import _fetch_ok, _run_download, _updater
from tests_support_desktop_update import FakeForge, release

from update import download_job, registration, runtime
from update.controller import Phase
from update.last_install import record_not_installed
from update.removal import RemovalProblem
from update.runtime import UpdateKind
from update.schedule import ServerWatch

pytestmark = pytest.mark.usefixtures("trust_test_key")


def test_a_restart_asked_while_busy_waits_for_the_close(tmp_path, monkeypatch):
    monkeypatch.setattr(download_job, "fetch", _fetch_ok)
    started: list = []
    updater = _updater(tmp_path, busy=lambda: True, install=lambda *a: started.append(a))
    updater.check_now()
    assert _run_download(updater) is None
    assert updater.is_busy() is True
    updater.request_install_on_close()
    snap = updater.snapshot()
    assert snap.phase is Phase.READY
    assert snap.restart_waiting is True
    assert started == []  # nothing starts while the app is open
    updater.on_app_exit()
    assert len(started) == 1


def test_an_idle_app_is_not_busy(tmp_path):
    updater = _updater(tmp_path)
    assert updater.is_busy() is False
    assert updater.snapshot().restart_waiting is False


def test_an_update_that_was_not_installed_is_named_once(tmp_path):
    record_not_installed(tmp_path / "cache" / "updates", "0.28.0", 1)
    assert _updater(tmp_path).snapshot().not_installed == "0.28.0"
    assert _updater(tmp_path).snapshot().not_installed is None


@pytest.mark.parametrize(
    ("platform", "channel", "target", "expected"),
    [
        ("android", "apk", "", UpdateKind.ANDROID),
        ("android", "aab", "", UpdateKind.NONE),
        ("web", "web", "", UpdateKind.NONE),
        ("windows", "source", "windows-x64", UpdateKind.DESKTOP),
        ("linux", "source", "linux-x64", UpdateKind.DESKTOP),
        ("macos", "source", "macos-arm64", UpdateKind.DESKTOP),
        ("windows", "source", "source", UpdateKind.NONE),
        ("windows", "source", "", UpdateKind.NONE),
    ],
)
def test_one_rule_picks_the_updater_of_each_build(platform, channel, target, expected):
    assert runtime.update_kind(platform, channel, target) is expected


def test_no_cache_folder_starts_no_updater(monkeypatch):
    init_desktop = MagicMock()
    init_controller = MagicMock()
    monkeypatch.setattr(runtime, "init_desktop", init_desktop)
    monkeypatch.setattr(runtime.app_update, "init_controller", init_controller)
    api = MagicMock()
    runtime.start_updater(UpdateKind.DESKTOP, api, None)
    runtime.start_updater(UpdateKind.ANDROID, api, None)
    init_desktop.assert_not_called()
    init_controller.assert_not_called()


def test_the_desktop_updater_takes_the_app_busy_state_and_the_server_hook(tmp_path, monkeypatch):
    seen: dict = {}
    updater = _updater(tmp_path)

    def fake_init(cache_dir, current, *, busy):
        seen["busy"] = busy
        return updater

    monkeypatch.setattr(runtime, "init_desktop", fake_init)
    api = MagicMock()
    api.writes_in_flight.return_value = 2
    runtime.start_updater(UpdateKind.DESKTOP, api, str(tmp_path / "cache"))
    assert seen["busy"]() is True
    assert isinstance(api.on_server_version.__self__, ServerWatch)


def test_removing_an_old_copy_that_is_gone_says_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(registration, "other_copy", lambda *a, **k: None)
    updater = _updater(tmp_path, forges=(FakeForge("GitHub", release()),))
    assert updater.remove_old_copy().problem is RemovalProblem.NOT_FOUND
