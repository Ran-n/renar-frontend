#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:55:39.904968
Revised: 2026/12/14 20:18:55.379446

The integration test servers leave nothing behind: a start that fails (the
process exits at once, never answers, or never pre-loads) stops the process
and removes its log and its other files, and what killed runs left in Temp
goes once it is a day old, unless still in use. No browser, no backend: the
"servers" are small Python processes.
"""

import os
import sys
import time
from pathlib import Path

import psutil
import pytest
from integration import servers
from integration.servers import (
    LEFTOVER_AGE_S,
    LEFTOVER_PREFIX,
    Hooks,
    logged_server,
    remove_old_leftovers,
    temp_file,
    wait_ready,
)

_EXITS_AT_ONCE = [sys.executable, "-c", "print('boom'); raise SystemExit(3)"]
_NEVER_ANSWERS = [sys.executable, "-c", "import time; print('up', flush=True); time.sleep(60)"]


def _run_failing_start(args, ready, extra=None):
    """Run a server whose `ready` fails; returns the server and the error."""
    seen = {}

    def hooked_ready(server):
        seen["server"] = server
        if extra is not None:
            server.extra_files.append(extra)
        ready(server)

    with pytest.raises(RuntimeError) as exc, logged_server(args, Path.cwd(), dict(os.environ), Hooks(hooked_ready)):
        pytest.fail("the start should have failed")
    return seen["server"], exc.value


def test_a_process_that_exits_at_once_leaves_nothing(tmp_path):
    extra = temp_file(LEFTOVER_PREFIX + "stalls-", ".jsonl")
    server, error = _run_failing_start(
        _EXITS_AT_ONCE, lambda s: wait_ready(s, "http://127.0.0.1:9/", timeout=10), extra=extra
    )
    assert "exited early (code 3)" in str(error)
    assert "boom" in str(error)  # the log is in the message, read before it is removed
    assert server.proc.poll() is not None
    assert not server.log_path.exists()
    assert not extra.exists()


def test_a_process_that_never_answers_is_stopped_and_leaves_nothing():
    server, error = _run_failing_start(_NEVER_ANSWERS, lambda s: wait_ready(s, "http://127.0.0.1:9/", timeout=1))
    assert "never became ready" in str(error)
    assert server.proc.poll() is not None
    assert not server.log_path.exists()


def test_a_failed_prewarm_wait_does_the_same():
    def prewarm_never_done(server):
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            time.sleep(0.1)
        raise RuntimeError(f"never pre-loaded:\n{server.log_text()}")

    server, error = _run_failing_start(_NEVER_ANSWERS, prewarm_never_done)
    assert "never pre-loaded" in str(error)
    assert server.proc.poll() is not None
    assert not server.log_path.exists()


def test_a_normal_run_runs_the_clean_up_steps_in_order_and_leaves_nothing():
    order = []
    hooks = Hooks(
        ready=lambda s: order.append("ready"),
        before_stop=lambda s: order.append(("before", s.proc.poll() is None)),
        after_stop=lambda s: order.append(("after", s.proc.poll() is None)),
    )
    with logged_server(_NEVER_ANSWERS, Path.cwd(), dict(os.environ), hooks) as server:
        order.append("used")
    assert order == ["ready", "used", ("before", True), ("after", False)]
    assert not server.log_path.exists()


def test_a_failing_clean_up_step_is_logged_and_the_rest_still_runs(caplog):
    def broken(_server):
        raise ValueError("drop failed")

    with logged_server(_NEVER_ANSWERS, Path.cwd(), dict(os.environ), Hooks(lambda s: None, before_stop=broken)) as s:
        pass
    assert s.proc.poll() is not None
    assert not s.log_path.exists()
    assert "drop failed" in caplog.text


def _aged(path: Path, seconds: float) -> Path:
    stamp = time.time() - seconds
    os.utime(path, (stamp, stamp))
    return path


def test_old_leftovers_go_while_new_ones_and_other_names_stay(tmp_path):
    old_file = tmp_path / f"{LEFTOVER_PREFIX}abc.log"
    old_file.write_text("x")
    old_dir = tmp_path / f"{LEFTOVER_PREFIX}xyz"
    (old_dir / "media").mkdir(parents=True)
    new_file = tmp_path / f"{LEFTOVER_PREFIX}new.log"
    new_file.write_text("x")
    other = tmp_path / "someone-else.log"
    other.write_text("x")
    for path in (old_file, old_dir, other):
        _aged(path, LEFTOVER_AGE_S + 60)

    removed = remove_old_leftovers(tmp_path)

    assert sorted(removed) == sorted([old_file, old_dir])
    assert not old_file.exists()
    assert not old_dir.exists()
    assert new_file.exists()
    assert other.exists()


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows refuses to delete a file that is open")
def test_a_leftover_still_in_use_stays_and_is_logged(tmp_path, caplog):
    busy = tmp_path / f"{LEFTOVER_PREFIX}busy.log"
    busy.write_text("x")
    _aged(busy, LEFTOVER_AGE_S + 60)
    with busy.open("r"):
        assert remove_old_leftovers(tmp_path) == []
    assert busy.exists()
    assert "could not remove" in caplog.text


def test_a_server_started_by_a_launcher_is_stopped_with_it():
    """The launcher starts the real server as a child; stopping must end both."""
    launcher = [
        sys.executable,
        "-c",
        "import subprocess, sys, time; "
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); time.sleep(60)",
    ]
    with logged_server(launcher, Path.cwd(), dict(os.environ), Hooks(lambda s: time.sleep(1))) as server:
        children = psutil.Process(server.proc.pid).children(recursive=True)
        assert children
    assert not any(child.is_running() and child.status() != psutil.STATUS_ZOMBIE for child in children)
    assert not server.log_path.exists()


def test_a_removal_held_for_a_moment_is_tried_again(tmp_path, monkeypatch):
    """Regression: under a busy full run the server's log was still held when it was removed, so it stayed behind."""
    held = tmp_path / "held.log"
    held.write_text("x")
    real_unlink = Path.unlink
    refusals = []

    def unlink_held_once(self, missing_ok=False):
        if self == held and not refusals:
            refusals.append(self)
            raise PermissionError("in use")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink_held_once)
    monkeypatch.setattr(servers, "REMOVE_PAUSE_S", 0)
    servers.remove(held)
    assert refusals == [held]
    assert not held.exists()
