#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 20:30:00.000000
Revised: 2026/12/08 23:46:23.056756

A download still running 30 minutes after it began stops with its own
message, keeps its part file for the next Update, and is not retried as a
dropped connection.
"""

import threading

import app_update_download
import httpx
import pytest
from tests_support_update import FakeApi, FakeClock, make, release, run_download

from renar_frontend.app_update import DownloadResult, State
from renar_frontend.app_update_download import DOWNLOAD_DEADLINE_S, Downloader, DownloadSetup, DownloadTimedOut
from renar_frontend.views.update_actions import download_failure_text

# every release here is signed with the test key, which the tests trust
pytestmark = pytest.mark.usefixtures("trust_test_key")


class TestDeadline:
    @pytest.fixture(autouse=True)
    def no_retry_pause(self, monkeypatch):
        monkeypatch.setattr(app_update_download, "_RETRY_PAUSE_S", 0.0)

    def test_a_download_still_running_at_the_deadline_stops_and_keeps_its_part(self, tmp_path):
        clock = FakeClock()

        class Slow(httpx.SyncByteStream):
            def __iter__(self):
                for _ in range(100):
                    yield b"x" * (64 * 1024)
                    clock.now += 1000  # each chunk takes 1000 s of the clock

        ctl = make(tmp_path, FakeApi(), handler=lambda request: httpx.Response(200, stream=Slow()), clock=clock)
        ctl._release = release(size=100 * 64 * 1024)
        ctl._state = State.AVAILABLE
        assert run_download(ctl) is DownloadResult.TIMED_OUT
        assert ctl.snapshot().state is State.AVAILABLE
        part = tmp_path / "updates" / "renar-0.23.0-arm64-v8a.apk.part"
        assert part.exists() and 0 < part.stat().st_size < 100 * 64 * 1024

    def test_the_deadline_is_not_retried_as_a_dropped_connection(self, tmp_path):
        clock = FakeClock()
        attempts = []

        def handler(request):
            attempts.append(request)
            clock.now = DOWNLOAD_DEADLINE_S + 1
            raise httpx.ReadError("connection reset")

        ctl = make(tmp_path, FakeApi(), handler=handler, clock=clock)
        ctl._release = release()
        ctl._state = State.AVAILABLE
        assert run_download(ctl) is DownloadResult.TIMED_OUT
        assert len(attempts) == 1

    def test_a_download_within_the_deadline_finishes(self, tmp_path):
        ctl = make(tmp_path, FakeApi(), clock=FakeClock(0.0))
        ctl._release = release()
        ctl._state = State.AVAILABLE
        assert run_download(ctl) is DownloadResult.OK

    def test_the_downloader_raises_timed_out_once_the_clock_passes_the_deadline(self, tmp_path):
        clock = FakeClock(10.0)
        downloader = Downloader(FakeApi(), DownloadSetup(lambda: httpx.Client(), "arm64-v8a", clock))
        run = app_update_download._Run(1, threading.Event(), lambda p: None, deadline=10.0)
        clock.now = 10.5
        with pytest.raises(DownloadTimedOut, match="1800 seconds"):
            downloader._check_deadline(run)

    def test_the_timed_out_message_names_the_thirty_minutes(self):
        assert "30 minutes" in download_failure_text(DownloadResult.TIMED_OUT, lambda s: s)

    @pytest.mark.parametrize("result", [DownloadResult.OK, DownloadResult.CANCELLED])
    def test_a_download_that_ended_well_or_was_cancelled_shows_no_failure(self, result):
        assert download_failure_text(result, lambda s: s) is None


def test_a_slow_trickle_is_stopped_at_the_deadline_not_at_the_next_64_kib(tmp_path):
    """A server sending a byte at a time must still meet the deadline: the check runs per piece, not per chunk."""
    clock = FakeClock()

    class Trickle(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(100):
                clock.now += 1000  # each byte takes 1000 s of the clock
                yield b"x"

    ctl = make(tmp_path, FakeApi(), handler=lambda request: httpx.Response(200, stream=Trickle()), clock=clock)
    ctl._release = release(size=100)
    ctl._state = State.AVAILABLE
    assert run_download(ctl) is DownloadResult.TIMED_OUT
    part = tmp_path / "updates" / "renar-0.23.0-arm64-v8a.apk.part"
    assert part.stat().st_size < 10
