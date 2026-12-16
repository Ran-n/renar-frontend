#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:49.006477
Revised: 2026/12/10 12:41:06.474172

The driver of the rendered desktop tests: starts the app under test (`app_launcher.py`) once, sends it commands with
reply timeouts, captures its window and quits it cleanly.

Everything the app writes goes to a scratch folder the caller gives (never the user's data), and the app talks to the
fake backend (`fake_backend.py`). The window is made transparent (hidden from the user) unless RENAR_SHOW_TEST_WINDOW=1.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil
from fake_backend import FakeBackend
from PIL import Image
from win_capture import capture, client_box, hide_window, windows_of

HERE = Path(__file__).resolve().parent
LAUNCHER = HERE / "app_launcher.py"
REPLY_PREFIX = "RENDERED-REPLY "
READY_LINE = "RENDERED-READY"
SHOW_ENV = "RENAR_SHOW_TEST_WINDOW"
SETTINGS_BOX = (0, 40, 480, 361)  # Settings › Updates in client-area coordinates (480x769 client); no author block
START_TIMEOUT_S = 180.0  # Flet's first start can build its client; later starts are quick
REPLY_TIMEOUT_S = 90.0
WINDOW_TIMEOUT_S = 60.0
QUIT_TIMEOUT_S = 20.0
SETTLE_S = 12.0
STABLE_FRAMES = 3  # identical frames in a row before a capture is taken
SETTLE_STEP_S = 0.5


class AppError(RuntimeError):
    """The app failed a command, or did not start, or did not stop."""


class RenderedApp:
    """One app process for a whole session: `send` runs a command, `capture` grabs the window, `close` quits it."""

    def __init__(self, scratch: Path, target: str, last_install: str | None = None):
        self._scratch = scratch
        self._target = target
        self._last_install = last_install  # a version the last replacement could not install (shown once)
        self._backend = FakeBackend()
        self._lines: queue.Queue[str] = queue.Queue()
        self._proc: subprocess.Popen | None = None
        self._hwnd: int | None = None
        self._log = None

    def start(self) -> None:
        self._backend.start()
        self._write_last_install()
        self._log = (self._scratch / "app.log").open("w", encoding="utf-8")
        self._proc = subprocess.Popen(
            [sys.executable, str(LAUNCHER)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._log,
            env=self._environment(),
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        threading.Thread(target=self._read_stdout, name="rendered-app-stdout", daemon=True).start()
        self._wait_for_line(READY_LINE, START_TIMEOUT_S)
        self._hwnd = self._find_window()
        if os.environ.get(SHOW_ENV) != "1":
            hide_window(self._hwnd)

    def _write_last_install(self) -> None:
        """The marker a failed replacement leaves for the next start (update/last_install.py), written before start."""
        if self._last_install is None:
            return
        updates = self._scratch / "cache" / "updates"
        updates.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"version": self._last_install, "code": 1})
        (updates / "last-install.json").write_text(payload, encoding="utf-8")

    def frame(self, banner: bool) -> Image.Image:
        """A banner stage is the whole client area; a Settings stage is its Updates block (SETTINGS_BOX)."""
        window = self.capture()
        return window if banner else window.crop(SETTINGS_BOX)

    def _environment(self) -> dict[str, str]:
        scratch = self._scratch
        env = dict(os.environ)
        env.update({
            "RENAR_API_URL": self._backend.url,
            "RENAR_RENDERED_TARGET": self._target,
            "RENAR_RENDERED_UPLOADS": str(scratch / "uploads"),
            "RENAR_RENDERED_PREFS": str(scratch / "prefs.json"),
            "FLET_APP_STORAGE_DATA": str(scratch / "data"),
            "FLET_APP_STORAGE_CACHE": str(scratch / "cache"),
            "FLET_APP_STORAGE_TEMP": str(scratch / "temp"),
            "APPDATA": str(scratch / "appdata"),
            "LOCALAPPDATA": str(scratch / "localappdata"),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
            "TZ": "UTC0",  # the "Checked at" clock reads the same on every machine
        })
        for name in ("uploads", "data", "cache", "temp", "appdata", "localappdata"):
            (scratch / name).mkdir(parents=True, exist_ok=True)
        return env

    def _read_stdout(self) -> None:
        for line in self._proc.stdout:
            self._lines.put(line.rstrip("\r\n"))

    def _wait_for_line(self, wanted: str, timeout_s: float) -> None:
        deadline = time.monotonic() + timeout_s
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AppError(f"the app did not print {wanted} within {timeout_s:.0f} s; see {self._log.name}")
            try:
                if self._lines.get(timeout=remaining) == wanted:
                    return
            except queue.Empty:
                continue

    def _find_window(self) -> int:
        deadline = time.monotonic() + WINDOW_TIMEOUT_S
        while time.monotonic() < deadline:
            pids = self._process_tree_pids()
            found = windows_of(pids)
            if found:
                return found[0]
            time.sleep(0.5)
        raise AppError("the app's window did not appear")

    def _process_tree_pids(self) -> set[int]:
        root = psutil.Process(self._proc.pid)
        return {root.pid, *(child.pid for child in root.children(recursive=True))}

    def send(self, cmd: str, **fields) -> dict:
        """Run one command in the app and return its reply; AppError for a failed command or a missing reply."""
        if self._proc is None or self._proc.poll() is not None:
            raise AppError(f"the app is not running, so {cmd!r} cannot be sent")
        self._proc.stdin.write(json.dumps({"cmd": cmd, **fields}) + "\n")
        self._proc.stdin.flush()
        reply = self._next_reply(cmd)
        if not reply.get("ok"):
            raise AppError(f"{cmd} failed in the app: {reply.get('error')}")
        return reply

    def _next_reply(self, cmd: str) -> dict:
        deadline = time.monotonic() + REPLY_TIMEOUT_S
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AppError(f"no reply to {cmd!r} within {REPLY_TIMEOUT_S:.0f} s; see {self._log.name}")
            try:
                line = self._lines.get(timeout=remaining)
            except queue.Empty:
                continue
            if line.startswith(REPLY_PREFIX):
                return json.loads(line[len(REPLY_PREFIX) :])

    def _grab(self) -> Image.Image:
        """One frame of the app's client area (the window frame is left out)."""
        return capture(self._hwnd).crop(client_box(self._hwnd))

    def capture(self) -> Image.Image:
        """The window once STABLE_FRAMES frames in a row match: a repaint still under way (a theme switch) never does.

        A screen that never settles (an animated mark) returns its last frame after SETTLE_S; that is the frame kept.
        """
        deadline = time.monotonic() + SETTLE_S
        run, previous = 1, self._grab()
        while time.monotonic() < deadline:
            time.sleep(SETTLE_STEP_S)
            current = self._grab()
            run = run + 1 if current.tobytes() == previous.tobytes() else 1
            if run >= STABLE_FRAMES:
                return current
            previous = current
        return previous

    def close(self) -> None:
        """Quit the app through its window; any process of it still running afterwards is killed and reported."""
        if self._proc is None:
            self._backend.stop()  # the app never started; only the backend needs stopping
            return
        members = self._process_group()
        quit_error = self._quit()
        for proc in members:
            if proc.is_running():
                proc.kill()
        _, alive = psutil.wait_procs(members, timeout=10)
        self._backend.stop()
        self._log.close()
        if alive:
            raise AppError(f"the app left processes running after quit: {[p.pid for p in alive]}")
        if quit_error is not None:
            raise quit_error

    def _process_group(self) -> list[psutil.Process]:
        """The launcher and every process under it, taken now: once the launcher exits its children are orphaned."""
        root = psutil.Process(self._proc.pid)
        return [root, *root.children(recursive=True)]

    def _quit(self) -> AppError | None:
        """Ask the app to close its window and wait for the launcher to exit; the reason when that fails."""
        if self._proc.poll() is not None:
            return None
        try:
            self.send("quit")
            self._proc.wait(timeout=QUIT_TIMEOUT_S)
        except (AppError, subprocess.TimeoutExpired) as exc:
            return AppError(f"the app did not quit cleanly: {exc}")
        return None
