#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 08:08:16.620015
Revised: 2026/12/14 18:41:26.558888

Tests for views/title/episode_watch_handlers.py: the watch buttons act on the episode their snapshot was drawn for
(`EpisodeSnapshot.here`), never on whichever episode the screen shows by the time the handler runs.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from api_client import ApiError
from api_params import EpisodeKey, EpisodeWrite
from i18n import tr
from views.title import episode_watch_handlers as handlers_mod
from views.title.episode_state import EpisodeSnapshot, Position, watched_index
from views.ui import api_error_message

PAST_AIR_DATE = "2020-01-01"
WATCHED_1_1 = {"season": 1, "episode": 1, "rating": None, "rewatch_count": 0}
WATCHED_1_2 = {"season": 1, "episode": 2, "rating": None, "rewatch_count": 0}


def _screen(*, on_screen, watched_all):
    """A screen showing episode 1×02, with `on_screen` as its own watch and `watched_all` as the whole watch list."""
    return SimpleNamespace(
        page=SimpleNamespace(_renar_lang="en", route="/episode"),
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


class TestAfterTheChangeTheScreenMustStillBeTheEpisodePage:
    def test_leaving_the_episode_screen_saves_the_change_but_draws_and_asks_nothing(self):
        screen = _screen(on_screen=None, watched_all={})
        screen.page.route = "/library"
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), None), _SAVING)
        with patch.object(handlers_mod, "open_earlier_gap") as earlier:
            handlers.toggle(None)
        screen.api.set_episode.assert_called_once_with(EpisodeKey(55, 1, 1), EpisodeWrite(watched=True))
        screen.repaint.assert_not_called()
        earlier.assert_not_called()

    def test_marking_on_the_episode_page_repaints_and_offers_the_earlier_gap(self):
        screen = _screen(on_screen=None, watched_all={})
        screen.episode = 1  # the drawn episode is the one on screen
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), None), _SAVING)
        with patch.object(handlers_mod, "open_earlier_gap") as earlier:
            handlers.toggle(None)
        screen.repaint.assert_called_once_with()
        earlier.assert_called_once()


def _inline_run_action(page, api, action, *, on_success, **_kwargs):
    """Stands in for ui.run_action: runs the request and its success callback at once."""
    action()
    on_success()


class TestOffTheEpisodeScreenNothingIsDrawnOrSaid:
    def test_undo_rewatch_saves_without_repaint_or_notice(self):
        rewatched = {"season": 1, "episode": 1, "rating": None, "rewatch_count": 2}
        screen = _screen(on_screen=None, watched_all={(1, 1): rewatched})
        screen.page.route = "/library"
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), rewatched), _SAVING)
        handlers.toggle(None)
        screen.api.undo_rewatch.assert_called_once_with(55, 1, 1)
        screen.set_watch.assert_called_once()
        screen.repaint.assert_not_called()
        screen.notify.assert_not_called()

    def test_rating_saves_without_repaint_on_another_screen(self):
        screen = _screen(on_screen=None, watched_all={})
        screen.page.route = "/library"
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), None), _SAVING)
        with (
            patch.object(handlers_mod, "open_rating_dialog") as open_dialog,
            patch.object(handlers_mod, "run_action", _inline_run_action),
        ):
            handlers.rate(None)
            open_dialog.call_args.kwargs["on_save"](4)
        screen.api.set_episode.assert_called_once()
        screen.set_watch.assert_called_once()
        screen.refresh_ep_ratings.assert_not_called()
        screen.repaint.assert_not_called()

    def test_rewatch_saves_without_repaint_on_another_screen(self):
        screen = _screen(on_screen=None, watched_all={})
        screen.page.route = "/library"
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), None), _SAVING)
        handlers.rewatch(None)
        screen.api.rewatch.assert_called_once_with(55, 1, 1)
        screen.set_watch.assert_called_once()
        screen.repaint.assert_not_called()


def _saving_that_reports(screen):
    """Stands in for SingleAction: a failed call reaches the screen's notice as api_error_message words it."""

    def run(action, on_success, *_args, **_kwargs):
        try:
            action()
        except ApiError as err:
            screen.notify(api_error_message(err, tr(screen.page)), error=True)
            return
        on_success()

    return SimpleNamespace(run=run)


class TestUndoRewatchRefusalIsSaid:
    def test_no_rewatch_left_to_undo_is_said_in_words(self):
        rewatched = {"season": 1, "episode": 1, "rating": None, "rewatch_count": 2}
        screen = _screen(on_screen=None, watched_all={(1, 1): rewatched})
        screen.api.undo_rewatch.side_effect = ApiError(404, "No rewatch to undo")
        handlers = handlers_mod.build_handlers(screen, _snap(Position(1, 1), rewatched), _saving_that_reports(screen))
        handlers.toggle(None)
        screen.notify.assert_called_once_with("There is no rewatch to undo.", error=True)
