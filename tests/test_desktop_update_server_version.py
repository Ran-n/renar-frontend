#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 11:23:52.729298
Revised: 2026/12/13 22:26:02.784243

The "newer server" trigger: every `server_info()` answer reports its version to `on_server_version`, and
`ServerWatch` starts a desktop update check at once when a backend version newer than the newest one seen before
arrives. That newest version is saved in the choices file, so an upgrade while the app was closed still triggers a
check. The very first answer ever only sets the baseline.
"""

import threading
from unittest.mock import MagicMock

import pytest
from test_desktop_update_controller import _updater
from tests_support_desktop_update import FakeForge, release

from api_client import ApiClient
from update.schedule import ServerWatch
from update.store import CHOICES_FILENAME, Choices, ChoiceStore

pytestmark = pytest.mark.usefixtures("trust_test_key")


class CountingUpdater:
    """An in-memory stand-in: counts `check_now` calls (each sets `done`) and keeps the server version."""

    def __init__(self, seen: str | None = None):
        self.checks = 0
        self.done = threading.Event()
        self._seen = seen

    def server_seen(self) -> str | None:
        return self._seen

    def remember_server(self, version: str) -> None:
        self._seen = version

    def check_now(self):
        self.checks += 1
        self.done.set()


def test_the_very_first_server_version_only_sets_the_baseline():
    updater = CountingUpdater()
    ServerWatch(updater).note("0.28.2")
    assert updater.server_seen() == "0.28.2"
    assert updater.done.wait(0.2) is False
    assert updater.checks == 0


def test_a_newer_server_version_starts_one_check_at_once():
    updater = CountingUpdater(seen="0.28.2")
    ServerWatch(updater).note("0.29.0")
    assert updater.done.wait(5)
    assert updater.checks == 1
    assert updater.server_seen() == "0.29.0"


def test_the_same_or_an_older_version_starts_nothing():
    updater = CountingUpdater(seen="0.28.2")
    watch = ServerWatch(updater)
    watch.note("0.28.2")
    watch.note("0.27.0")
    assert updater.done.wait(0.2) is False
    assert updater.checks == 0
    assert updater.server_seen() == "0.28.2"


def test_an_upgrade_made_while_the_app_was_closed_starts_a_check_on_the_next_run(tmp_path, monkeypatch):
    store_path = tmp_path / "cache" / "updates" / CHOICES_FILENAME
    first_run = _updater(tmp_path, store=ChoiceStore(store_path))
    ServerWatch(first_run).note("0.28.2")  # the baseline, saved in the choices file
    assert ChoiceStore(store_path).load() == Choices(server="0.28.2")

    next_run = _updater(tmp_path, store=ChoiceStore(store_path), forges=(FakeForge("GitHub", release()),))
    checked = threading.Event()
    monkeypatch.setattr(next_run, "check_now", checked.set)
    ServerWatch(next_run).note("0.29.0")
    assert checked.wait(5)
    assert ChoiceStore(store_path).load().server == "0.29.0"


def test_the_server_info_answer_reports_its_version_to_the_hook():
    api = ApiClient(base_url="http://test")
    seen: list[str] = []
    api.on_server_version = seen.append
    api._request = MagicMock(return_value={"status": "ok", "version": "0.28.2"})
    assert api.server_info()["version"] == "0.28.2"
    assert seen == ["0.28.2"]


def test_an_answer_without_a_version_reports_nothing():
    api = ApiClient(base_url="http://test")
    seen: list[str] = []
    api.on_server_version = seen.append
    api._request = MagicMock(return_value={"status": "ok"})
    api.server_info()
    assert seen == []


def test_writes_in_flight_counts_the_writes_that_have_not_finished():
    api = ApiClient(base_url="http://test")
    assert api.writes_in_flight() == 0
    api._writes_in_flight = 2
    assert api.writes_in_flight() == 2
