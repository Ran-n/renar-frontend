#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 14:40:13.639899
Revised: 2026/11/24 09:15:49.545112

Fixtures for integration tests: a live renar-backend instance (isolated
Postgres schema, real HTTP) for ApiClient-level tests, and — for `ui`-marked
tests — a live Flet web server pointed at that backend, driven headlessly
with Playwright.

Needs a sibling `../renar-backend` checkout with its own `.venv` (`uv sync`
there first) and a reachable local Postgres (see the `reska` scratch
account docs) — tests here `pytest.skip`/fail loudly rather than silently
passing when either is missing.
"""

import contextlib
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import TextIO

import httpx
import pytest

from .watched_browser import PAGE_DEADLINE_S, WatchedBrowser

_FRONTEND_DIR = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _FRONTEND_DIR.parent / "renar-backend"
_BACKEND_PYTHON = _BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
_WEB_EXE = _FRONTEND_DIR / ".venv" / "Scripts" / "web.exe"

TEST_PASSWORD = "IntegrationTest123!"
# prewarm.DONE_MESSAGE, kept equal by tests/test_prewarm.py
_PREWARM_DONE = "screens pre-loaded"
# Throwaway admin API token the backend test server enables through its
# ITEST_ADMIN_API_TOKEN switch (never the real ADMIN_* values) for the
# app-release upload `uv run build apk --publish` uses. The test server keeps
# ADMIN_PATH at /admin.
ITEST_ADMIN_API_TOKEN = "itest-admin-api-token"
ITEST_ADMIN_HEADERS = {"Authorization": f"Bearer {ITEST_ADMIN_API_TOKEN}"}


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _temp_file(prefix: str, suffix: str) -> Path:
    """A new temp file with no handle left open: Windows refuses to delete a
    file mkstemp's own handle still holds."""
    handle, path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
    os.close(handle)
    return Path(path)


def _spawn_logged(args: list[str], cwd: Path, env: dict) -> tuple[subprocess.Popen, Path, TextIO]:
    """subprocess.Popen with output going to a real file, not stdout=PIPE.

    A pipe handle here is inheritable, and Playwright spawns Chromium later
    in the same process tree — the inherited pipe was observed to make
    Chromium's GPU process lose its WebGL context and never recover (the
    Flet canvas hung on its loading spinner forever, no console error).
    Redirecting to a file instead of a pipe made it boot every time.

    Returns the open log file handle too: Windows won't let the caller
    unlink log_path while this process still holds it open, so the caller
    must close() it (after the process has exited) before unlinking."""
    log_path = _temp_file("renar-itest-", ".log")
    log_file = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        args,
        cwd=cwd,
        env=env,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        close_fds=True,
    )
    return proc, log_path, log_file


# A server that dies fails at once; this only bounds a slow one. A cold start
# on a busy disk took over 30 s here (3 s warm).
_START_TIMEOUT_S = 120.0


def _wait_ready(proc: subprocess.Popen, url: str, log_path: Path, timeout: float = _START_TIMEOUT_S) -> None:
    """Poll `url` until it answers, or fail fast (with captured output) the
    moment the process exits — a dead process would otherwise just make the
    poll loop retry connection-refused until the full timeout elapses."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"process exited early (code {proc.returncode}):\n{log_path.read_text()}")
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.3)
    proc.kill()
    raise RuntimeError(f"{url} never became ready within {timeout}s:\n{log_path.read_text()}")


def _stop_gracefully(proc: subprocess.Popen, timeout: float = 8.0) -> None:
    """CTRL_BREAK (not terminate()/SIGKILL) so the child gets a chance at an
    orderly uvicorn shutdown — schema cleanup for the backend test server is
    handled separately (see live_backend), not relied on here."""
    if proc.poll() is not None:
        return
    proc.send_signal(signal.CTRL_BREAK_EVENT)
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _start_backend(extra_env: dict | None = None):
    if not _BACKEND_PYTHON.exists():
        pytest.skip(f"renar-backend .venv not found at {_BACKEND_PYTHON} — run `uv sync` there first")

    port = _free_port()
    proc, log_path, log_file = _spawn_logged(
        [str(_BACKEND_PYTHON), "-m", "renar_backend._test_server", "--port", str(port)],
        cwd=_BACKEND_DIR,
        # ENABLE_DOCS: this instance only ever serves this test session on
        # localhost — test_contract.py needs /openapi.json to validate
        # ApiClient against the real schema.
        env={
            **os.environ,
            "ENABLE_DOCS": "true",
            "ITEST_ADMIN_API_TOKEN": ITEST_ADMIN_API_TOKEN,
            **(extra_env or {}),
        },
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_ready(proc, f"{base_url}/health", log_path)
    except RuntimeError as exc:
        pytest.fail(f"backend test server failed to start:\n{exc}")
    return proc, log_path, log_file, base_url


def _stop_backend(proc, log_path, log_file, base_url: str) -> None:
    # Drop the schema through the still-running server rather than relying
    # on its own atexit-on-CTRL_BREAK path: that was observed to exit
    # without the drop running (leaked a dozen+ renar_itest_* schemas during
    # development).
    with contextlib.suppress(httpx.TransportError):
        httpx.post(f"{base_url}/_itest/drop_schema", timeout=10)
    _stop_gracefully(proc)
    log_file.close()
    # Best-effort: on Windows the exited child's own handle to this file can
    # take a moment longer to release than proc.wait() to return, and this
    # is a scratch temp file either way — not worth failing the test over.
    with contextlib.suppress(PermissionError):
        log_path.unlink(missing_ok=True)


def _read_tmdb_key() -> str | None:
    """Real TMDB_API_KEY from the sibling renar-backend's own `.env`, if any.

    Used only by `live_backend_with_tmdb` (test_e2e_journey.py's
    Explore search-and-add step needs actual TMDB results) — every other
    integration test uses the plain `live_backend` instead, which stays
    fully offline (see `_test_server.py`'s `setdefault("TMDB_API_KEY", "")`)
    so the rest of the suite doesn't depend on network access or TMDB rate
    limits."""
    from dotenv import dotenv_values

    return dotenv_values(_BACKEND_DIR / ".env").get("TMDB_API_KEY") or None


@pytest.fixture(scope="session")
def live_backend():
    """Base URL of a real renar-backend instance on an isolated Postgres
    schema, torn down (schema dropped) at the end of the session."""
    proc, log_path, log_file, base_url = _start_backend()
    yield base_url
    _stop_backend(proc, log_path, log_file, base_url)


@pytest.fixture(scope="session")
def live_backend_with_tmdb():
    """Same as `live_backend`, but with a real TMDB_API_KEY passed through —
    a separate backend instance (own port, own Postgres schema), not a
    variant of the shared one, so the rest of the suite never makes a real
    network call just because this fixture exists."""
    key = _read_tmdb_key()
    if not key:
        pytest.skip("no TMDB_API_KEY in renar-backend/.env — skipping the TMDB-backed E2E journey")
    proc, log_path, log_file, base_url = _start_backend({"TMDB_API_KEY": key})
    yield base_url
    _stop_backend(proc, log_path, log_file, base_url)


@pytest.fixture
def api_client(live_backend):
    """Fresh ApiClient per test, pointed at the live backend."""
    from api_client import ApiClient  # tests/conftest.py puts src/renar_frontend on sys.path

    client = ApiClient(base_url=live_backend)
    yield client
    client.logout()


def register_and_login(client, live_backend: str, username: str | None = None) -> str:
    """Register a fresh account, bypass real email confirmation via the
    backend test server's `_itest` endpoint, log in, and return the
    username. Each call uses a unique username so tests don't collide —
    the schema is shared for the whole session, not reset per test."""
    username = username or f"itest_{uuid.uuid4().hex[:10]}"
    client.register(username=username, email=f"{username}@example.com", password=TEST_PASSWORD, accepts_terms=True)
    r = httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5)
    r.raise_for_status()
    assert r.json()["ok"] is True
    client.login(username, TEST_PASSWORD)
    return username


@pytest.fixture
def logged_in_client(api_client, live_backend):
    register_and_login(api_client, live_backend)
    return api_client


def _wait_prewarmed(log_path: Path, timeout: float = 120.0) -> None:
    """Wait until the web server has loaded every screen. Before that, a first
    visit can still wait for the disk; after it, a hold of the UI loop is a
    freeze (see no_ui_freeze)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _PREWARM_DONE in log_path.read_text(encoding="utf-8", errors="replace"):
            return
        time.sleep(0.3)
    pytest.fail(f"the web server didn't pre-load its screens within {timeout}s:\n{log_path.read_text()}")


def _start_web(backend_url: str):
    if not _WEB_EXE.exists():
        pytest.skip(f"frontend web.exe not found at {_WEB_EXE} — run `uv sync` first")

    port = _free_port()
    stall_log = _temp_file("renar-itest-stalls-", ".jsonl")
    env = {
        "RENAR_FRONTEND_PORT": str(port),
        "RENAR_API_URL": backend_url,
        "RENAR_ABUSE_GUARD_ENABLED": "false",  # Playwright hammers one IP fast enough to trip it otherwise
        "FLET_SERVER_IP": "127.0.0.1",
        # ui_responsiveness.py appends every UI-loop stall here (see no_ui_freeze)
        "RENAR_STALL_LOG": str(stall_log),
    }
    proc, log_path, log_file = _spawn_logged([str(_WEB_EXE)], cwd=_FRONTEND_DIR, env={**os.environ, **env})
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_ready(proc, base_url, log_path)
    except RuntimeError as exc:
        pytest.fail(f"web server failed to start:\n{exc}")
    _wait_prewarmed(log_path)
    _STALL_LOGS[base_url] = stall_log
    return proc, log_path, log_file, base_url


def _stop_web(proc, log_path, log_file, base_url: str) -> None:
    _stop_gracefully(proc)
    log_file.close()
    with contextlib.suppress(PermissionError):
        log_path.unlink(missing_ok=True)
    _SESSION_STALLS.extend(ui_stalls(base_url))
    with contextlib.suppress(PermissionError):
        _STALL_LOGS.pop(base_url).unlink(missing_ok=True)


# Stall log of each running web server, by base URL (see _start_web).
_STALL_LOGS: dict[str, Path] = {}

# Every stall of the web servers already stopped, for the end-of-run summary.
_SESSION_STALLS: list[dict] = []


def pytest_terminal_summary(terminalreporter):
    """List the run's longest UI-loop holds, passing or not: a hold creeping
    up toward the limit shows here before it starts failing tests."""
    if not _SESSION_STALLS:
        return
    terminalreporter.section("UI loop holds (250 ms and over)")
    for stall in sorted(_SESSION_STALLS, key=lambda stall: -stall["ms"])[:10]:
        when = "startup" if stall.get("startup") else "in use "
        terminalreporter.write_line(f"{stall['ms']:>6} ms  {when}  {' > '.join(stall['stack'][-5:])}")


# The longest the app's UI loop may be held during any browser-driven test.
# While it is held nothing is drawn and no tap is handled, so a full second on
# a desktop is a freeze on any device. test_e2e_responsiveness.py holds the
# app's busiest paths to a much tighter budget.
UI_FREEZE_LIMIT_MS = 1000


def ui_stalls(base_url: str) -> list[dict]:
    """Every UI-loop stall the web server at `base_url` has logged so far."""
    path = _STALL_LOGS[base_url]
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture(autouse=True)
def no_ui_freeze(request):
    """Fail any browser-driven test during which the app froze.

    Applies to every test that uses a live web server, so a change that
    brings back a long hold of the UI loop fails whichever test walks
    through it, not only the dedicated responsiveness test.
    """
    names = [n for n in ("live_web", "live_web_with_tmdb") if n in request.fixturenames]
    if not names:
        yield
        return
    base_urls = [request.getfixturevalue(n) for n in names]
    before = {url: len(ui_stalls(url)) for url in base_urls}
    yield
    frozen = [
        stall
        for url in base_urls
        for stall in ui_stalls(url)[before[url] :]
        # a cold process loading its first screen is startup, not a freeze in use
        if stall["ms"] > UI_FREEZE_LIMIT_MS and not stall.get("startup")
    ]
    if frozen:
        worst = max(frozen, key=lambda stall: stall["ms"])
        pytest.fail(
            f"the app's UI loop was held for {worst['ms']} ms (limit {UI_FREEZE_LIMIT_MS} ms) in: "
            + " > ".join(worst["stack"])
        )


@pytest.fixture(scope="session")
def live_web(live_backend):
    """Base URL of a live Flet web server (this app) pointed at `live_backend`."""
    proc, log_path, log_file, base_url = _start_web(live_backend)
    yield base_url
    _stop_web(proc, log_path, log_file, base_url)


@pytest.fixture(scope="session")
def live_web_with_tmdb(live_backend_with_tmdb):
    """Same as `live_web`, but pointed at `live_backend_with_tmdb` — real
    TMDB results, for test_e2e_journey.py's Explore search-and-add step."""
    proc, log_path, log_file, base_url = _start_web(live_backend_with_tmdb)
    yield base_url
    _stop_web(proc, log_path, log_file, base_url)


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = WatchedBrowser(p.chromium.launch)
        yield browser
        browser.close()


@pytest.fixture(autouse=True)
def page_deadline(request):
    """Fail a browser-driven test whose page stops answering, instead of
    leaving the whole run waiting for it."""
    if "browser" not in request.fixturenames:
        yield
        return
    with request.getfixturevalue("browser").deadline(PAGE_DEADLINE_S) as ended:
        yield
    if ended.is_set():
        pytest.fail(f"the page was still busy after {PAGE_DEADLINE_S} s, so its browser was ended")


@pytest.fixture
def page(browser):
    # The Flet web canvas is a Flutter surface, not real DOM — role/text
    # locators mostly fail (elements resolve to flt-semantics-placeholder,
    # positioned off in a hidden a11y layer). A fixed viewport keeps
    # pixel-coordinate clicks reproducible across runs/machines.
    # The colour scheme is pinned too: signed-out screens follow the OS
    # light/dark (branding/themes.py), and headless Chromium reports light
    # by default, so pixel expectations would otherwise depend on the
    # browser's default. Tests of the light look ask for it explicitly
    # (see test_e2e_signed_out_themes.py).
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark")
    page = context.new_page()
    yield page
    context.close()
