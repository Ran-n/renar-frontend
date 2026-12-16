#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:47.296233
Revised: 2026/12/13 22:29:26.714974

The app under test for the rendered desktop tests. The driver (`driver.py`) starts this file as a subprocess.

It runs the real renar-frontend `main` in a Flet desktop window, with these test seams patched in before the app starts
(no production code is changed):
- secure storage: an in-memory store holding a test sign-in token (the real Windows credential store is not touched);
- the release target: `windows-x64` (or `source` for a build from source), so the desktop updater is built;
- the update HTTP: the in-process fake forges (`fake_forge.py`), with the test release key trusted;
- the automatic check: pushed back, so only the driver's checks run;
- the updater's clock: pinned, so the status line's time is the same on every run.

Commands arrive as JSON lines on stdin (`app_commands.py`). Replies go to stdout, prefixed with REPLY_PREFIX; the line
READY announces the window is up. The app's own logs go to stderr.
"""

import asyncio
import json
import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent
SRC = TESTS.parent / "src" / "renar_frontend"
sys.path[:0] = [str(SRC), str(TESTS), str(HERE)]

from fake_forge import FakeForges  # noqa: E402 - after the path above

from api_client import frontend_version  # noqa: E402 - the app package, once the path is set

REPLY_PREFIX = "RENDERED-REPLY "
READY_LINE = "RENDERED-READY"
PINNED_CLOCK = 1_800_000_000.0  # a fixed instant: the status line shows only HH:MM of it
TEST_TOKEN = "rendered-test-token"
WINDOW_SIZE = (480, 800)
TEST_TARGET_ENV = "RENAR_RENDERED_TARGET"
WAIT_LIMIT_S = 60.0  # a command that takes longer than this is reported as failed


class _ScratchPreferences:
    """Stands in for flet's SharedPreferences, which lives in the user's roaming profile: this one keeps its values in
    a JSON file in the scratch folder, so the app reads and writes no preference of the real user."""

    _path: Path

    async def get(self, key):
        return _load_prefs(self._path).get(key)

    async def set(self, key, value):
        values = _load_prefs(self._path)
        values[key] = value
        self._path.write_text(json.dumps(values), encoding="utf-8")
        return True

    async def remove(self, key):
        values = _load_prefs(self._path)
        values.pop(key, None)
        self._path.write_text(json.dumps(values), encoding="utf-8")
        return True


def _load_prefs(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


class _MemorySecureStorage:
    """Stands in for flet_secure_storage.SecureStorage: a sign-in token kept in memory, nothing written."""

    _values: dict = {"renar.token": TEST_TOKEN}

    async def get(self, key):
        return self._values.get(key)

    async def set(self, key, value):
        self._values[key] = value

    async def remove(self, key):
        self._values.pop(key, None)


def _patch_seams(target: str, forges) -> None:
    """Install the seams. The release target is patched in its own module before the updater imports it by name."""
    import update.target as update_target

    update_target.build_target = lambda: target
    _patch_app_services()
    _patch_updater(forges)


def _patch_app_services() -> None:
    """Secure storage, preferences and the cache folder: all kept in the scratch folder, none in the user's profile."""
    import flet as ft
    import flet_secure_storage

    class Preferences(_ScratchPreferences):
        _path = Path(os.environ["RENAR_RENDERED_PREFS"])

    class CacheFolders:
        async def get_application_cache_directory(self) -> str:
            return os.environ["FLET_APP_STORAGE_CACHE"]

    ft.SharedPreferences = Preferences
    ft.StoragePaths = CacheFolders
    flet_secure_storage.SecureStorage = _MemorySecureStorage


def _patch_updater(forges) -> None:
    """The updater's forges, clock, schedule and release key: test values in place of the built-in ones."""
    from tests_support_signing import TEST_KEY

    import update.download_job as download_job
    import update.registration as registration
    import update.runtime as runtime
    import update.schedule as schedule
    import update_signature
    from update.controller import Setup
    from update.http import Http

    update_signature.RELEASE_KEYS = (TEST_KEY,)
    schedule.FIRST_CHECK_S = 10**9  # the driver makes every check; none starts on its own
    runtime.Setup = lambda **fields: Setup(clock=lambda: PINNED_CLOCK, **fields)
    runtime.Http = lambda version: Http(version, client_factory=lambda: _forge_client(forges))
    download_job.default_client = lambda user_agent: _download_client(forges, user_agent)

    registration.other_copy = lambda install_dir, current, values=None: forges.old_copy


def _forge_client(forges):
    import httpx

    return httpx.Client(transport=forges.transport(), follow_redirects=True)


def _download_client(forges, user_agent: str):
    import httpx

    return httpx.Client(transport=forges.transport(), follow_redirects=True, headers={"User-Agent": user_agent})


class _Session:
    """The page once the app is up, and the loop its commands run on."""

    def __init__(self, forges):
        self.forges = forges
        self.harness = None
        self.loop = None


def _serve_commands(session: _Session, commands: dict) -> None:
    for line in sys.stdin:
        request = json.loads(line)
        reply = _run_command(session, commands, request)
        print(REPLY_PREFIX + json.dumps(reply), flush=True)


def _run_command(session: _Session, commands: dict, request: dict) -> dict:
    handler = commands.get(request["cmd"])
    if handler is None:
        return {"ok": False, "error": f"unknown command {request['cmd']}"}
    try:
        future = asyncio.run_coroutine_threadsafe(handler(session.harness, request), session.loop)
        return {"ok": True, **future.result(timeout=WAIT_LIMIT_S)}
    except Exception as exc:  # reported to the driver, which fails the test with it
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def _start_app(session: _Session) -> None:
    """Run the real `main` in a Flet desktop window; the page's loop and harness are kept for the commands."""
    import app_commands
    import flet as ft

    import main as app_main

    async def start(page: ft.Page) -> None:
        session.loop = asyncio.get_running_loop()
        session.harness = app_commands.Harness(page, session.forges)
        await app_main.main(page)
        page.window.width, page.window.height = WINDOW_SIZE
        page.update()
        print(READY_LINE, flush=True)

    ft.run(start, assets_dir=str(SRC / "assets"), upload_dir=os.environ["RENAR_RENDERED_UPLOADS"])


def main() -> None:
    forges = FakeForges(frontend_version())
    _patch_seams(os.environ[TEST_TARGET_ENV], forges)  # before the updater modules are imported below
    import app_commands  # imports the updater, so it must follow the seams

    os.chdir(SRC)
    session = _Session(forges)
    threading.Thread(target=_serve_commands, args=(session, app_commands.COMMANDS), daemon=True).start()
    _start_app(session)


if __name__ == "__main__":
    main()
