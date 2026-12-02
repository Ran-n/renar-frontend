#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.764381
Revised: 2026/11/30 08:44:09.183773

Tests for views/next_episode.py: marking the next episode from Home and the
library.
"""

from unittest.mock import MagicMock

import pytest

from api_client import ApiClient
from api_params import EpisodeKey, EpisodeWrite
from views.next_episode import is_caught_up, mark_next_episode_watched

SHOW = {
    "id": 7,
    "media_type": "tv_show",
    "status": "watching",
    "episodes_watched": 9,
    "total_episodes": 10,
    "next_season": 1,
    "next_episode": 10,
}


def _api(status="watching", watched=10):
    api = MagicMock(spec=ApiClient)
    api.set_episode.return_value = {"item_status": status, "item_episodes_watched": watched}
    api.get_media.return_value = {"stored": True}
    api.update_media.return_value = {"patched": True}
    return api


def test_marks_the_episode_and_returns_the_stored_item():
    api = _api()
    assert mark_next_episode_watched(api, SHOW) == {"stored": True}
    api.set_episode.assert_called_once_with(EpisodeKey(7, 1, 10), EpisodeWrite(watched=True))
    api.update_media.assert_not_called()


def test_the_server_alone_finishes_a_show():
    """Regression: the last known episode sent "completed", airing or not."""
    api = _api(status="completed")
    mark_next_episode_watched(api, SHOW)
    api.update_media.assert_not_called()


def test_progress_typed_in_by_hand_survives_the_recount():
    api = _api(watched=1)
    assert mark_next_episode_watched(api, SHOW) == {"patched": True}
    api.update_media.assert_called_once_with(7, {"episodes_watched": 10})


def test_an_episode_that_was_already_marked_changes_nothing_else():
    api = _api(watched=9)
    mark_next_episode_watched(api, SHOW)
    api.update_media.assert_not_called()


@pytest.mark.parametrize(("after", "expected"), [("paused", {"status": "watching"}), ("completed", None)])
def test_a_paused_show_is_resumed_unless_it_just_finished(after, expected):
    api = _api(status=after)
    mark_next_episode_watched(api, {**SHOW, "status": "paused"})
    if expected:
        api.update_media.assert_called_once_with(7, expected)
    else:
        api.update_media.assert_not_called()


@pytest.mark.parametrize(
    ("item", "payload"),
    [
        ({"status": "watching"}, {"episodes_watched": 10}),
        ({"status": "paused"}, {"episodes_watched": 10, "status": "watching"}),
        ({"episodes_watched": 10}, {"episodes_watched": 10}),
        ({"episodes_watched": None, "total_episodes": None}, {"episodes_watched": 1}),
    ],
)
def test_without_a_known_next_episode_only_the_counter_moves(item, payload):
    api = _api()
    mark_next_episode_watched(api, {**SHOW, "next_season": None, "next_episode": None, **item})
    api.update_media.assert_called_once_with(7, payload)
    api.set_episode.assert_not_called()


BY_HAND = {**SHOW, "next_season": None, "next_episode": None}


@pytest.mark.parametrize("show_status", ["Ended", "Canceled"])
@pytest.mark.parametrize("status", ["watching", "paused"])
def test_the_last_episode_of_an_ended_show_finishes_it(show_status, status):
    """Regression: it stayed "In progress" for good."""
    api = _api()
    mark_next_episode_watched(api, {**BY_HAND, "show_status": show_status, "status": status})
    api.update_media.assert_called_once_with(7, {"episodes_watched": 10, "status": "completed"})


@pytest.mark.parametrize(
    "item",
    [
        {"show_status": "Ended", "episodes_watched": 3},
        {"show_status": "Ended", "total_episodes": None},
        {"show_status": "Returning Series"},
        {"show_status": None},
    ],
)
def test_no_other_show_is_finished_by_counting(item):
    api = _api()
    mark_next_episode_watched(api, {**BY_HAND, **item})
    assert "status" not in api.update_media.call_args.args[1]


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        ({"episodes_watched": 10}, True),
        ({"episodes_watched": 9}, False),
        ({"episodes_watched": 10, "status": "completed"}, False),
        ({"episodes_watched": 10, "total_episodes": None}, False),
        ({"episodes_watched": 10, "next_season": 2, "next_episode": 1}, False),
        ({"episodes_watched": None}, False),
    ],
)
def test_caught_up(item, expected):
    assert is_caught_up({**BY_HAND, **item}) is expected


@pytest.mark.parametrize(
    ("item", "payload"),
    [
        ({"show_status": "Ended"}, {"episodes_watched": 10, "status": "completed"}),
        ({"show_status": "Canceled", "status": "paused"}, {"episodes_watched": 10, "status": "completed"}),
        ({"show_status": "Returning Series"}, {"episodes_watched": 10}),
        ({"show_status": "Ended", "episodes_watched": 8}, {"episodes_watched": 9}),
        (
            {"show_status": "Ended", "episodes_watched": 10, "status": "watching"},
            {"episodes_watched": 10, "status": "completed"},
        ),
    ],
)
def test_a_count_by_hand_that_reaches_the_end_finishes_the_show(item, payload):
    """Regression: an ended show counted up to 9 of 10 stayed "In progress"."""
    api = _api(watched=1, status=item.get("status", "watching"))
    mark_next_episode_watched(api, {**SHOW, **item})
    api.update_media.assert_called_once_with(7, payload)
