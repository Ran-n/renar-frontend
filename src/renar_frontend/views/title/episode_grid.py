#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.680778
Revised: 2026/11/30 08:43:45.701519

Gathers a whole show's episode grades for the episode-grade share card
(share_grid_card.build_episode_grid_card), from the source the user picked at
share time: their own grades, Renar's community average, or TMDB's.
"""
# File-size reason: functions over the clean-code limits (`load_episode_grid` (6 params)) until the split
# planned in BACKLOG.md B36 lands.

import logging
from concurrent.futures import ThreadPoolExecutor

from api_client import ApiClient
from views.title.episode_state import watched_index

_log = logging.getLogger(__name__)

SOURCE_OWN = "own"
SOURCE_RENAR = "renar"
SOURCE_TMDB = "tmdb"
# season lists are fetched side by side, a few at a time: a long show has
# dozens, and one after another would keep the user waiting on each
_MAX_PARALLEL = 4


def grades_grid(
    season_episodes: list[tuple[int, list[dict]]], grades: dict[tuple[int, int], int | float | None]
) -> list[tuple[int, list[int | float | None]]]:
    """The card's `(season number, grades in episode order)` list: one entry
    per episode the catalog lists, None where `grades` has nothing for it.
    Seasons with no episodes at all are left out (nothing to draw)."""
    return [
        (number, [grades.get((number, ep["episode"])) for ep in sorted(episodes, key=lambda ep: ep["episode"])])
        for number, episodes in season_episodes
        if episodes
    ]


def load_episode_grid(
    api: ApiClient,
    *,
    tmdb_id: int,
    item_id: int | None,
    season_numbers: list[int],
    source: str,
    lang: str,
) -> list[tuple[int, list[int | float | None]]]:
    """Fetch every season's episode list (in parallel) plus the grades of
    `source`, and shape them for the card. Blocking: call off the UI
    thread. Raises whatever the API raises: a grid with a season silently
    missing would misrepresent the show, so a failed fetch fails the card."""
    with ThreadPoolExecutor(max_workers=_MAX_PARALLEL) as pool:
        futures = [pool.submit(api.tmdb_season, tmdb_id, number, lang) for number in season_numbers]
        season_episodes = [(number, fut.result() or []) for number, fut in zip(season_numbers, futures, strict=True)]
    if source == SOURCE_TMDB:
        grades = {
            (number, ep["episode"]): ep.get("vote_average") or None  # TMDB sends 0 for "no votes"
            for number, episodes in season_episodes
            for ep in episodes
        }
    elif source == SOURCE_RENAR:
        grades = {(r["season"], r["episode"]): r["average"] for r in api.show_episode_ratings(tmdb_id)}
    elif source == SOURCE_OWN:
        if item_id is None:
            raise ValueError("own grades need a library entry")
        grades = {key: w.get("rating") for key, w in watched_index(api.list_episodes(item_id)["watched"]).items()}
    else:
        raise ValueError(f"unknown grade source {source!r}")
    return grades_grid(season_episodes, grades)
