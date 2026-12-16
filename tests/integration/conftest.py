#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 14:40:13.639899
Revised: 2026/12/11 18:26:14.451723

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
import logging
import os
import socket
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from api_params import Registration

from .fake_catalog import keep_browser_offline
from .servers import LEFTOVER_PREFIX, Hooks, Server, logged_server, remove, remove_old_leftovers, temp_file, wait_ready
from .watched_browser import PAGE_DEADLINE_S, WatchedBrowser

_FRONTEND_DIR = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _FRONTEND_DIR.parent / "renar-backend"
_BACKEND_PYTHON = _BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
_WEB_EXE = _FRONTEND_DIR / ".venv" / "Scripts" / "web.exe"

_log = logging.getLogger(__name__)

TEST_PASSWORD = "IntegrationTest123!"
# prewarm.DONE_MESSAGE, kept equal by tests/test_prewarm.py
_PREWARM_DONE = "screens pre-loaded"
# Throwaway admin API token the backend test server enables through its
# ITEST_ADMIN_API_TOKEN switch (never the real ADMIN_* values) for the
# app-release upload `uv run build apk --publish` uses. The test server keeps
# ADMIN_PATH at /admin.
ITEST_ADMIN_API_TOKEN = "itest-admin-api-token"
ITEST_ADMIN_HEADERS = {"Authorization": f"Bearer {ITEST_ADMIN_API_TOKEN}"}


# Ports Chromium refuses to load (net::ERR_UNSAFE_PORT, its list in net/base/port_util.cc): a server on one of them
# can't be reached from the browser. 6000 (X11's) is the one a free-port pick hits in practice.
_BROWSER_UNSAFE_PORTS = frozenset({
    1,
    7,
    9,
    11,
    13,
    15,
    17,
    19,
    20,
    21,
    22,
    23,
    25,
    37,
    42,
    43,
    53,
    69,
    77,
    79,
    87,
    95,
    101,
    102,
    103,
    104,
    109,
    110,
    111,
    113,
    115,
    117,
    119,
    123,
    135,
    137,
    139,
    143,
    161,
    179,
    389,
    427,
    465,
    512,
    513,
    514,
    515,
    526,
    530,
    531,
    532,
    540,
    548,
    554,
    556,
    563,
    587,
    601,
    636,
    989,
    990,
    993,
    995,
    1719,
    1720,
    1723,
    2049,
    3659,
    4045,
    5060,
    5061,
    6000,
    6566,
    6665,
    6666,
    6667,
    6668,
    6669,
    6697,
    10080,
})


def _free_port() -> int:
    """A free local port a browser will load: the OS can hand out one Chromium refuses, so such a pick is retried."""
    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        if port not in _BROWSER_UNSAFE_PORTS:
            return port


@pytest.fixture(scope="session", autouse=True)
def _no_old_leftovers():
    """What killed runs left in Temp goes before this run starts."""
    removed = remove_old_leftovers()
    if removed:
        _log.info("removed %d old integration-test leftovers from Temp", len(removed))


def _drop_backend_schema(server: Server, base_url: str) -> None:
    # Drop the schema through the still-running server rather than relying
    # on its own atexit-on-CTRL_BREAK path: that was observed to exit
    # without the drop running (leaked a dozen+ renar_itest_* schemas during
    # development). A server that never came up has nothing to drop.
    if server.proc.poll() is None:
        with contextlib.suppress(httpx.TransportError):
            httpx.post(f"{base_url}/_itest/drop_schema", timeout=10)


@contextlib.contextmanager
def _backend(extra_env: dict | None = None) -> Iterator[str]:
    """A real renar-backend on an isolated schema; yields its base URL and,
    however this ends, drops the schema, stops it and removes its log."""
    if not _BACKEND_PYTHON.exists():
        pytest.skip(f"renar-backend .venv not found at {_BACKEND_PYTHON} — run `uv sync` there first")
    base_url = f"http://127.0.0.1:{_free_port()}"
    # The web server that will point at this backend gets its port now, so the backend's CORS allows it: the browser
    # loads every image (posters, cast photos, service logos) from the backend, and without this origin it refused
    # them all and only the fallback icons showed (item 53).
    web_port = _RESERVED_WEB_PORTS[base_url] = _free_port()

    def ready(server: Server) -> None:
        try:
            wait_ready(server, f"{base_url}/health")
        except RuntimeError as exc:
            pytest.fail(f"backend test server failed to start:\n{exc}")

    with logged_server(
        [str(_BACKEND_PYTHON), "-m", "renar_backend._test_server", "--port", base_url.rsplit(":", 1)[1]],
        cwd=_BACKEND_DIR,
        # ENABLE_DOCS: this instance only ever serves this test session on
        # localhost: test_contract.py needs /openapi.json to validate
        # ApiClient against the real schema.
        env={
            **os.environ,
            "ENABLE_DOCS": "true",
            "CORS_ORIGINS": json.dumps([f"http://127.0.0.1:{web_port}", f"http://localhost:{web_port}"]),
            "ITEST_ADMIN_API_TOKEN": ITEST_ADMIN_API_TOKEN,
            **(extra_env or {}),
        },
        hooks=Hooks(ready=ready, before_stop=lambda server: _drop_backend_schema(server, base_url)),
    ):
        yield base_url


@pytest.fixture(scope="session")
def live_backend():
    """Base URL of a real renar-backend instance on an isolated Postgres
    schema, torn down (schema dropped) at the end of the session."""
    with _backend() as base_url:
        yield base_url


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
    client.register(
        Registration(username=username, email=f"{username}@example.com", password=TEST_PASSWORD, accepts_terms=True)
    )
    r = httpx.post(f"{live_backend}/_itest/confirm_email/{username}", timeout=5)
    r.raise_for_status()
    assert r.json()["ok"] is True
    client.login(username, TEST_PASSWORD)
    return username


@pytest.fixture
def logged_in_client(api_client, live_backend):
    register_and_login(api_client, live_backend)
    return api_client


def _wait_prewarmed(server: Server, timeout: float = 120.0) -> None:
    """Wait until the web server has loaded every screen. Before that, a first
    visit can still wait for the disk; after it, a hold of the UI loop is a
    freeze (see no_ui_freeze)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _PREWARM_DONE in server.log_text():
            return
        time.sleep(0.3)
    pytest.fail(f"the web server didn't pre-load its screens within {timeout}s:\n{server.log_text()}")


@contextlib.contextmanager
def web_server(backend_url: str) -> Iterator[str]:  # noqa: PLR0915 until BACKLOG B63 splits it
    """A live Flet web server (this app) pointed at `backend_url`; yields its
    base URL and, however this ends, stops it and removes its log and stall
    log, keeping the stalls for the end-of-run summary."""
    if not _WEB_EXE.exists():
        pytest.skip(f"frontend web.exe not found at {_WEB_EXE} — run `uv sync` first")
    # the first web server for a backend takes the port its CORS allows; another one at the same time can't share it
    port = _RESERVED_WEB_PORTS.pop(backend_url, None) or _free_port()
    base_url = f"http://127.0.0.1:{port}"
    stall_log = temp_file(LEFTOVER_PREFIX + "stalls-", ".jsonl")
    env = {
        "RENAR_FRONTEND_PORT": str(port),
        "RENAR_API_URL": backend_url,
        "RENAR_ABUSE_GUARD_ENABLED": "false",  # Playwright hammers one IP fast enough to trip it otherwise
        "FLET_SERVER_IP": "127.0.0.1",
        # ui_responsiveness.py appends every UI-loop stall here (see no_ui_freeze)
        "RENAR_STALL_LOG": str(stall_log),
    }

    def ready(server: Server) -> None:
        server.extra_files.append(stall_log)
        try:
            wait_ready(server, base_url)
        except RuntimeError as exc:
            pytest.fail(f"web server failed to start:\n{exc}")
        _wait_prewarmed(server)
        _STALL_LOGS[base_url] = stall_log
        _WEB_PIDS[base_url] = server.proc.pid

    def keep_stalls(_server: Server) -> None:
        _WEB_PIDS.pop(base_url, None)
        if base_url in _STALL_LOGS:
            _SESSION_STALLS.extend(ui_stalls(base_url))
            del _STALL_LOGS[base_url]

    try:
        hooks = Hooks(ready=ready, after_stop=keep_stalls)
        with logged_server([str(_WEB_EXE)], cwd=_FRONTEND_DIR, env={**os.environ, **env}, hooks=hooks):
            yield base_url
    finally:
        remove(stall_log)  # when spawning itself failed, before the server owned it


# The web port each backend's CORS allows, by backend URL, until a web server takes it (see _backend).
_RESERVED_WEB_PORTS: dict[str, int] = {}

# Stall log of each running web server, by base URL (see web_server).
_STALL_LOGS: dict[str, Path] = {}

# Process id of each running web server, by base URL (see web_pid).
_WEB_PIDS: dict[str, int] = {}


def web_pid(base_url: str) -> int:
    """The process id of the web server at `base_url` (its launcher; the
    Python process serving it is a child of it)."""
    return _WEB_PIDS[base_url]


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
    names = [n for n in ("live_web", "live_web_fake_catalog") if n in request.fixturenames]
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
    with web_server(live_backend) as base_url:
        yield base_url


@pytest.fixture(scope="session")
def live_backend_fake_catalog():
    """A renar-backend whose film and series catalog (TMDB) and books (Open Library, Wikidata) answer fixed data:
    the screens of _test_tmdb.py, linked to the books of _test_upstreams.py. Offline and deterministic; the
    visual book tests and their walk-through use it, so no real TMDB key is needed."""
    with _backend({"ITEST_FAKE_TMDB": "1"}) as base_url:
        yield base_url


@pytest.fixture(scope="session")
def live_web_fake_catalog(live_backend_fake_catalog):
    """Same as `live_web`, but pointed at `live_backend_fake_catalog`."""
    with web_server(live_backend_fake_catalog) as base_url:
        yield base_url


@pytest.fixture
def fake_catalog_client(live_backend_fake_catalog):
    """An API client on `live_backend_fake_catalog`, logged out and closed at the end."""
    from api_client import ApiClient  # tests/conftest.py puts src/renar_frontend on sys.path

    client = ApiClient(base_url=live_backend_fake_catalog)
    try:
        yield client
    finally:
        client.logout()
        client.close()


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
    # a test long by design (many visits in one test) names its own with @pytest.mark.page_deadline(seconds)
    marker = request.node.get_closest_marker("page_deadline")
    seconds = marker.args[0] if marker else PAGE_DEADLINE_S
    with request.getfixturevalue("browser").deadline(seconds) as ended:
        yield
    if ended.is_set():
        pytest.fail(f"the page was still busy after {seconds} s, so its browser was ended")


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
    # Nothing a page asks for leaves the machine: see fake_catalog.keep_browser_offline.
    context.route("**/*", keep_browser_offline)
    page = context.new_page()
    yield page
    context.close()
