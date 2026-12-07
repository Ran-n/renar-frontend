#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:19:59.666454
Revised: 2026/12/07 16:22:45.733561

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
  profile_about_dark / profile_about_light — Profile scrolled to its About
    section (Breren mark, author, license, third-party licenses, report a problem)
  premium_style_screen — Premium page under an active premium account with a
    non-default ring color + username color applied
  film_watch_date_{dark,light,eo_360} — a finished film's page with its watch
    date line (item 52): dark, "Gruvbox light", and Esperanto at 360 px
  episode_watch_date_{dark,light,eo_360} — the same line on an episode's page
    (TMDB-backed: skipped without a TMDB key), compared on the band around the
    watch controls only, since the still and photos load at their own pace
  film_watch_place_{closed,open}_{dark,light,eo_360} — the place chip beside
    that line (item 53), closed and opened in the page

Explore is intentionally omitted: the initial view loads TMDB trending/popular
data and the plain `live_backend`/`live_web` fixtures start the backend without
a TMDB key, so the view renders an error or loading spinner that is neither
representative nor stable enough for a pixel diff. The TMDB-backed variant
(test_e2e_journey.py's `live_web_with_tmdb`) is kept separate to avoid pulling
all visual tests into TMDB network dependency.
"""

import io
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageChops

from api_client import ApiClient
from api_params import EpisodeKey, PremiumStyle, WatchPlaceKey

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


def _settled_png(page, seconds: float = 10) -> bytes:
    """The screenshot once two frames in a row match: a screen still loading its images under load is not the state
    the baseline shows."""
    deadline = time.monotonic() + seconds
    previous = page.screenshot()
    while time.monotonic() < deadline:
        page.wait_for_timeout(500)
        current = page.screenshot()
        if current == previous:
            return current
        previous = current
    return previous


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


# Size reason: over the limits until BACKLOG B63 splits it.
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
    _compare_to_baseline("light_theme_library_screen", _settled_png(page))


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
    api_client.update_premium_style(PremiumStyle(ring_color="#E91E63", name_color="#3F51B5"))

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


# ---------------------------------------------------------------------------
# Profile → About — the end of the Profile list, dark and light
# ---------------------------------------------------------------------------


def _scroll_profile_to_about(page) -> None:
    """Scroll Profile to its end, where the About section is."""
    page.mouse.move(640, 400)
    for _ in range(25):
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(120)
    page.wait_for_timeout(800)


def test_profile_about_dark_matches_baseline(page, live_web, live_backend, api_client):
    """Profile scrolled to the About section for a fresh account in the default
    dark theme: the Breren mark (dark copy), the author, the license, the
    third-party licenses and Report a problem rows."""
    username = register_and_login(api_client, live_backend)

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    _scroll_profile_to_about(page)
    _compare_to_baseline("profile_about_dark", page.screenshot())


def test_profile_about_light_matches_baseline(page, live_web, live_backend, api_client):
    """The same About section under "Gruvbox light" (premium, picked in the real
    Theme dialog): the Breren mark switches to the light copy."""
    username = register_and_login(api_client, live_backend)
    httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()

    _login_and_skip_tour(page, live_web, username)
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    page.mouse.click(640, 592)  # Theme row (Profile > Appearance section)
    page.wait_for_timeout(1000)
    page.mouse.click(526, 290)  # "Gruvbox light" row in the Theme dialog
    page.wait_for_timeout(1500)

    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    _scroll_profile_to_about(page)
    _compare_to_baseline("profile_about_light", page.screenshot())


# ---------------------------------------------------------------------------
# Watch date line (item 52) — a finished film's and an episode's page, dark,
# light, and Esperanto (the longest labels) at the 360 px minimum width
# ---------------------------------------------------------------------------

# A fixed moment on a fixed clock, so the line reads the same on every machine: "Watched 02 Mar 2015 21:40".
_DATED = datetime(2015, 3, 2, 21, 40, tzinfo=timezone(timedelta(hours=1)))
# Around the episode page's watch controls and date line: the still and guest photos above and below load from
# TMDB at their own pace, so only this band is compared.
_EPISODE_CONTROLS = {"x": 0, "y": 390, "width": 640, "height": 120}


def _switch_to_light_theme(page) -> None:
    """Profile > Theme > "Gruvbox light", through the real dialog (the account must be premium)."""
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    page.mouse.move(640, 400)
    for _ in range(3):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    page.mouse.click(640, 592)  # Theme row (Profile > Appearance section)
    page.wait_for_timeout(1000)
    page.mouse.click(526, 290)  # "Gruvbox light" row in the Theme dialog
    page.wait_for_timeout(1500)


def _open_first_title(page, wait_ms: int = 2500) -> None:
    page.mouse.click(*_NAV_LIBRARY)
    page.wait_for_timeout(2500)
    page.mouse.click(224, 490)  # the only card
    page.wait_for_timeout(wait_ms)


def _prepare(live_backend, client, look: str) -> str:
    """Account, language and theme for `look` ("dark", "light" or "eo_360"); logs in and returns the username."""
    username = register_and_login(client, live_backend)
    if look == "light":
        httpx.post(f"{live_backend}/_itest/set_premium/{username}", timeout=5).raise_for_status()
    return username


def _switch_to_esperanto(page) -> None:
    """Profile > Language > "Esperanto", through the real dialog (coordinates as in test_e2e_language.py)."""
    page.mouse.click(*_NAV_PROFILE)
    page.wait_for_timeout(1500)
    page.mouse.move(640, 400)
    for _ in range(7):
        page.mouse.wheel(0, 150)
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    page.mouse.click(640, 576)  # Language tile
    page.wait_for_timeout(1000)
    page.mouse.click(600, 510)  # "Esperanto" row
    page.wait_for_timeout(2000)


# Size reason: over the limits until BACKLOG B63 splits it.
def _show_in_look(page, live_web, username, look: str) -> None:
    _login_and_skip_tour(page, live_web, username)
    if look == "light":
        _switch_to_light_theme(page)
    if look == "eo_360":
        _switch_to_esperanto(page)


@pytest.mark.parametrize("look", ["dark", "light", "eo_360"])
def test_film_watch_date_matches_baseline(page, live_web, live_backend, api_client, look):
    """A finished film's page with its dated watch under the controls."""
    username = _prepare(live_backend, api_client, look)
    film = api_client.create_media({"media_type": "film", "title": "Dated Film", "status": "completed"})
    api_client.set_watch_date(film["id"], _DATED)

    _show_in_look(page, live_web, username, look)
    _open_first_title(page)
    if look == "eo_360":
        page.set_viewport_size({"width": 360, "height": 800})
        page.wait_for_timeout(1500)
    shot = _settled_png(page)
    assert _ink_in_band(shot, top=398, bottom=418) > 200, "no date line drawn under the watch controls"
    _compare_to_baseline(f"film_watch_date_{look}", shot)


@pytest.mark.parametrize("look", ["dark", "light", "eo_360"])
def test_episode_watch_date_matches_baseline(page, live_web_with_tmdb, live_backend_with_tmdb, look):
    """An episode's page (TMDB-backed): its check, rate and rewatch buttons and the date line under them."""
    client = ApiClient(base_url=live_backend_with_tmdb)
    try:
        username = _prepare(live_backend_with_tmdb, client, look)
        show = client.create_media({
            "media_type": "tv_show",
            "title": "Succession",
            "tmdb_id": 76331,
            "status": "watching",
        })
        client.set_episode(EpisodeKey(show["id"], 1, 1))
        client.set_watch_date(show["id"], _DATED, 1, 1)

        _show_in_look(page, live_web_with_tmdb, username, look)
        _open_first_title(page, wait_ms=8000)
        page.mouse.wheel(0, -9999)
        page.wait_for_timeout(300)
        for _ in range(5):
            page.mouse.wheel(0, 150)
            page.wait_for_timeout(100)
        page.wait_for_timeout(500)
        page.mouse.click(400, 283)  # episode 1's row
        page.wait_for_timeout(5000)
        if look == "eo_360":
            page.set_viewport_size({"width": 360, "height": 800})
            page.wait_for_timeout(1500)
        clip = {**_EPISODE_CONTROLS, "width": 360} if look == "eo_360" else _EPISODE_CONTROLS
        _compare_to_baseline(f"episode_watch_date_{look}", page.screenshot(clip=clip))
    finally:
        client.logout()
        client.close()


def _ink_in_band(png: bytes, top: int, bottom: int) -> int:
    """How many pixels of the band differ from the page background (read at the bottom-left corner)."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    background = image.getpixel((4, image.height - 4))
    band = image.crop((0, top, image.width, bottom))
    diff = ImageChops.difference(band, Image.new("RGB", band.size, background)).convert("L")
    return diff.point(lambda p: 255 if p > 40 else 0).histogram()[255]


@pytest.mark.parametrize("opened", [False, True], ids=["closed", "open"])
@pytest.mark.parametrize("look", ["dark", "light", "eo_360"])
def test_film_watch_place_matches_baseline(page, live_web, live_backend, api_client, look, opened):
    """Item 53: the place chip beside a finished film's date ("Cinema"), closed
    and open. Offline there is no TMDB, so the open choices show the five places
    and "Could not load the services" with "Try again": the state a server
    without TMDB gives. The chip (250,407) is opened at 1280 px, before a
    360 px look narrows the window."""
    username = _prepare(live_backend, api_client, look)
    film = api_client.create_media({"media_type": "film", "title": "Placed Film", "status": "completed"})
    api_client.set_watch_date(film["id"], _DATED)
    api_client.set_watch_place(film["id"], WatchPlaceKey("cinema"))

    _show_in_look(page, live_web, username, look)
    _open_first_title(page)
    if opened:
        page.mouse.click(250, 407)
        page.wait_for_timeout(3000)
    if look == "eo_360":
        page.set_viewport_size({"width": 360, "height": 800})
        page.wait_for_timeout(1500)
    shot = _settled_png(page)
    assert _ink_in_band(shot, top=398, bottom=418) > 200, "no date line and place chip drawn under the controls"
    state = "open" if opened else "closed"
    _compare_to_baseline(f"film_watch_place_{state}_{look}", shot)
