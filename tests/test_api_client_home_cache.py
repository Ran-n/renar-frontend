#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:43:22.729198
Revised: 2026/12/14 19:12:10.995990

Every write that changes what Home or the stats show drops their cached copies once it succeeds, so a tap is never
repainted from the state before it (an episode marked twice, a card left on its old state).
A write that fails keeps the cache: nothing changed on the server.
"""

from datetime import UTC, datetime

import pytest
from test_api_client_endpoints import make_client, stub

from api_client import ApiError
from api_params import BulkEpisodes, EpisodeKey, EpisodeWrite, WatchPlaceKey

MOMENT = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)

# every write that changes an episode, season, watch, status, rating or Home artwork, with the call that makes it
WRITES = [
    ("set_episode", lambda api: api.set_episode(EpisodeKey(1, 2, 3), EpisodeWrite(watched=True, rating=8))),
    ("bulk_episodes", lambda api: api.bulk_episodes(BulkEpisodes(1, 2, [1, 2, 3]))),
    ("set_season_rating", lambda api: api.set_season_rating(1, 2, 88)),
    ("clear_season_rating", lambda api: api.clear_season_rating(1, 2)),
    ("rewatch", lambda api: api.rewatch(1, season=1, episode=2)),
    ("undo_rewatch", lambda api: api.undo_rewatch(1)),
    ("delete_rewatch_event", lambda api: api.delete_rewatch_event(1, 99)),
    ("rate_watch_event", lambda api: api.rate_watch_event(1, 99, 8)),
    ("set_watch_date", lambda api: api.set_watch_date(1, MOMENT, season=1, episode=2)),
    ("set_watch_event_date", lambda api: api.set_watch_event_date(1, 99, MOMENT)),
    ("set_watch_place", lambda api: api.set_watch_place(1, WatchPlaceKey("cinema"))),
    ("set_watch_event_place", lambda api: api.set_watch_event_place(1, 99, WatchPlaceKey())),
    ("create_media", lambda api: api.create_media({"title": "Heat", "media_type": "film"})),
    ("update_media", lambda api: api.update_media(1, {"status": "completed"})),
    ("delete_media", lambda api: api.delete_media(1)),
    ("set_custom_poster", lambda api: api.set_custom_poster(1, image_b64="aGk=")),
    ("clear_custom_poster", lambda api: api.clear_custom_poster(1)),
    ("set_custom_backdrop", lambda api: api.set_custom_backdrop(1, artwork_id="tmdb-42")),
    ("clear_custom_backdrop", lambda api: api.clear_custom_backdrop(1)),
]
WRITE_IDS = [name for name, _ in WRITES]


def _seeded():
    api = make_client()
    api.cache_set_changed("home", ["home rows"])
    api.cache_set_changed("stats", ["stats"])
    return api


@pytest.mark.parametrize(("name", "write"), WRITES, ids=WRITE_IDS)
def test_a_successful_write_drops_the_cached_home_and_stats(name, write):
    api = _seeded()
    stub(api, 200, body={})
    write(api)
    assert api.cache_get("home") is None
    assert api.cache_get("stats") is None


@pytest.mark.parametrize(("name", "write"), WRITES, ids=WRITE_IDS)
def test_a_failed_write_keeps_the_cached_home_and_stats(name, write):
    api = _seeded()
    stub(api, 500, text="The server is busy, please try again")
    with pytest.raises(ApiError):
        write(api)
    assert api.cache_get("home") == ["home rows"]
    assert api.cache_get("stats") == ["stats"]


def test_a_read_keeps_the_cached_home():
    api = _seeded()
    stub(api, 200, body={"items": []})
    api.list_episodes(1)
    assert api.cache_get("home") == ["home rows"]
