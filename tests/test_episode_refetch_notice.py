#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 03:44:02.477966
Revised: 2026/12/14 03:44:11.485599

When the refetch after an episode's history change or new watch fails, the badges, the date line or the community
average on screen are not the server's any more: the reader is told once, but only while that episode is still the one
on the page (views/title/episode_history.py and EpisodeScreen.refresh_ep_ratings).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from test_episode_view import _watched_view

from views.title import episode_history
from views.title.episode_screen import EpisodeScreen
from views.title.episode_state import Position

WATCH_NOTICE = "Could not load what you have watched"
GRADES_NOTICE = "Could not load episode grades"


def _screen(route: str = "/episode", season: int = 1, episode: int = 2) -> SimpleNamespace:
    api = MagicMock()
    api.list_episodes.side_effect = RuntimeError("network error")
    return SimpleNamespace(
        page=SimpleNamespace(route=route, _renar_lang="en"),
        api=api,
        show=SimpleNamespace(item_id=55, title_id=1),
        season=season,
        episode=episode,
        state={"watch": None, "watched_all": {}},
        set_watch=MagicMock(),
        notify=MagicMock(),
        repaint=MagicMock(),
    )


def _ratings_screen(route: str = "/episode", season: int = 1, episode: int = 2) -> SimpleNamespace:
    api = MagicMock()
    api.episode_ratings.side_effect = RuntimeError("network error")
    return SimpleNamespace(
        page=SimpleNamespace(route=route, _renar_lang="en"),
        api=api,
        show=SimpleNamespace(title_id=1),
        season=season,
        episode=episode,
        state={"ep_ratings": {"average": 7.0, "count": 3}},
        notify=MagicMock(),
    )


class TestRefetchAfterAWatchChange:
    def test_a_failed_refresh_of_the_episode_on_screen_is_said_once(self):
        screen = _screen()
        episode_history.refresh_watch(screen, Position(1, 2))
        screen.notify.assert_called_once_with(WATCH_NOTICE, error=True)

    def test_a_failed_refresh_after_the_reader_left_the_episode_is_not_shown(self):
        screen = _screen(route="/title")
        episode_history.refresh_watch(screen, Position(1, 2))
        screen.notify.assert_not_called()

    def test_a_failed_refresh_for_an_episode_no_longer_on_screen_is_not_shown(self):
        screen = _screen(season=1, episode=3)
        episode_history.refresh_watch(screen, Position(1, 2))
        screen.notify.assert_not_called()

    def test_a_failed_date_read_of_a_new_watch_is_said_once(self):
        screen = _screen()
        episode_history.date_new_watch(screen, Position(1, 2))
        screen.notify.assert_called_once_with(WATCH_NOTICE, error=True)

    def test_a_failed_date_read_after_the_reader_left_the_episode_is_not_shown(self):
        screen = _screen(route="/title")
        episode_history.date_new_watch(screen, Position(1, 2))
        screen.notify.assert_not_called()


class TestRefetchOfTheCommunityAverage:
    def test_a_failed_refresh_of_the_episode_on_screen_is_said_once(self):
        screen = _ratings_screen()
        EpisodeScreen.refresh_ep_ratings(screen, Position(1, 2))
        screen.notify.assert_called_once_with(GRADES_NOTICE, error=True)
        assert screen.state["ep_ratings"] == {"average": 7.0, "count": 3}

    def test_a_failed_refresh_after_the_reader_left_the_episode_is_not_shown(self):
        screen = _ratings_screen(route="/title")
        EpisodeScreen.refresh_ep_ratings(screen, Position(1, 2))
        screen.notify.assert_not_called()

    def test_a_failed_refresh_for_another_episode_is_not_shown(self):
        screen = _ratings_screen(episode=3)
        EpisodeScreen.refresh_ep_ratings(screen, Position(1, 2))
        screen.notify.assert_not_called()

    def test_a_caller_that_has_already_said_so_silences_the_refresh(self):
        screen = _ratings_screen()
        EpisodeScreen.refresh_ep_ratings(screen, Position(1, 2), quiet=True)
        screen.notify.assert_not_called()


class TestOneNoticePerHistoryChange:
    def test_both_refetches_failing_after_a_rating_change_say_one_thing(self):
        notifier = MagicMock()
        captured = {}

        def fake_open_rating(*args, **kwargs):
            captured["on_changed"] = args[6]

        with (
            patch("views.title.episode_screen.make_notifier", return_value=notifier),
            patch("views.title.episode_history.open_rating_history_dialog", side_effect=fake_open_rating),
        ):
            _view, _page, api, action_row = _watched_view(rewatch_count=1)
            action_row.controls[1].on_long_press(None)
            assert "on_changed" in captured
            api.list_episodes.side_effect = Exception("network error")
            api.episode_ratings.side_effect = Exception("network error")
            captured["on_changed"]({"rating": 8})
        notifier.assert_called_once_with(WATCH_NOTICE, error=True)
