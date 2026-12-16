#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 17:19:59.666454
Revised: 2026/12/14 18:36:47.008708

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

Every screen has a dark and a light baseline (`<screen>_dark`, `<screen>_light`). Signed-in screens get light from
the premium "Gruvbox light" theme (visual_support.use_light_theme); the signed-out ones follow the OS scheme
(test_visual_signed_out.py). The modules:
  test_visual.py          — Library, title, Profile, Stats, Premium style, Profile → About, the About story page
  test_visual_watch.py    — a finished film's and an episode's watch date and place (item 52, 53)
  test_visual_signed_out.py — sign-in, sign-up and the first-login welcome tour
  test_visual_home.py     — Home, Explore, Upcoming, Social, Notifications
  test_visual_account.py  — Import, Export, Edit profile, Legal, Licence, Themes builder
  test_visual_stats.py    — the six Stats sub-views (activity, shows, ratings, genres, ranking, diary)
  test_e2e_authenticator.py / test_e2e_username_check.py / test_e2e_books.py keep their own baselines.

Explore is covered by test_visual_home.py on the fake catalog (fixed screens, no network), not on the live backend,
whose initial view loads TMDB data that is neither stable nor offline.
"""

import pytest

from api_params import PremiumStyle

from .conftest import register_and_login
from .visual_baseline import compare_to_baseline, settled_png
from .visual_support import (
    NAV_LIBRARY,
    NAV_PROFILE,
    NAV_STATS,
    login_and_skip_tour,
    open_route,
    premium_account,
    scroll_profile_to_about,
    sign_in_for_look,
    use_light_theme,
)

pytestmark = [pytest.mark.ui, pytest.mark.visual]

LOOKS = ["dark", "light"]


def _account(live_backend, api_client, look: str) -> str:
    """A fresh account, premium for the light look; returns its username."""
    username = register_and_login(api_client, live_backend)
    if look == "light":
        premium_account(live_backend, username)
    return username


def _seed_film(api_client) -> None:
    api_client.create_media({"media_type": "film", "title": "Visual Test Film", "status": "want_to_watch"})


@pytest.mark.parametrize("look", LOOKS)
def test_library_screen_matches_baseline(page, live_web, live_backend, api_client, look):
    """Library tab with a single seeded film that has no real TMDB ID, so the poster renders as a deterministic
    placeholder image (no network call, no TMDB dependency)."""
    sign_in_for_look(page, live_web, _account(live_backend, api_client, look), look=look)
    _seed_film(api_client)
    page.mouse.click(*NAV_LIBRARY)
    page.wait_for_timeout(2500)
    compare_to_baseline(f"library_{look}", settled_png(page))


@pytest.mark.parametrize("look", LOOKS)
def test_title_screen_matches_baseline(page, live_web, live_backend, api_client, look):
    """Title detail page for the seeded film, opened from the top-left card of the Library grid."""
    sign_in_for_look(page, live_web, _account(live_backend, api_client, look), look=look)
    _seed_film(api_client)
    page.mouse.click(*NAV_LIBRARY)
    page.wait_for_timeout(2500)
    page.mouse.click(224, 490)  # top-left card in the grid
    page.wait_for_timeout(2500)
    compare_to_baseline(f"title_{look}", settled_png(page))


@pytest.mark.parametrize("look", LOOKS)
def test_profile_screen_matches_baseline(page, live_web, live_backend, api_client, look):
    """Profile tab for a freshly-registered account (the account name is a stable fixture name)."""
    sign_in_for_look(page, live_web, _account(live_backend, api_client, look), look=look)
    page.mouse.click(*NAV_PROFILE)
    page.wait_for_timeout(2000)
    compare_to_baseline(f"profile_{look}", page.screenshot())


@pytest.mark.parametrize("look", LOOKS)
def test_stats_screen_matches_baseline(page, live_web, live_backend, api_client, look):
    """Stats overview for a fresh account: the zero/empty layout of every card."""
    sign_in_for_look(page, live_web, _account(live_backend, api_client, look), look=look)
    page.mouse.click(*NAV_STATS)
    page.wait_for_timeout(2000)
    compare_to_baseline(f"stats_{look}", page.screenshot())


@pytest.mark.parametrize("look", LOOKS)
def test_premium_style_screen_matches_baseline(page, live_web, live_backend, api_client, look):
    """Premium page under an active premium account with a non-default ring colour and username colour, set directly
    through the API (the picking interaction is covered by test_e2e_premium.py; this is the rendered result)."""
    username = register_and_login(api_client, live_backend)
    premium_account(live_backend, username)
    api_client.update_premium_style(PremiumStyle(ring_color="#E91E63", name_color="#3F51B5"))
    login_and_skip_tour(page, live_web, username)
    if look == "light":
        use_light_theme(page)
    open_route(page, live_web, "/premium")  # by route: Profile's rows move with every section added to it
    compare_to_baseline(f"premium_style_{look}", settled_png(page))


@pytest.mark.parametrize("look", LOOKS)
def test_profile_about_matches_baseline(page, live_web, live_backend, api_client, look):
    """Profile scrolled to the About section: the Breren mark (the copy of the look), the author, the licence, the
    third-party licences and Report a problem rows."""
    sign_in_for_look(page, live_web, _account(live_backend, api_client, look), look=look)
    page.mouse.click(*NAV_PROFILE)
    page.wait_for_timeout(1500)
    scroll_profile_to_about(page)
    compare_to_baseline(f"profile_about_{look}", page.screenshot())


@pytest.mark.parametrize("look", LOOKS)
def test_about_story_matches_baseline(page, live_web, live_backend, api_client, look):
    """Profile → About → the story page: the name and its etymology, then the mark's meaning (the point, the line, the
    rings and the otherworld note), each scrolled into view."""
    sign_in_for_look(page, live_web, _account(live_backend, api_client, look), look=look)
    open_route(page, live_web, "/about")
    page.mouse.move(640, 400)
    for name, wheel in (("name", 250), ("mark", 1550)):
        page.mouse.wheel(0, wheel)
        compare_to_baseline(f"about_{name}_{look}", settled_png(page))
