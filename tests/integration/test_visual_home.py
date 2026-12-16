#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:42.273621
Revised: 2026/12/11 16:55:42.273621

Visual baselines of the top-level screens other than Library, Profile and Stats (test_visual.py): Home, Explore,
Upcoming, Social and Notifications, each in dark and light (home_{look}, explore_{look}, upcoming_{look},
social_{look}, notifications_{look}). The accounts are premium and signed in on the fake catalog, so Explore shows
fixed films and no request leaves the test machine; Home and Notifications carry one seeded item each, Upcoming and
Social show their empty states, which is what those screens show to a new account.
"""

import httpx
import pytest

from .visual_support import Screen, Site, shot_screen

pytestmark = [pytest.mark.ui, pytest.mark.visual]

LOOKS = ["dark", "light"]


def _seed_watching_film(client, _backend, _username) -> None:
    client.create_media({"media_type": "film", "title": "Visual Test Film", "status": "watching"})


def _seed_notification(_client, backend, username) -> None:
    httpx.post(f"{backend}/_itest/seed_notification/{username}", timeout=5).raise_for_status()


HOME = Screen("/home", "home", _seed_watching_film)
EXPLORE = Screen("/explore", "explore")
UPCOMING = Screen("/upcoming", "upcoming")
SOCIAL = Screen("/social", "social")
NOTIFICATIONS = Screen("/notifications", "notifications", _seed_notification)


@pytest.fixture(params=LOOKS)
def site(request, live_web_fake_catalog, live_backend_fake_catalog, fake_catalog_client) -> Site:
    return Site(live_web_fake_catalog, live_backend_fake_catalog, fake_catalog_client, request.param)


def test_home_matches_baseline(page, site: Site):
    """Home with one film in progress."""
    shot_screen(page, site, HOME)


def test_explore_matches_baseline(page, site: Site):
    """Explore's Trending list: the fixed films of the fake catalog."""
    shot_screen(page, site, EXPLORE)


def test_upcoming_matches_baseline(page, site: Site):
    """Upcoming's empty state: nothing is tracked yet, so no date enters the picture."""
    shot_screen(page, site, UPCOMING)


def test_social_matches_baseline(page, site: Site):
    """Social's Feed tab for an account that follows nobody."""
    shot_screen(page, site, SOCIAL)


def test_notifications_matches_baseline(page, site: Site):
    """Notifications with one seeded new-episode notice."""
    shot_screen(page, site, NOTIFICATIONS)
