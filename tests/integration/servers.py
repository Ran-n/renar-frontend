#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:55:39.931038
Revised: 2026/12/14 20:18:55.096468

The test servers' lifecycle: start a process with its output in a temp log,
wait for it, and on every way out (a passing run, a failed start, an
interrupted one) stop it and remove its log and other files. Kept apart from
conftest.py so tests/test_integration_servers.py can drive it without a
browser or a backend.
"""

import contextlib
import logging
import os
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

import httpx
import psutil

_log = logging.getLogger(__name__)

# Every file and folder the integration servers leave in Temp starts with this.
LEFTOVER_PREFIX = "renar-itest-"
# What a killed run left is removed once it is this old: a younger one may
# belong to a run still going in another window.
LEFTOVER_AGE_S = 24 * 3600

# A server that dies fails at once; this only bounds a slow one. A cold start
# on a busy disk took over 30 s here (3 s warm).
START_TIMEOUT_S = 120.0


@dataclass
class Server:
    """A running test server: its process, its log, and the files to remove after it."""

    proc: subprocess.Popen
    log_path: Path
    log_file: TextIO
    extra_files: list[Path] = field(default_factory=list)

    def log_text(self) -> str:
        return self.log_path.read_text(encoding="utf-8", errors="replace")


def temp_file(prefix: str, suffix: str) -> Path:
    """A new temp file with no handle left open: Windows refuses to delete a
    file mkstemp's own handle still holds."""
    handle, path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
    os.close(handle)
    return Path(path)


def _spawn_logged(args: list[str], cwd: Path, env: dict) -> Server:
    """subprocess.Popen with output going to a real file, not stdout=PIPE.

    A pipe handle here is inheritable, and Playwright spawns Chromium later
    in the same process tree: the inherited pipe was observed to make
    Chromium's GPU process lose its WebGL context and never recover (the
    Flet canvas hung on its loading spinner forever, no console error).
    Redirecting to a file instead of a pipe made it boot every time."""
    log_path = temp_file(LEFTOVER_PREFIX, ".log")
    log_file = log_path.open("w", encoding="utf-8")
    try:
        proc = subprocess.Popen(
            args,
            cwd=cwd,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            stdout=log_file,
            stderr=subprocess.STDOUT,
            close_fds=True,
        )
    except OSError:
        log_file.close()
        remove(log_path)
        raise
    return Server(proc, log_path, log_file)


def wait_ready(server: Server, url: str, timeout: float = START_TIMEOUT_S) -> None:
    """Poll `url` until it answers, or fail fast (with the captured output) the
    moment the process exits: a dead process would otherwise just make the
    poll loop retry connection-refused until the full timeout elapses."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server.proc.poll() is not None:
            raise RuntimeError(f"process exited early (code {server.proc.returncode}):\n{server.log_text()}")
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.3)
    raise RuntimeError(f"{url} never became ready within {timeout}s:\n{server.log_text()}")


def stop_gracefully(proc: subprocess.Popen, timeout: float = 8.0) -> None:
    """CTRL_BREAK (not terminate()/SIGKILL) so the server gets a chance at an
    orderly uvicorn shutdown; killed when it doesn't stop in time. The
    processes it started go too: a venv's python.exe and web.exe are
    launchers whose child is the real server, and stopping only the launcher
    left that child running (and holding its log) after a run."""
    if proc.poll() is not None:
        return
    try:
        children = psutil.Process(proc.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    proc.send_signal(getattr(signal, "CTRL_BREAK_EVENT", signal.SIGTERM))
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    _kill_survivors(children, timeout)


def _kill_survivors(children: list[psutil.Process], timeout: float) -> None:
    """Kill whatever of the server's process tree outlived it."""
    _gone, alive = psutil.wait_procs(children, timeout=timeout)
    for child in alive:
        with contextlib.suppress(psutil.NoSuchProcess):
            child.kill()
    psutil.wait_procs(alive, timeout=timeout)


# Windows can hold a file for a moment after the process that wrote it exits (its last handle, a virus scanner), so a
# removal is tried again a few times before it is given up and logged
REMOVE_TRIES = 5
REMOVE_PAUSE_S = 0.2


def _remove_once(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def remove(path: Path) -> None:
    """Delete a scratch file or folder; a failure is logged, never raised."""
    for attempt in range(1, REMOVE_TRIES + 1):
        try:
            _remove_once(path)
            return
        except OSError:
            if attempt == REMOVE_TRIES:
                _log.warning("could not remove %s", path, exc_info=True)
                return
            time.sleep(REMOVE_PAUSE_S)


@dataclass(frozen=True)
class Hooks:
    """What a server runs around its start and stop. `ready` waits for it and
    raises when it doesn't come up; the other two are clean-up steps whose
    failures are logged, never raised."""

    ready: Callable[[Server], None]
    before_stop: Callable[[Server], None] | None = None
    after_stop: Callable[[Server], None] | None = None


def _run_step(step: Callable[[Server], None] | None, server: Server, what: str) -> None:
    if step is None:
        return
    try:
        step(server)
    except Exception:
        _log.warning("%s the test server failed", what, exc_info=True)


# Size reason: over the limits until BACKLOG B63 splits it.
@contextlib.contextmanager
def logged_server(args: list[str], cwd: Path, env: dict, hooks: Hooks) -> Iterator[Server]:
    """Start a server, wait with `hooks.ready`, yield it; then, however this
    ends (failed start included), run `before_stop`, stop the process, run
    `after_stop`, and remove its log and every file in `extra_files`."""
    server = _spawn_logged(args, cwd, env)
    try:
        hooks.ready(server)
        yield server
    finally:
        _run_step(hooks.before_stop, server, "clean-up before stopping")
        stop_gracefully(server.proc)
        server.log_file.close()
        _run_step(hooks.after_stop, server, "clean-up after stopping")
        for path in (server.log_path, *server.extra_files):
            remove(path)


def remove_old_leftovers(temp_dir: Path | None = None, now: float | None = None) -> list[Path]:
    """Remove the `renar-itest-*` files and folders killed runs left in Temp,
    once older than a day; one still in use stays (the removal fails and is
    logged). Returns what was removed."""
    temp_dir = temp_dir or Path(tempfile.gettempdir())
    now = time.time() if now is None else now
    removed = []
    for path in temp_dir.glob(LEFTOVER_PREFIX + "*"):
        try:
            age = now - path.stat().st_mtime
        except OSError:
            continue  # gone meanwhile
        if age < LEFTOVER_AGE_S:
            continue
        remove(path)
        if not path.exists():
            removed.append(path)
    return removed
