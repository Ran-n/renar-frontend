#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:19.732461
Revised: 2026/12/07 16:22:45.806660

The web server's memory per visitor: after a warm-up of 10 sessions, 100 more
sessions (each signing in, opening Home, the Library and a title, then closing
its tab) grow the server by less than 50 MB in all. A visitor who leaves must
give back what their session took.

Runs against its own web server, so the sessions of other tests don't count,
and its own browser, since it takes longer than one page deadline. Slow: run it
with `pytest -m ui tests/integration/test_web_memory.py`.

Pixel coordinates (1280x800, see test_e2e_episodes.py): login username
(639,423), password (639,481), submit (639,559), skip tour (52,628), dismiss
the email banner (1240,678), Library nav (128,745), first Library card
(224,490).
"""

import logging
import uuid

import httpx
import psutil
import pytest

from .conftest import TEST_PASSWORD, register_and_login, web_pid, web_server

_log = logging.getLogger("tests.web_memory")

# 110 visits take about ten minutes: over the usual page deadline
pytestmark = [pytest.mark.ui, pytest.mark.page_deadline(1800)]

_WARM_UP_SESSIONS = 10
_MEASURED_SESSIONS = 100
_GROWTH_LIMIT_MB = 50


def _private_mb(pid: int) -> float:
    """Private memory of the web server: the launcher and the Python process it starts."""
    root = psutil.Process(pid)
    total = 0
    for proc in (root, *root.children(recursive=True)):
        info = proc.memory_full_info()
        total += getattr(info, "private", info.uss)
    return total / (1024 * 1024)


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x: int, y: int, text: str) -> None:
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _one_visit(browser, web_url: str, backend_url: str) -> None:  # noqa: PLR0915 until BACKLOG B63 splits it
    """A new visitor: own account with one title, signs in, opens Home, the
    Library and the title, and closes the tab."""
    from api_client import ApiClient  # tests/conftest.py puts src/renar_frontend on sys.path

    api = ApiClient(base_url=backend_url)
    username = register_and_login(api, backend_url, f"mem_{uuid.uuid4().hex[:10]}")
    api.create_media({"media_type": "film", "title": f"Memory Film {username}", "status": "want_to_watch"})
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark")
    try:
        page = context.new_page()
        page.goto(web_url)
        # 60 s, not 20: in a whole `-m ui` run one visit in a hundred stalled past 20 s on a
        # busy machine (the others took 1.5 s). This test measures memory, not speed.
        page.wait_for_selector("flt-glass-pane", state="attached", timeout=60000)
        page.wait_for_function("document.title === 'Renar'", timeout=20000)
        page.wait_for_timeout(1000)
        _fill(page, 639, 423, username)
        _fill(page, 639, 481, TEST_PASSWORD)
        page.mouse.click(639, 559)  # log in: Home opens
        page.wait_for_timeout(2000)
        page.mouse.click(52, 628)  # skip the welcome tour
        page.wait_for_timeout(500)
        page.mouse.click(1240, 678)  # dismiss the email banner
        page.mouse.click(128, 745)  # Library
        page.wait_for_timeout(1500)
        page.mouse.click(224, 490)  # the title
        page.wait_for_timeout(1500)
    finally:
        context.close()
        api.logout()


def test_visitors_who_leave_give_their_memory_back(live_backend, browser):
    # pytest-playwright's browser: a second sync_playwright() can't start once the
    # plugin's session-wide one runs (the other ui tests start it)
    with web_server(live_backend) as web_url:
        pid = web_pid(web_url)
        for _ in range(_WARM_UP_SESSIONS):
            _one_visit(browser, web_url, live_backend)
        httpx.get(web_url, timeout=10)  # the server still answers
        after_warm_up = _private_mb(pid)
        for _ in range(_MEASURED_SESSIONS):
            _one_visit(browser, web_url, live_backend)
        at_end = _private_mb(pid)
    growth = at_end - after_warm_up
    _log.info("web server: %.0f MB after warm-up, %.0f MB after %d more", after_warm_up, at_end, _MEASURED_SESSIONS)
    assert growth < _GROWTH_LIMIT_MB, (
        f"{_MEASURED_SESSIONS} visitors who left grew the web server by {growth:.0f} MB "
        f"({after_warm_up:.0f} → {at_end:.0f} MB); limit {_GROWTH_LIMIT_MB} MB"
    )
