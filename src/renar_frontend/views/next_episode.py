#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.139747
Revised: 2026/11/30 08:43:37.937328

"Mark the next episode watched", as Home's card and the library's menu do it
without opening the show.

The episode itself is marked (the same write as on the show's screen), so the
watch gets its history row and counts in the stats, and the server alone
decides when a show is finished: a still-airing one never is. Only a count kept
by hand, which the server's recount doesn't know, finishes an ended show here.
"""

from api_client import ApiClient
from api_params import EpisodeKey, EpisodeWrite
from media_labels import SHOW_ENDED_STATUSES


def mark_next_episode_watched(api: ApiClient, item: dict) -> dict:
    """Mark `item`'s next episode and return the item as it now stands."""
    season, episode = item.get("next_season"), item.get("next_episode")
    if season is None or episode is None:
        return api.update_media(item["id"], _counted_by_hand(item))
    summary = api.set_episode(EpisodeKey(item["id"], season, episode), EpisodeWrite(watched=True))
    changes = _kept_progress(item, summary)
    return api.update_media(item["id"], changes) if changes else api.get_media(item["id"])


def is_caught_up(item: dict) -> bool:
    """Whether a show counted by hand stands at its last known episode without
    being finished: more may come, and marking another one changes nothing."""
    total = item.get("total_episodes")
    unknown_next = item.get("next_season") is None or item.get("next_episode") is None
    at_the_end = bool(total) and (item.get("episodes_watched") or 0) >= total
    return unknown_next and at_the_end and item.get("status") != "completed"


def _one_more(item: dict) -> dict:
    """The counter raised by one, up to the total; reaching it finishes a show
    that has ended."""
    watched = (item.get("episodes_watched") or 0) + 1
    total = item.get("total_episodes")
    changes: dict = {"episodes_watched": min(watched, total or watched)}
    if total and watched >= total and item.get("show_status") in SHOW_ENDED_STATUSES:
        changes["status"] = "completed"
    return changes


def _counted_by_hand(item: dict) -> dict:
    """One more episode on the counter, for a show whose episodes aren't known."""
    changes = _one_more(item)
    if item.get("status") in ("want_to_watch", "paused"):
        changes.setdefault("status", "watching")
    return changes


def _kept_progress(item: dict, summary: dict) -> dict:
    """What marking one episode must not lose. The server recounts progress
    from the marked episodes alone, so a count typed in by hand would fall to
    1; and it leaves a paused show paused."""
    changes: dict = {}
    if summary["item_episodes_watched"] < (item.get("episodes_watched") or 0):
        changes = _one_more(item)
    if item.get("status") == "paused" and summary["item_status"] == "paused":
        changes.setdefault("status", "watching")
    return changes
