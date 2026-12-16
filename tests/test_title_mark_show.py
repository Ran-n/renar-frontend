#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/14 00:16:36.427133

The whole-show button on a title's season view follows the show's counters as
they change: marking the last episode of a show turns it into "Unmark whole
show", so it must be re-read after every episode toggle, not left at the state
the season loaded with.
"""

import flet as ft
from test_title_view import _all_controls, _body, fake_page, make_api, make_show_details, make_show_item

from views.title.title_view import _season_failure_text, title_view


def _mark_show_button(view) -> ft.IconButton:
    return next(
        c
        for c in _all_controls(_body(view))
        if isinstance(c, ft.IconButton) and c.icon == ft.Icons.DONE_ALL and c.visible
    )


def test_marking_the_last_episode_turns_the_whole_show_button_into_unmark():
    page = fake_page({"item_id": 43, "back": "/library"})
    api = make_api()
    item = make_show_item(id=43, title_id=202, total_episodes=1, episodes_watched=0)
    api.get_media.return_value = item
    api.update_media.return_value = item
    api.catalog_details.return_value = make_show_details(
        seasons=[{"season": 1, "name": "Season 1", "episode_count": 1}],
        total_episodes=1,
        total_seasons=1,
    )
    api.catalog_season.return_value = [
        {
            "season": 1,
            "episode": 1,
            "name": "Pilot",
            "air_date": "2022-01-01",
            "vote_average": None,
            "vote_count": 0,
            "overview": None,
            "guest_stars": [],
        }
    ]
    api.list_episodes.return_value = {"watched": [], "rewatch_count": 0, "episode_avg": None, "combined_score": None}
    api.set_episode.return_value = {"item_episodes_watched": 1}
    view = title_view(page, api)
    before = _mark_show_button(view)
    assert before.tooltip == "Mark whole show watched"

    check = next(c for c in _all_controls(_body(view)) if isinstance(c, ft.IconButton) and c.tooltip == "Mark watched")
    check.on_click(None)

    assert before.tooltip == "Unmark whole show as watched"
    assert before.icon_color == ft.Colors.PRIMARY


class TestSeasonFailureNotice:
    def test_marking_and_unmarking_each_name_their_own_action(self):
        def identity(text: str) -> str:
            return text

        assert _season_failure_text(True, identity) == "Could not mark season(s) {seasons} — please try again"
        assert _season_failure_text(False, identity) == "Could not unmark season(s) {seasons} — please try again"
