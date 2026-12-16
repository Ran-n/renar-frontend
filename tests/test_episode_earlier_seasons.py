#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/11 14:14:26.574249

Marking an episode watched asks about the episodes left unwatched before it,
in earlier seasons too. A season that cannot be loaded must not quietly drop
out of that count: the user is told which season failed and no question is
asked with a wrong total.
"""

import flet as ft
from test_episode_view import _body, build_view, make_ep


def _watch_button(view) -> ft.IconButton:
    row = next(
        c
        for c in _body(view).controls
        if isinstance(c, ft.Row) and c.controls and isinstance(c.controls[0], ft.IconButton)
    )
    return row.controls[0]


def _season_two_view(season_one_error: Exception | None = None):
    view, page, api = build_view(
        season=2,
        episode=1,
        item_id=55,
        list_episodes={"watched": [], "custom_stills": []},
    )

    def season(title_id, number, lang):
        if number == 1 and season_one_error is not None:
            raise season_one_error
        return [make_ep(episode=1), make_ep(episode=2, name="Second")]

    api.catalog_season.side_effect = season
    return view, page


class TestUnreadableEarlierSeason:
    def test_the_failed_season_is_named_and_no_question_is_asked(self):
        view, page = _season_two_view(RuntimeError("season 1 is unavailable"))
        _watch_button(view).on_click(None)
        shown = [call.args[0] for call in page.show_dialog.call_args_list]
        assert shown, "the user must be told the season could not be read"
        assert all(isinstance(item, ft.SnackBar) for item in shown)
        assert shown[-1].content.value == "Could not load seasons 1 to check earlier episodes. Try again."
        assert shown[-1].bgcolor == ft.Colors.ERROR

    def test_a_readable_earlier_season_gets_no_error(self):
        view, page = _season_two_view()
        _watch_button(view).on_click(None)
        shown = [call.args[0] for call in page.show_dialog.call_args_list]
        assert not any(getattr(item, "bgcolor", None) == ft.Colors.ERROR for item in shown)
