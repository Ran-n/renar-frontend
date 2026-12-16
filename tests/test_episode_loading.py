#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 10:00:00.000000
Revised: 2026/12/15 18:48:27.265683

Unit tests for views/title/episode_loading.py: a load that fails, whether
fetching the episode or drawing it, still releases the busy flag (so
navigation and repaints are never blocked), and the failure is shown with a
"Try again" that runs the same load again.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

from api_client import ApiClient, ApiError
from views.title.episode_loading import load


def _label(button) -> str:
    content = button.content
    return getattr(content, "value", content)


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace(_renar_lang="en", route="/episode")
    page.update = MagicMock()
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return page


def healthy_api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.catalog_season.return_value = [{"episode": 2, "name": "Two", "air_date": None}]
    api.me.return_value = {"is_premium": False}
    api.episode_ratings.return_value = {"average": None, "count": 0}
    return api


def make_screen(api: MagicMock | None = None, build_error: Exception | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        api=api or healthy_api(),
        page=fake_page(),
        state={"busy": True, "watched_all": {}},
        cached={"comments": 1, "guest_row": 2},
        body=SimpleNamespace(controls=[]),
        show=SimpleNamespace(title_id=7, item_id=None, title="Show"),
        season=1,
        episode=2,
        reload=MagicMock(),
        build=MagicMock(side_effect=build_error),
    )


class TestFailedEpisodeFetch:
    def test_the_busy_flag_is_released_and_the_error_is_shown(self):
        api = healthy_api()
        api.catalog_season.side_effect = ApiError(500, "boom")
        screen = make_screen(api)
        load(screen)
        assert screen.state["busy"] is False
        failure = screen.body.controls[0]
        assert failure.controls[0].value == "Could not load this episode"
        screen.build.assert_not_called()

    def test_try_again_runs_the_same_load(self):
        api = healthy_api()
        api.catalog_season.side_effect = ApiError(500, "boom")
        screen = make_screen(api)
        load(screen)
        button = screen.body.controls[0].controls[1]
        assert button.content == "Try again"
        button.on_click(None)
        screen.reload.assert_called_once()


class TestFailedDraw:
    def test_a_draw_error_releases_the_busy_flag_and_is_shown(self):
        screen = make_screen(build_error=RuntimeError("boom"))
        load(screen)
        assert screen.state["busy"] is False
        assert screen.body.controls[0].controls[0].value == "Something went wrong"

    def test_a_draw_error_offers_try_again(self):
        screen = make_screen(build_error=RuntimeError("boom"))
        load(screen)
        assert screen.body.controls[0].controls[1].content == "Try again"

    def test_a_good_load_releases_the_busy_flag_and_draws(self):
        screen = make_screen()
        load(screen)
        assert screen.state["busy"] is False
        screen.build.assert_called_once_with()
        assert screen.state["ep"] == {"episode": 2, "name": "Two", "air_date": None}


def test_a_malformed_catalog_answer_reads_like_any_server_failure():
    """renar-backend answers a TMDB reply it can't read with 502 (was a 500): the same failure screen."""
    api = healthy_api()
    api.catalog_season.side_effect = ApiError(502, "The film catalog is unavailable")
    screen = make_screen(api)
    load(screen)
    assert screen.state["busy"] is False
    assert screen.body.controls[0].controls[0].value == "Could not load this episode"
    screen.build.assert_not_called()
