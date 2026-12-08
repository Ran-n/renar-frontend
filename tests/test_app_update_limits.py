#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 20:30:00.000000
Revised: 2026/12/08 20:47:34.749364

The updater's limits: a release over 200 MiB is never offered or downloaded,
and a download that is still running 30 minutes after it began stops, with
its own message, and is not retried. Each refusal reaches the Profile line
or the download message, and is logged.
"""

import logging

import httpx
import pytest
from tests_support_update import APK, FakeApi, make, release, run_download

from renar_frontend.app_update import DownloadResult, Notice, State
from renar_frontend.app_update_release import MAX_RELEASE_BYTES, ReleaseRefusal, refusal_of, usable_release
from renar_frontend.views.update_actions import download_failure_text, notice_text

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


class TestSizeCap:
    def test_a_release_of_exactly_the_cap_is_allowed(self):
        assert refusal_of(release(size=MAX_RELEASE_BYTES)) is None

    def test_a_release_one_byte_over_the_cap_is_refused(self):
        assert refusal_of(release(size=MAX_RELEASE_BYTES + 1)) is ReleaseRefusal.TOO_LARGE

    def test_a_release_without_a_size_is_malformed_not_too_large(self):
        rel = release()
        del rel["size_bytes"]
        assert refusal_of(rel) is ReleaseRefusal.MALFORMED

    def test_an_oversize_release_is_not_usable_and_is_logged(self, caplog):
        rel = release(size=MAX_RELEASE_BYTES + 1)
        with caplog.at_level(logging.ERROR, logger="renar_frontend.app_update_release"):
            assert usable_release(rel, "0.22.0") is None
        assert "release 0.23.0 not offered: too_large" in caplog.text

    def test_a_release_within_the_cap_is_usable(self):
        rel = release(size=1024)
        assert usable_release(rel, "0.22.0") is rel

    def test_a_check_that_finds_an_oversize_release_offers_nothing_and_says_why(self, tmp_path):
        ctl = make(tmp_path, FakeApi(release(size=MAX_RELEASE_BYTES + 1)))
        assert ctl.check_now() is None
        snap = ctl.snapshot()
        assert snap.state is State.IDLE
        assert snap.release is None
        assert snap.notice is Notice.RELEASE_TOO_LARGE

    def test_a_later_check_with_a_usable_release_clears_the_notice(self, tmp_path):
        api = FakeApi(release(size=MAX_RELEASE_BYTES + 1))
        ctl = make(tmp_path, api)
        ctl.check_now()
        api.result = release(size=len(APK))
        ctl.check_now()
        assert ctl.snapshot().notice is None
        assert ctl.snapshot().state is State.AVAILABLE

    def test_a_download_of_an_oversize_announcement_requests_nothing(self, tmp_path):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(200, content=APK)

        ctl = make(tmp_path, FakeApi(), handler=handler)
        ctl._release = release(size=MAX_RELEASE_BYTES + 1)
        ctl._state = State.AVAILABLE
        assert run_download(ctl) is DownloadResult.TOO_LARGE
        assert requests == []
        assert ctl.snapshot().state is State.AVAILABLE

    def test_the_profile_line_names_the_size_limit(self):
        assert "200 MB" in notice_text(Notice.RELEASE_TOO_LARGE, lambda s: s)

    def test_the_download_message_names_the_size_limit(self):
        assert "200 MB" in download_failure_text(DownloadResult.TOO_LARGE, lambda s: s)
