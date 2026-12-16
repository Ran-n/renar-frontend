#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:42.495554
Revised: 2026/12/11 16:55:42.495554

Visual baselines of the six Stats sub-views, each in dark and light (stats_activity_{look}, stats_shows_{look},
stats_ratings_{look}, stats_genres_{look}, stats_ranking_{look}, stats_diary_{look}). Premium accounts on the fake
catalog. Activity, shows, ratings and genres show their empty states; the Diary carries one film watched on a fixed
date, so its day list shows content without any date that moves with the calendar.
"""

from datetime import datetime, timedelta, timezone

import pytest

from .visual_support import Screen, Site, shot_screen

pytestmark = [pytest.mark.ui, pytest.mark.visual]

LOOKS = ["dark", "light"]
# A fixed moment, so the Diary's day list is the same on every day the test runs.
_WATCHED = datetime(2015, 3, 2, 21, 40, tzinfo=timezone(timedelta(hours=1)))


def _seed_dated_film(client, _backend, _username) -> None:
    film = client.create_media({"media_type": "film", "title": "Diary Film", "status": "completed"})
    client.set_watch_date(film["id"], _WATCHED)


ACTIVITY = Screen("/stats/activity", "stats_activity")
SHOWS = Screen("/stats/shows", "stats_shows")
RATINGS = Screen("/stats/ratings", "stats_ratings")
GENRES = Screen("/stats/genres", "stats_genres")
# The rank ("#N", "of N") counts every account in the test schema, so it moves with the tests that ran before: left out.
RANKING = Screen("/stats/ranking", "stats_ranking", ignore=((560, 130, 720, 215),))
DIARY = Screen("/stats/diary", "stats_diary", _seed_dated_film)


@pytest.fixture(params=LOOKS)
def site(request, live_web_fake_catalog, live_backend_fake_catalog, fake_catalog_client) -> Site:
    return Site(live_web_fake_catalog, live_backend_fake_catalog, fake_catalog_client, request.param)


def test_activity_matches_baseline(page, site: Site):
    """Activity: the four zero cards (episodes, days, current and longest streak)."""
    shot_screen(page, site, ACTIVITY)


def test_shows_matches_baseline(page, site: Site):
    """Most watched shows before any show is watched."""
    shot_screen(page, site, SHOWS)


def test_ratings_matches_baseline(page, site: Site):
    """Ratings before any rating: the average and the total cards at zero."""
    shot_screen(page, site, RATINGS)


def test_genres_matches_baseline(page, site: Site):
    """Genres before anything is watched."""
    shot_screen(page, site, GENRES)


def test_ranking_matches_baseline(page, site: Site):
    """Ranking for a premium account."""
    shot_screen(page, site, RANKING)


def test_diary_matches_baseline(page, site: Site):
    """Diary with one film watched on the fixed date."""
    shot_screen(page, site, DIARY)
