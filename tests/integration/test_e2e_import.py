#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/05 16:42:00.247802
Revised: 2026/12/23 16:26:56.829366

E2E coverage for the Import flow (Renar-export source), driving the real
Flet web renderer with Playwright the same way test_e2e_journey.py does
(pixel-coordinate clicks against a fixed 1280x800 viewport — see
conftest.py's `page` fixture and
memory/renar-frontend-ui-verification-workflow.md for why: the canvas is a
Flutter surface, not real DOM, so role/text locators don't work here).

Unlike test_e2e_journey.py, this doesn't need TMDB — the plain offline
`live_backend`/`live_web` fixtures are used. The import file is a real
export produced by the same account through `POST /export/data` +
`GET /export/data/download` (bypassing the UI for the export half — only
the import half is under test here), so this exercises the actual
export/import round trip, not a hand-built fixture file.

The upload button opens a real browser file-select dialog even on Flet's
web canvas (Flutter's file_picker plugin drives a native `<input
type=file>` under the hood) — Playwright's `page.expect_file_chooser()`
intercepts it the same way it would for a plain HTML page, then
`chooser.set_files()` supplies the path.

This test caught a real bug during discovery (fixed 2026-09-05, see
serve_web.py): `ft.run(..., upload_dir="uploads")` is resolved against the
process's cwd, while `views/ui.py`'s `UPLOAD_DIR` constant is an absolute
path derived from `__file__`. Since tests/integration/conftest.py launches
`web.exe` with cwd=repo root (not `src/renar_frontend`), every upload
landed in `<repo root>/uploads` while the app read from
`<repo root>/src/renar_frontend/uploads` — an unhandled `FileNotFoundError`
on every single upload (Import, Premium background image, avatar). Fixed
by passing `upload_dir`/`assets_dir` as absolute paths built from
`Path(__file__).resolve().parent` instead of the bare relative strings.

Pixel coordinates discovered by screenshot iteration against a live 1280x800
Chromium + Flet session (2026-09-05). Coordinate map:

  Login form:             username (639,423), password (639,481), submit (639,559)
  Skip tour:               (52,628)
  Bottom nav Profile:      (1152,745)
  "Import" tile:           (640,682) (64px lower since the "Security" tile, 2026-12-16)
  "Renar" source card:     (582,428)
  "Choose export file" upload button (enabled, after picking a source): (640,564)
  Result screen "Import complete" checkmark: (296,94)
"""

import io
import time
from pathlib import Path

import httpx
import pytest
from PIL import Image

from .conftest import TEST_PASSWORD, register_and_login
from .visual_support import scroll_past_badges

pytestmark = [pytest.mark.ui, pytest.mark.regression]


# Size reason: over the limits until BACKLOG B63 splits it.
def _fill(page, x, y, text):
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _download_own_export(live_backend, auth_headers, tmp_path: Path) -> Path:
    r = httpx.post(f"{live_backend}/export/data", headers=auth_headers, timeout=10)
    r.raise_for_status()
    deadline = time.monotonic() + 30
    state = None
    while time.monotonic() < deadline:
        st = httpx.get(f"{live_backend}/export/data/status", headers=auth_headers, timeout=10).json()
        state = st.get("state")
        if state in ("ready", "failed"):
            break
        time.sleep(1)
    assert state == "ready", f"expected the seed export to reach 'ready' within 30s, last state: {state!r}"

    dl = httpx.get(f"{live_backend}/export/data/download", headers=auth_headers, timeout=20)
    dl.raise_for_status()
    export_path = tmp_path / "sample_export.7z"
    export_path.write_bytes(dl.content)
    return export_path


def test_import_renar_export_recognizes_existing_library_entry(page, live_web, live_backend, api_client, tmp_path):
    """Uploading a Renar export of the account's own current library through
    the Import UI completes successfully and correctly recognizes every
    entry as already present (skipped, not duplicated).

    Assertions: GET /import/status shows kind='renar', finished, no error,
    and summary.library_skipped == 1 (the one seeded film) with
    library_entries == 0 (nothing new added) — proof the import actually
    ran end-to-end against the real backend, not just that the UI showed a
    generic success screen.
    """
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"title": "Heat", "media_type": "film", "status": "completed", "rating": 8})
    auth_headers = {"Authorization": f"Bearer {api_client.token}"}

    export_path = _download_own_export(live_backend, auth_headers, tmp_path)

    _import_export_in_ui(page, live_web, username, export_path)
    st = _wait_for_import(page, live_backend, auth_headers)
    _assert_self_reimport(st)

    page.wait_for_timeout(1000)  # let the UI's own poll loop repaint the result screen before this final check
    # the "Import complete" checkmark badge (amber circle) — confirms the UI
    # actually repainted the result screen, not just that the backend finished
    assert _pixel(page, 296, 94) == (210, 160, 46), "expected the amber 'Import complete' checkmark badge to render"


# Size reason: over the limits until BACKLOG B63 splits it.
def _import_export_in_ui(page, live_web, username, export_path):
    """Sign in, skip the welcome tour, open Profile → Import and choose the Renar export file."""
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

    page.mouse.click(640, 682)  # Import tile
    page.wait_for_timeout(2000)

    page.mouse.click(582, 428)  # Renar source card
    page.wait_for_timeout(500)

    with page.expect_file_chooser(timeout=10000) as fc_info:
        page.mouse.click(640, 564)  # Choose export file
    fc_info.value.set_files(str(export_path))


def _wait_for_import(page, live_backend, auth_headers):
    """Poll the import status for up to 30 seconds; returns the last status read.

    Waits with page.wait_for_timeout, never time.sleep: every browser request goes through the page's route
    (fake_catalog.keep_browser_offline), which sync Playwright only answers while it runs, so a sleep held the
    browser's upload of the chosen file until the poll had given up."""
    deadline = time.monotonic() + 30
    st = None
    while time.monotonic() < deadline:
        st = httpx.get(f"{live_backend}/import/status", headers=auth_headers, timeout=10).json()
        # "Never run" also reports finished=True (its idle default) — wait
        # for a real `kind` to show up before trusting `finished`, otherwise
        # the loop exits on the very first poll, before the upload/import
        # actually started.
        if st.get("kind") and st.get("finished"):
            break
        page.wait_for_timeout(1000)
    return st


def _assert_self_reimport(st):
    """The import ran, finished without error, and recognized the one seeded film as already present."""
    assert st is not None and st.get("kind") is not None, f"import never started: {st!r}"
    assert st.get("finished") is True, f"import never finished: {st!r}"
    assert st.get("error") is None, f"import failed: {st.get('error')!r}"
    assert st.get("kind") == "renar"
    summary = st.get("summary") or {}
    assert summary.get("library_skipped") == 1, f"expected the seeded film recognized as already-present: {summary!r}"
    assert summary.get("library_entries") == 0, f"expected no new entries added on a self-reimport: {summary!r}"


def _pixel(page, x, y):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel((x, y))
