#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 17:09:17.938281
Revised: 2026/12/22 11:45:46.211102

Tests for ui_responsiveness.py: continuous events (scroll, drag) skip Flet's
automatic whole-page update, and the watchdog reports a held event loop with
what it was running, but not a suspended process.
"""

import asyncio
import json
import logging
import threading
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from flet.controls.base_control import BaseControl
from flet.messaging.session import Session

import ui_responsiveness
from ui_responsiveness import CONTINUOUS_EVENTS, STALL_LOG_ENV, Phase, Stall, install, watch

pytestmark = pytest.mark.regression


class TestInstall:
    def test_wraps_both_hooks(self):
        install()
        assert getattr(BaseControl._trigger_event, ui_responsiveness._INSTALLED_FLAG)
        assert getattr(Session.after_event, ui_responsiveness._INSTALLED_FLAG)

    def test_is_idempotent(self):
        install()
        trigger, after = BaseControl._trigger_event, Session.after_event
        install()
        assert BaseControl._trigger_event is trigger
        assert Session.after_event is after


class TestContinuousEvents:
    def _run(self, event_name):
        """Run the wrapped trigger -> after_event pair the way Flet nests them
        and report whether auto-update was turned off for that event."""
        disabled = []
        inner_after = AsyncMock()
        after_event = ui_responsiveness._wrap_after_event(inner_after)

        async def inner_trigger(self, name, *args, **kwargs):
            await after_event(self, None)

        trigger_event = ui_responsiveness._wrap_trigger_event(inner_trigger)
        with patch.object(ui_responsiveness, "context") as context:
            context.disable_auto_update.side_effect = lambda: disabled.append(True)
            asyncio.run(trigger_event(MagicMock(), event_name, None))
        inner_after.assert_awaited_once()
        return bool(disabled)

    @pytest.mark.parametrize("event_name", sorted(CONTINUOUS_EVENTS))
    def test_continuous_event_skips_the_automatic_update(self, event_name):
        assert self._run(event_name) is True

    @pytest.mark.parametrize("event_name", ["click", "change", "submit", "route_change", "tap"])
    def test_other_events_keep_it(self, event_name):
        assert self._run(event_name) is False

    def test_scroll_is_continuous(self):
        assert "scroll" in CONTINUOUS_EVENTS

    def test_event_name_does_not_leak_into_the_next_event(self):
        assert self._run("scroll") is True
        assert self._run("click") is False
        assert ui_responsiveness._current_event.get() is None

    def test_handler_error_still_clears_the_event_name(self):
        async def failing(self, name, *args, **kwargs):
            raise ValueError("boom")

        trigger_event = ui_responsiveness._wrap_trigger_event(failing)
        with pytest.raises(ValueError):
            asyncio.run(trigger_event(MagicMock(), "scroll", None))
        assert ui_responsiveness._current_event.get() is None


@pytest.fixture
def loop_thread():
    """A real event loop running on its own thread, watched like the app's."""
    loop = asyncio.new_event_loop()
    started = threading.Event()

    def run():
        asyncio.set_event_loop(loop)
        watch(loop)
        loop.call_soon(started.set)
        loop.run_forever()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    assert started.wait(5)
    yield loop
    loop.call_soon_threadsafe(loop.stop)
    thread.join(5)
    loop.close()


def _wait_for(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


class TestWatchdog:
    def test_held_loop_is_logged_with_what_held_it(self, loop_thread, caplog, tmp_path, monkeypatch):
        stall_log = tmp_path / "stalls.jsonl"
        monkeypatch.setenv(STALL_LOG_ENV, str(stall_log))

        def hold_the_loop():
            time.sleep(0.6)

        def reported() -> bool:
            # the watchdog opens the file before it writes the line: wait for the whole line, not the file
            return stall_log.exists() and stall_log.read_text(encoding="utf-8").endswith("\n")

        with caplog.at_level(logging.WARNING, logger="ui_responsiveness"):
            # A machine busy with other work can starve the watchdog's own thread; it then takes the hold for a
            # suspended process and rightly stays quiet. Hold again, at most three times, until one is reported.
            for _attempt in range(3):
                loop_thread.call_soon_threadsafe(hold_the_loop)
                if _wait_for(reported, timeout=2.0):
                    break
            assert reported()
        entries = [json.loads(line) for line in stall_log.read_text(encoding="utf-8").splitlines()]
        assert len(entries) == 1
        assert 400 <= entries[0]["ms"] <= 2000
        assert any("hold_the_loop" in frame for frame in entries[0]["stack"])
        assert "UI loop held for" in caplog.text
        assert "hold_the_loop" in caplog.text

    def test_short_hold_is_not_reported(self, loop_thread, tmp_path, monkeypatch):
        stall_log = tmp_path / "stalls.jsonl"
        monkeypatch.setenv(STALL_LOG_ENV, str(stall_log))
        loop_thread.call_soon_threadsafe(time.sleep, 0.05)
        time.sleep(0.6)
        assert not stall_log.exists()

    def test_idle_loop_is_not_reported(self, loop_thread, tmp_path, monkeypatch):
        stall_log = tmp_path / "stalls.jsonl"
        monkeypatch.setenv(STALL_LOG_ENV, str(stall_log))
        time.sleep(0.6)
        assert not stall_log.exists()

    def test_same_loop_is_watched_once(self, loop_thread):
        assert watch(loop_thread) is False

    def test_watchdog_thread_ends_with_the_loop(self):
        loop = asyncio.new_event_loop()
        thread = threading.Thread(target=lambda: (watch(loop), loop.run_forever()), daemon=True)
        thread.start()
        assert _wait_for(lambda: any(t.name == "ui-stall-watchdog" for t in threading.enumerate()))
        loop.call_soon_threadsafe(loop.stop)
        thread.join(5)
        loop.close()
        assert _wait_for(lambda: not any(t.name == "ui-stall-watchdog" and t.is_alive() for t in threading.enumerate()))

    def test_without_the_env_var_nothing_is_written(self, tmp_path, monkeypatch, caplog):
        monkeypatch.delenv(STALL_LOG_ENV, raising=False)
        with caplog.at_level(logging.WARNING, logger="ui_responsiveness"):
            ui_responsiveness._report(Stall(300.0, ["a.py:1:f"], Phase.RUNNING))
        assert "UI loop held for 300 ms in: a.py:1:f" in caplog.text
        assert list(tmp_path.iterdir()) == []

    def test_unwritable_stall_log_is_reported_not_raised(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setenv(STALL_LOG_ENV, str(tmp_path / "missing-dir" / "stalls.jsonl"))
        with caplog.at_level(logging.WARNING, logger="ui_responsiveness"):
            ui_responsiveness._report(Stall(300.0, [], Phase.RUNNING))
        assert "could not write the stall log" in caplog.text


class TestStartupHolds:
    def _entry(self, tmp_path, monkeypatch, startup=False):
        stall_log = tmp_path / "stalls.jsonl"
        monkeypatch.setenv(STALL_LOG_ENV, str(stall_log))
        phase = Phase.STARTUP if startup else Phase.RUNNING
        ui_responsiveness._report(Stall(900.0, ["main.py:97:build"], phase))
        return json.loads(stall_log.read_text(encoding="utf-8"))

    def test_hold_in_use_is_not_marked(self, tmp_path, monkeypatch):
        assert self._entry(tmp_path, monkeypatch)["startup"] is False

    def test_startup_hold_is_marked_and_still_logged(self, tmp_path, monkeypatch, caplog):
        with caplog.at_level(logging.WARNING, logger="ui_responsiveness"):
            entry = self._entry(tmp_path, monkeypatch, startup=True)
        assert entry["startup"] is True
        assert "UI loop held for 900 ms during startup in: main.py:97:build" in caplog.text

    def _watch_one_hold(self, monkeypatch, began_at):
        """One 0.5 s hold that begins `began_at` seconds after the watchdog starts."""
        seen = []
        monkeypatch.setattr(ui_responsiveness, "_report", lambda stall: seen.append(stall.phase is Phase.STARTUP))
        monkeypatch.setattr(ui_responsiveness, "_stack_of", lambda tid: ["main.py:97:build"])
        monkeypatch.setattr(ui_responsiveness.time, "sleep", lambda s: None)
        clock = iter([0.0, began_at])  # started, sent
        monkeypatch.setattr(ui_responsiveness.time, "monotonic", lambda: next(clock, began_at + 0.5))
        polls = iter([False] * 6)  # six unanswered 50 ms waits, then answered
        answered = []

        class Answered:
            def set(self):
                pass

            def wait(self, timeout):
                if next(polls, True):
                    answered.append(True)
                    return True
                return False

        monkeypatch.setattr(ui_responsiveness.threading, "Event", Answered)
        loop = SimpleNamespace(
            is_closed=lambda: bool(answered),  # closes once the one hold is over
            is_running=lambda: True,
            call_soon_threadsafe=lambda fn: None,
        )
        ui_responsiveness._watch_loop(loop, 0)
        return seen

    def test_hold_right_after_start_counts_as_startup(self, monkeypatch):
        assert self._watch_one_hold(monkeypatch, began_at=2.0) == [True]

    def test_hold_after_the_startup_window_does_not(self, monkeypatch):
        assert self._watch_one_hold(monkeypatch, began_at=ui_responsiveness.STARTUP_S + 1) == [False]


class TestIdleLoop:
    @pytest.mark.parametrize(
        "stack",
        [
            ["base_events.py:677:run_forever", "windows_events.py:446:select", "windows_events.py:775:_poll"],
            ["base_events.py:677:run_forever", "selectors.py:452:select"],
        ],
    )
    def test_loop_waiting_for_work_is_idle(self, stack):
        assert ui_responsiveness._idle(stack) is True

    def test_loop_running_app_code_is_not(self):
        assert (
            ui_responsiveness._idle(["base_events.py:677:run_forever", "object_patch.py:941:_compare_lists"]) is False
        )

    def test_unknown_stack_is_not_idle(self):
        assert ui_responsiveness._idle([]) is False

    def test_slow_answer_from_an_idle_loop_is_not_reported(self, monkeypatch):
        """The machine was too busy to run the loop's thread: nothing in
        the app held it, so there is nothing to report."""
        reported = []
        monkeypatch.setattr(ui_responsiveness, "_report", lambda stall: reported.append(stall.ms))
        monkeypatch.setattr(ui_responsiveness, "_stack_of", lambda tid: ["windows_events.py:775:_poll"])
        monkeypatch.setattr(ui_responsiveness, "_SAMPLE_INTERVAL_S", 0.01)
        monkeypatch.setattr(ui_responsiveness.time, "sleep", lambda s: None)
        closed = iter([False, True])
        answer_later = []

        def call_soon_threadsafe(fn):
            timer = threading.Timer(0.4, fn)
            answer_later.append(timer)
            timer.start()

        loop = SimpleNamespace(
            is_closed=lambda: next(closed, True) if not answer_later else answer_later[0].finished.is_set(),
            is_running=lambda: True,
            call_soon_threadsafe=call_soon_threadsafe,
        )
        ui_responsiveness._watch_loop(loop, threading.get_ident())
        answer_later[0].join()
        assert reported == []


class TestSuspendedProcess:
    def test_long_wait_with_few_samples_is_a_suspension_not_a_stall(self, monkeypatch):
        """The phone slept: the wait was long by the clock, but this thread
        hardly ran either, so the loop wasn't what was holding things up."""
        reported = []
        monkeypatch.setattr(ui_responsiveness, "_report", lambda stall: reported.append(stall.ms))
        clock = iter([0.0, 0.0, 30.0, 30.0])  # started, sent, then 30 s later with no samples in between
        monkeypatch.setattr(ui_responsiveness.time, "monotonic", lambda: next(clock, 30.0))
        monkeypatch.setattr(ui_responsiveness.time, "sleep", lambda s: None)

        closed = iter([False, True])
        loop = SimpleNamespace(
            is_closed=lambda: next(closed),
            is_running=lambda: True,
            call_soon_threadsafe=lambda fn: fn(),  # answers at once: zero samples
        )
        ui_responsiveness._watch_loop(loop, threading.get_ident())
        assert reported == []

    def test_loop_closed_before_the_ping_ends_quietly(self):
        def refuse(fn):
            raise RuntimeError("Event loop is closed")

        loop = SimpleNamespace(is_closed=lambda: False, is_running=lambda: True, call_soon_threadsafe=refuse)
        ui_responsiveness._watch_loop(loop, threading.get_ident())  # returns, no error
