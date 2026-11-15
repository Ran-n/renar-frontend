#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:19:59.666454
Revised: 2026/11/15 02:45:29.999573

Visual regression: screenshot a known, static screen and diff it
pixel-by-pixel against a checked-in baseline PNG (tests/integration/
visual_baselines/). Flags an unintended rendering change (broken layout,
wrong theme colors, a control silently disappearing) that no DOM-based
assertion could see, since the canvas is a Flutter surface rendered to
<canvas>/WebGL rather than real DOM (see conftest.py's `page` fixture).

Deliberately loose (default 2% differing-pixel budget): font hinting and
anti-aliasing are not bit-identical across machines/GPUs, so this catches
gross regressions, not sub-pixel rendering noise. An intentional visual
change is accepted by re-running with UPDATE_SNAPSHOTS=1, which overwrites
the baseline for review in the same diff as the change that caused it.

Screens covered:
  boot_screen    — login form before any interaction (no account needed)
  library_screen — Library tab with one seeded offline film card
  title_screen   — Title detail page for that same seeded film
  profile_screen — Profile tab for a fresh account
  stats_screen   — Stats overview tab for a fresh account (empty-state layout)
  light_theme_library_screen — Library tab, one seeded film, "Gruvbox light"
    theme (a premium-gated theme, so also exercises that the premium theme
    switch itself renders correctly, not just light-vs-dark colors)
  premium_style_screen — Premium page under an active premium account with a
    non-default ring color + username color applied

Explore is intentionally omitted: the initial view loads TMDB trending/popular
data and the plain `live_backend`/`live_web` fixtures start the backend without
a TMDB key, so the view renders an error or loading spinner that is neither
representative nor stable enough for a pixel diff. The TMDB-backed variant
(test_e2e_journey.py's `live_web_with_tmdb`) is kept separate to avoid pulling
all visual tests into TMDB network dependency.
"""

import io
import os
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageChops

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = [pytest.mark.ui, pytest.mark.visual]

_BASELINE_DIR = Path(__file__).parent / "visual_baselines"
_UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"
_MAX_DIFF_RATIO = 0.02

# Bottom-nav pixel coordinates at the fixed 1280x800 viewport.
# Five equal slots → slot centres at x = 128, 384, 640, 896, 1152; y = 745.
_NAV_LIBRARY = (128, 745)
_NAV_EXPLORE = (384, 745)
_NAV_UPCOMING = (640, 745)
_NAV_STATS = (896, 745)
_NAV_PROFILE = (1152, 745)


def _compare_to_baseline(name: str, png_bytes: bytes) -> None:
    path = _BASELINE_DIR / f"{name}.png"
    current = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if _UPDATE:
        path.parent.mkdir(parents=True, exist_ok=True)
        current.save(path)
        return
    if not path.exists():
        pytest.fail(f"no visual baseline at {path} — run with UPDATE_SNAPSHOTS=1 to create it")
    baseline = Image.open(path).convert("RGB")
    if baseline.size != current.size:
        pytest.fail(f"{name}: baseline is {baseline.size}, current screenshot is {current.size}")
    diff = ImageChops.difference(baseline, current).convert("L").point(lambda p: 255 if p else 0)
    differing = diff.histogram()[255]
    ratio = differing / (diff.width * diff.height)
    assert ratio <= _MAX_DIFF_RATIO, (
        f"{name}: {ratio:.2%} of pixels differ from the baseline (budget {_MAX_DIFF_RATIO:.0%}) — "
        f"if intentional, re-run with UPDATE_SNAPSHOTS=1"
    )


def _fill(page, x: int, y: int, text: str) -> None:
    """Click a text field, clear it, and type `text`."""
    page.mouse.click(x, y)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _login_and_skip_tour(page, live_web: str, username: str) -> None:
    """Navigate to `live_web`, log in as `username`, and dismiss the
    first-run welcome tour.  Assumes the account was pre-confirmed via the
    `_itest/confirm_email` endpoint (no email-confirmation banner will appear).
    """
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


# ---------------------------------------------------------------------------
# Boot screen — no account / no data required
# ---------------------------------------------------------------------------


def test_boot_screen_matches_baseline(page, live_web):
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    # Let any boot-time transition (splash -> login form) settle before
    # capturing — a screenshot mid-transition would never match either state.
    page.wait_for_timeout(1500)
    _compare_to_baseline("boot_screen", page.screenshot())


# ---------------------------------------------------------------------------
# Library screen — one seeded offline film card
# ---------------------------------------------------------------------------


def test_library_screen_matches_baseline(page, live_web, live_backend, api_client):
    """Library tab with a single seeded film that has no real TMDB ID, so the
    poster renders as a deterministic placeholder image (no network call, no
    TMDB dependency).  The layout is stable enough for a pixel-diff baseline."""
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": "Visual Test Film", "status": "want_to_watch"})

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_LIBRARY)
    # Wait for the grid to finish rendering (image placeholder + card text).
    page.wait_for_timeout(2500)
    _compare_to_baseline("library_screen", page.screenshot())


# ---------------------------------------------------------------------------
# Title screen — detail page of the same seeded film
# ---------------------------------------------------------------------------


def test_title_screen_matches_baseline(page, live_web, live_backend, api_client):
    """Title detail page for the seeded film.  Opened by clicking the single
    card in the Library grid (top-left slot at 224,490 in a 1280x800 viewport).
    No poster image loads (no TMDB ID), so the layout is deterministic."""
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": "Visual Test Film", "status": "want_to_watch"})

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_LIBRARY)
    page.wait_for_timeout(2500)
    page.mouse.click(224, 490)  # top-left card in the grid
    # Wait for the title view to render (tabs, rating widget, synopsis area).
    page.wait_for_timeout(2500)
    _compare_to_baseline("title_screen", page.screenshot())


# ---------------------------------------------------------------------------
# Profile screen — settings/account info for a fresh account
# ---------------------------------------------------------------------------


def test_profile_screen_matches_baseline(page, live_web, live_backend, api_client):
    """Profile tab for a freshly-registered account.  Avatar, username, and
    settings rows are all deterministic (no user-generated content beyond the
    account name itself, which is replaced by a stable fixture username)."""
    username = register_and_login(api_client, live_backend)

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(2000)
    _compare_to_baseline("profile_screen", page.screenshot())


# ---------------------------------------------------------------------------
# Stats screen — top-level overview for a fresh account (empty-state layout)
# ---------------------------------------------------------------------------


def test_stats_screen_matches_baseline(page, live_web, live_backend, api_client):
    """Stats overview for a fresh account: no watch history means the stat
    cards all render their zero/empty state.  That empty-state layout is fully
    deterministic (no TMDB data, no dynamic charts with live numbers)."""
    username = register_and_login(api_client, live_backend)

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_STATS)
    page.wait_for_timeout(2000)
    _compare_to_baseline("stats_screen", page.screenshot())


# ---------------------------------------------------------------------------
# Light theme — premium-gated, same seeded film as library_screen
# ---------------------------------------------------------------------------


def test_light_theme_library_screen_matches_baseline(page, live_web, live_backend, api_client):
    """Library tab under the "Gruvbox light" theme (premium-gated — see
    branding/themes.py's THEMES["gruvbox_light"]["premium"]). Same seeded
    film as library_screen, switched via the real Theme dialog (not a direct
    API/pref write) so this also exercises that the premium theme-switch
    flow itself renders correctly, not just that light colors exist."""
    username = register_and_login(api_client, live_backend)
    api_client.create_media({"media_type": "film", "title": "Visual Test Film", "status": "want_to_watch"})
    httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    # 592, not 544: the Social section above gained the Blocked users tile (48px)
    page.mouse.click(640, 592)  # Theme row (Profile > Appearance section)
    page.wait_for_timeout(1000)
    page.mouse.click(526, 290)  # "Gruvbox light" row in the Theme dialog
    page.wait_for_timeout(1500)

    page.mouse.click(*_NAV_LIBRARY)
    page.wait_for_timeout(2500)
    _compare_to_baseline("light_theme_library_screen", page.screenshot())


# ---------------------------------------------------------------------------
# Premium page — custom ring/username color applied
# ---------------------------------------------------------------------------


def test_premium_style_screen_matches_baseline(page, live_web, live_backend, api_client):
    """Premium page under an active premium account with a non-default ring
    color + username color already applied (set directly via the API, not
    clicked through the UI — the picking interaction itself is covered by
    test_e2e_premium.py; this baseline is about the *rendered result*, which
    needs deterministic colors, not whichever swatch a click lands on)."""
    username = register_and_login(api_client, live_backend)
    httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()
    api_client.update_premium_style(ring_color="#E91E63", name_color="#3F51B5")

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    page.mouse.click(640, 321)  # Premium tile (Profile > Premium section)
    page.wait_for_timeout(2000)
    _compare_to_baseline("premium_style_screen", page.screenshot())
