#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:34:24.469461
Revised: 2026/12/23 16:26:56.756702

E2E coverage for the "Export your data" flow, driving the real Flet web
renderer with Playwright the same way test_e2e_journey.py does
(pixel-coordinate clicks against a fixed 1280x800 viewport — see
conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used.

The Download button calls Flet's `FilePicker.save_file()` — on web this
triggers a real browser download, which Playwright's `page.expect_download()`
can intercept just like a native `<a download>` link; no OS-level dialog is
involved (that only happens on desktop builds, not the web renderer this
suite drives). Confirmed empirically: the downloaded file is a genuine 7z
archive (`7-zip archive data`, magic bytes verified), not a stub.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:              username (639,423), password (639,481), submit (639,559)
  Skip tour:                (52,628)
  Bottom nav Profile:       (1152,745)
  "Export your data" tile:  (640,620) (64px lower since the "Security" tile, 2026-12-16)
  Request export / Download button (same slot, swaps icon+action on state): (640,493)

/export/data/status resolved to "ready" almost immediately in this test
environment (tiny schema, no real queue backlog) — polled with a bounded
30-second timeout rather than assumed instant, since the real backend queues
this behind a worker.
"""

import time

import httpx
import pytest

from .conftest import TEST_PASSWORD, register_and_login
from .visual_support import scroll_past_badges

pytestmark = [pytest.mark.ui, pytest.mark.regression]


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def test_request_and_download_export(page, live_web, live_backend, api_client):
    """Requesting an export through the UI queues a real job on the backend,
    and once it's ready, clicking Download actually downloads a non-empty
    7z archive.
    """
    username = register_and_login(api_client, live_backend)
    auth_headers = {"Authorization": f"Bearer {api_client.token}"}

    before = httpx.get(f"{live_backend}/export/data/status", headers=auth_headers, timeout=10).json()
    assert before.get("state") == "never_requested"

    _request_export_in_ui(page, live_web, username)
    _wait_until_export_ready(live_backend, auth_headers)
    _download_and_check_archive(page)


def _request_export_in_ui(page, live_web, username):
    """Sign in, skip the welcome tour, open Profile → Export your data and request the export."""
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)

    _fill(page, 639, 423, username)
    _fill(page, 639, 481, TEST_PASSWORD)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(2000)

    page.mouse.click(52, 628)  # Skip welcome tour
    page.wait_for_timeout(1000)

    page.mouse.click(1152, 745)  # bottom nav: Profile
    page.wait_for_timeout(1500)
    scroll_past_badges(page)

    page.mouse.click(640, 620)  # Export your data tile
    page.wait_for_timeout(2000)

    page.mouse.click(640, 493)  # Request export
    page.wait_for_timeout(2000)


def _wait_until_export_ready(live_backend, auth_headers):
    """Poll the export status for up to 30 seconds and assert it reaches 'ready'."""
    deadline = time.monotonic() + 30
    state = None
    while time.monotonic() < deadline:
        st = httpx.get(f"{live_backend}/export/data/status", headers=auth_headers, timeout=10).json()
        state = st.get("state")
        if state in ("ready", "failed"):
            break
        time.sleep(1)
    assert state == "ready", f"expected the export to reach 'ready' within 30s, last state: {state!r}"


def _download_and_check_archive(page):
    """Click Download and assert the file is a 7z archive."""
    page.wait_for_timeout(2000)  # let the poll_status() loop's own next tick repaint the Download button

    with page.expect_download(timeout=10000) as dl_info:
        page.mouse.click(640, 493)  # now "Download"
    download = dl_info.value

    assert download.suggested_filename.endswith(".7z"), download.suggested_filename
    saved_path = download.path()
    assert saved_path is not None
    with open(saved_path, "rb") as f:
        header = f.read(6)
    # 7z magic number: 37 7A BC AF 27 1C
    assert header == b"7z\xbc\xaf\x27\x1c", f"downloaded file doesn't look like a 7z archive: {header!r}"
