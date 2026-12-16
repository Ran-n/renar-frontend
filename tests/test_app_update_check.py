#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 21:30:00.000000
Revised: 2026/12/14 01:05:34.004903

A failed update check is visible and not repeated: it is logged, shows
"Couldn't check for updates" when no release is known, keeps a known offer, and
its time is kept so Profile doesn't ask the backend again for 10 minutes.
Cleanup deletes nothing until a check has succeeded.
"""

import logging

import pytest
from tests_support_update import APK, FakeApi, FakeClock, make, release

from renar_frontend.app_update import CHECK_TTL_SECONDS, Notice, State
from renar_frontend.views.update_actions import notice_text

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


class FailingApi(FakeApi):
    def latest_app_release(self, platform):
        self.calls += 1
        raise ConnectionError("the backend is down")


class Flaky(FakeApi):
    """Fails while `down` is set, answers with `result` otherwise."""

    down = True

    def latest_app_release(self, platform):
        self.calls += 1
        if self.down:
            raise ConnectionError("the backend is down")
        return self.result


def test_a_failed_check_with_no_release_known_shows_the_failure(tmp_path):
    ctl = make(tmp_path, FailingApi())
    assert ctl.check_now() is None
    snap = ctl.snapshot()
    assert snap.state is State.IDLE
    assert snap.notice is Notice.CHECK_FAILED


def test_a_failed_check_is_logged_as_a_warning(tmp_path, caplog):
    ctl = make(tmp_path, FailingApi())
    with caplog.at_level(logging.WARNING, logger="renar_frontend.app_update"):
        ctl.check_now()
    assert "update check for android-arm64-v8a failed" in caplog.text


def test_a_failed_check_keeps_a_known_offer_and_its_state(tmp_path):
    api = Flaky(release())
    api.down = False
    ctl = make(tmp_path, api)
    ctl.check_now()
    api.down = True
    ctl.check_now()
    snap = ctl.snapshot()
    assert snap.state is State.AVAILABLE
    assert snap.release["version"] == "0.23.0"
    assert snap.notice is Notice.CHECK_FAILED


def test_a_successful_check_clears_the_failure(tmp_path):
    api = Flaky(release())
    ctl = make(tmp_path, api)
    ctl.check_now()
    assert ctl.snapshot().notice is Notice.CHECK_FAILED
    api.down = False
    ctl.check_now()
    snap = ctl.snapshot()
    assert snap.notice is None
    assert snap.state is State.AVAILABLE


def test_a_failed_check_is_not_repeated_within_the_cache_time(tmp_path):
    clock = FakeClock(0.0)
    api = FailingApi()
    ctl = make(tmp_path, api, clock=clock)
    ctl.check()
    clock.now = CHECK_TTL_SECONDS - 1
    ctl.check()
    assert api.calls == 1
    clock.now = CHECK_TTL_SECONDS + 1
    ctl.check()
    assert api.calls == 2


def test_the_failure_reaches_the_listeners(tmp_path):
    ctl = make(tmp_path, FailingApi())
    heard = []
    ctl.subscribe(lambda snap: heard.append(snap.notice))
    ctl.check_now()
    assert heard == [Notice.CHECK_FAILED]


def test_cleanup_after_a_failed_first_check_deletes_nothing(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    kept = [updates / "renar-0.21.0-arm64-v8a.apk", updates / "renar-0.23.0-arm64-v8a.apk.part"]
    for path in kept:
        path.write_bytes(APK)
    ctl = make(tmp_path, FailingApi())
    ctl.check_now()
    ctl.cleanup()
    assert all(path.exists() for path in kept)


def test_cleanup_after_a_successful_check_deletes_the_other_files(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    old = updates / "renar-0.21.0-arm64-v8a.apk"
    current = updates / "renar-0.23.0-arm64-v8a.apk"
    for path in (old, current):
        path.write_bytes(APK)
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check_now()
    ctl.cleanup()
    assert not old.exists()
    assert current.exists()


def test_the_check_failed_line_names_the_problem():
    assert notice_text(Notice.CHECK_FAILED, lambda s: s) == "Couldn't check for updates. Try again later."


def test_a_successful_check_removes_the_older_downloads_by_itself(tmp_path):
    updates = tmp_path / "updates"
    updates.mkdir()
    old = updates / "renar-0.21.0-arm64-v8a.apk"
    current = updates / "renar-0.23.0-arm64-v8a.apk"
    for path in (old, current):
        path.write_bytes(APK)
    ctl = make(tmp_path, FakeApi(release()))
    ctl.check_now()
    assert not old.exists()
    assert current.exists()
