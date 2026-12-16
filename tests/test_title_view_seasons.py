#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:39:40.856878
Revised: 2026/12/16 00:10:16.229693

Tests for views/title/title_view.py: marking seasons and whole shows, and the
states where that would lose data.
"""

from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from test_title_view import fake_page, make_api, make_show_details, make_show_item

from api_client import ApiError
from views.title.title_view import title_view

_SUMMARY = {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None}


# Size reason: over the limits until BACKLOG B63 splits it.
def _episode(season, episode, name=None, air_date="2022-01-05") -> dict:
    return {
        "season": season,
        "episode": episode,
        "name": name or f"S{season} E{episode}",
        "air_date": air_date,
        "vote_average": None,
        "vote_count": 0,
        "overview": None,
        "guest_stars": [],
    }


def _all(control, found=None) -> list:
    found = [] if found is None else found
    found.append(control)
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            _all(child, found)
    return found


class _Show:
    """A tracked show with two one-episode seasons, season 1 on screen."""

    def __init__(self, watched=(), **item):
        self.page = fake_page({"item_id": 43, "back": "/library"})
        self.api = make_api()
        total = {"total_episodes": 2, "episodes_watched": len(watched), **item}
        self.api.get_media.return_value = make_show_item(**total)
        self.api.catalog_details.return_value = make_show_details(
            seasons=[{"season": n, "name": f"Season {n}", "episode_count": 5} for n in (1, 2)]
        )
        self.api.catalog_season.side_effect = lambda _id, season, language=None, **k: [_episode(season, 1)]
        self.api.list_episodes.return_value = {
            **_SUMMARY,
            "watched": [{"season": s, "episode": e, "rating": None, "rewatch_count": rw} for s, e, rw in watched],
        }
        self.api.bulk_episodes.return_value = dict(_SUMMARY)
        self.notices: list = []
        with patch(
            "views.title.title_view.make_notifier",
            return_value=lambda text, error=False: self.notices.append((text, error)),
        ):
            self.view = title_view(self.page, self.api)

    def controls(self):
        return _all(self.view.controls[0])

    def texts(self):
        return [c.value for c in self.controls() if isinstance(c, ft.Text)]

    def button(self, *tooltips):
        return next(c for c in self.controls() if isinstance(c, ft.IconButton) and c.tooltip in tooltips)

    def has_button(self, tooltip):
        return any(isinstance(c, ft.IconButton) and c.visible and c.tooltip == tooltip for c in self.controls())

    def pick_season(self, number):
        dropdown = next(c for c in self.controls() if isinstance(c, ft.Dropdown) and c.label == "Season")
        dropdown.value = str(number)
        dropdown.on_select(MagicMock(control=dropdown))

    def hold_threads(self) -> list:
        held: list = []
        self.page.run_thread = lambda fn, *a, **k: held.append(lambda: fn(*a, **k))
        return held


class TestLatestSeasonWins:
    """Regression: the season that answered last was shown, whichever one the
    dropdown said."""

    def test_an_earlier_season_still_loading_is_dropped(self):
        show = _Show()
        held = show.hold_threads()
        show.pick_season(2)
        show.pick_season(1)
        for work in reversed(held):
            work()
        assert "S1 E1" in show.texts()
        assert "S2 E1" not in show.texts()

    def test_an_earlier_season_that_fails_leaves_the_newer_one_alone(self):
        show = _Show()
        held = show.hold_threads()
        show.pick_season(2)
        show.pick_season(1)
        held[1]()
        show.api.catalog_season.side_effect = RuntimeError("down")
        held[0]()
        assert "S1 E1" in show.texts()

    def test_marking_a_season_reloads_the_one_on_screen_by_then(self):
        show = _Show()
        show.api.bulk_episodes.side_effect = lambda *a, **k: (show.pick_season(2), dict(_SUMMARY))[1]
        show.button("Mark season watched").on_click(None)
        assert (show.api.bulk_episodes.call_args.args[0].item_id, show.api.bulk_episodes.call_args.args[0].season) == (
            43,
            1,
        )
        assert "S2 E1" in show.texts()


class TestUnmarkingAsksFirst:
    """Regression: one tap erased a season's (or a whole show's) history."""

    @pytest.mark.parametrize(
        ("tooltip", "title", "calls"),
        [
            ("Unmark season as watched", "Unmark the whole season?", 1),
            ("Unmark whole show as watched", "Unmark the whole show?", 2),
        ],
    )
    def test_nothing_is_sent_before_the_answer(self, tooltip, title, calls):
        show = _Show(watched=[(1, 1, 0), (2, 1, 0)])
        show.pick_season(1)
        show.button(tooltip).on_click(None)
        dialog = show.page._dialogs[-1]
        assert dialog.title.value == title
        show.api.bulk_episodes.assert_not_called()

        dialog.actions[-1].on_click(None)
        dialog.actions[-1].on_click(None)
        assert show.api.bulk_episodes.call_count == calls
        assert all(call.args[0].watched is False for call in show.api.bulk_episodes.call_args_list)

    def test_cancel_sends_nothing(self):
        show = _Show(watched=[(1, 1, 0), (2, 1, 0)])
        show.button("Unmark whole show as watched").on_click(None)
        show.page._dialogs[-1].actions[0].on_click(None)
        assert show.page._dialogs == []
        show.api.bulk_episodes.assert_not_called()

    def test_marking_does_not_ask(self):
        show = _Show()
        show.button("Mark season watched").on_click(None)
        assert show.page._dialogs == []
        show.api.bulk_episodes.assert_called_once()


class TestSecondTap:
    def test_two_quick_taps_undo_one_rewatch(self):
        """Regression: both taps were sent, and two rewatches were gone."""
        show = _Show(watched=[(1, 1, 2)])
        held = show.hold_threads()
        button = show.button("Tap to undo last rewatch · long-press to log another")
        button.on_click(None)
        button.on_click(None)
        assert len(held) == 1

    def test_the_button_works_again_after_a_failure(self):
        show = _Show(watched=[(1, 1, 2)])
        show.api.undo_rewatch.side_effect = RuntimeError("down")
        button = show.button("Tap to undo last rewatch · long-press to log another")
        button.on_click(None)
        button.on_click(None)
        assert show.api.undo_rewatch.call_count == 2


class TestFailedLoads:
    def test_without_the_watch_history_nothing_can_be_marked(self):
        """Regression: everything looked unwatched, and marking an episode
        again wiped the rating it had."""
        show = _Show()
        show.api.list_episodes.side_effect = RuntimeError("down")
        show.pick_season(2)
        assert ("Could not load what you have watched", True) in show.notices
        assert "S2 E1" in show.texts()
        assert not show.has_button("Mark watched")
        assert not show.has_button("Mark season watched")

    def test_an_expired_session_signs_out(self):
        show = _Show()
        show.api.list_episodes.side_effect = ApiError(401, "Could not validate credentials")
        show.pick_season(2)
        show.api.logout.assert_called_once()

    def test_failed_details_say_so_and_can_be_retried(self):
        """Regression: the Episodes section just wasn't there."""
        show = _Show()
        details = show.api.catalog_details.return_value
        show.api.catalog_details.side_effect = RuntimeError("down")
        show.view = title_view(show.page, show.api)
        assert "Could not load episodes" in show.texts()

        show.api.catalog_details.side_effect = None
        show.api.catalog_details.return_value = details
        retry = next(c for c in show.controls() if isinstance(c, ft.OutlinedButton) and c.content == "Try again")
        retry.on_click(None)
        assert "S1 E1" in show.texts()

    def test_a_show_the_catalog_has_no_entry_for_offers_the_link(self):
        """Regression: every entry has a Renar title id now, also one typed by hand, and the catalog's 404 for it
        showed "Could not load episodes" with a retry that could never work, instead of "Link to catalog"."""
        show = _Show()
        show.api.catalog_details.side_effect = ApiError(404, "Not found")
        show.api.catalog_credits.side_effect = ApiError(404, "Not found")
        show.view = title_view(show.page, show.api)
        texts = show.texts()
        assert "Could not load episodes" not in texts
        assert "This show isn't linked to the catalog, so episodes and poster are unavailable." in texts
        assert any(isinstance(c, ft.OutlinedButton) and c.content == "Link to catalog" for c in show.controls())

    def test_a_refused_status_goes_back_to_the_stored_one(self):
        """Regression: the dropdown kept the status that was never saved."""
        show = _Show()

        def status_dropdown():
            return next(c for c in show.controls() if isinstance(c, ft.Dropdown) and c.label == "Status")

        show.api.update_media.side_effect = ApiError(422, "season and episode must be given together")
        dropdown = status_dropdown()
        dropdown.value = "dropped"
        dropdown.on_select(MagicMock(control=dropdown))
        assert ("season and episode must be given together", True) in show.notices
        assert status_dropdown().value == "watching"


def test_rating_an_unwatched_episode_looks_disabled():
    show = _Show()
    rate = next(c for c in show.controls() if isinstance(c, ft.Container) and c.disabled and c.tooltip == "Rate")
    assert rate.opacity == 0.4


def test_dates_and_runtime_are_written_for_people():
    show = _Show()
    assert "05 Jan 2022" in show.texts()
    assert "~45 min/ep" in show.texts()
