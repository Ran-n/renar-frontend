#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:08:16.620015
Revised: 2026/11/30 08:44:03.666441

Tests for views/title/episode_watch_handlers.py: the watch buttons act on the episode their snapshot was drawn for
(`EpisodeSnapshot.here`), never on whichever episode the screen shows by the time the handler runs.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from api_params import EpisodeKey, EpisodeWrite
from views.title import episode_watch_handlers as handlers_mod
from views.title.episode_state import EpisodeSnapshot, Position, watched_index

PAST_AIR_DATE = "2020-01-01"
WATCHED_1_1 = {"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}
WATCHED_1_2 = {"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}


def _screen(*, on_screen, watched_all):
    """A screen showing episode 1×02, with `on_screen` as its own watch and `watched_all` as the whole watch list."""
    return SimpleNamespace(
        page=SimpleNamespace(_renar_lang="en"),
        api=MagicMock(),
        show=SimpleNamespace(item_id=55),
        season=1,
        episode=2,
        state={"watch": on_screen, "watched_all": watched_all},
        set_watch=MagicMock(),
        repaint=MagicMock(),
        notify=MagicMock(),
        refresh_ep_ratings=MagicMock(),
    )


def _snap(here: Position, watch: dict | None) -> EpisodeSnapshot:
    return EpisodeSnapshot(here=here, ep={"name": "Pilot", "air_date": PAST_AIR_DATE}, watch=watch, comments=None)


def _run_inline(action, on_success):
    """Stands in for SingleAction: runs the request and its success callback at once."""
    action()
    on_success()


_SAVING = SimpleNamespace(run=_run_inline)


class TestToggleActsOnTheDrawnEpisode:
    def test_unmarks_the_drawn_episode_even_when_another_episode_is_on_screen_unwatched(self):
        screen = _screen(on_screen=None, watched_all={(1, 1): WATCHED_1_1})
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), WATCHED_1_1), _SAVING)
        handlers.toggle(None)
        screen.api.set_episode.assert_called_once_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=False))

    def test_marks_the_drawn_episode_even_when_another_episode_is_on_screen_watched(self):
        screen = _screen(on_screen=WATCHED_1_2, watched_all={(1, 2): WATCHED_1_2})
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), None), _SAVING)
        handlers.toggle(None)
        screen.api.set_episode.assert_called_once_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=True))

    def test_undoes_a_rewatch_of_the_drawn_episode_not_the_one_on_screen(self):
        rewatched = {"season": 1, "episode": 1, "rating": None, "rewatch_count": 2}
        screen = _screen(on_screen=None, watched_all={(1, 1): rewatched})
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), rewatched), _SAVING)
        handlers.toggle(None)
        screen.api.undo_rewatch.assert_called_once_with(55, 1, 1)
        screen.api.set_episode.assert_not_called()


class TestRateDefaultsToTheDrawnEpisode:
    def test_the_rating_dialog_starts_from_the_drawn_episodes_rating(self):
        rated = {"season": 1, "episode": 1, "rating": 70, "rewatch_count": 0}
        screen = _screen(on_screen={**WATCHED_1_2, "rating": 20}, watched_all={(1, 1): rated, (1, 2): {"rating": 20}})
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), rated), _SAVING)
        with patch.object(handlers_mod, "open_rating_dialog") as open_dialog:
            handlers.rate(None)
        assert open_dialog.call_args.args[2] == 70


class TestWatchedIndex:
    def test_keys_each_record_by_season_and_episode_and_looks_up_with_plain_tuples(self):
        index = watched_index([WATCHED_1_1, WATCHED_1_2])
        assert index[(1, 2)] is WATCHED_1_2
        assert index.get((2, 1)) is None

    def test_an_empty_list_gives_an_empty_index(self):
        assert watched_index([]) == {}
