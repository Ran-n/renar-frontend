#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:45.724961
Revised: 2026/12/11 14:14:27.134583

Shared builders for tests that need the share call a real view makes: each
builds the view with its own test module's fakes, taps its share control
with share_title_card patched, and returns the recorded call.
"""

from unittest.mock import patch

import flet as ft


def build_title_share(*, rating: int | None):
    """Tap the title page's appbar share button for a film the viewer
    rated `rating`."""
    from test_title_view import fake_page, make_api, make_film_details, make_film_item

    from views.title.title_view import title_view

    page = fake_page({"item_id": 42, "back": "/library"})
    api = make_api()
    api.get_media.return_value = make_film_item(rating=rating)
    api.catalog_details.return_value = make_film_details()
    api.title_ratings.return_value = {"average": 74, "count": 12}
    view = title_view(page, api)
    button = next(a for a in view.appbar.actions if isinstance(a, ft.IconButton) and a.icon == ft.Icons.SHARE_OUTLINED)
    with patch("views.title.title_view.share_title_card") as share_card:
        button.on_click(None)
    return share_card.call_args


def build_episode_share(rating: int | None):
    """Tap the episode page's share button for an episode the viewer watched and rated `rating`."""
    return _tap_episode_share([{"season": 1, "episode": 1, "rating": rating, "rewatch_count": 0}])


def build_unwatched_episode_share():
    """Tap the episode page's share button for an episode the viewer has not watched."""
    return _tap_episode_share([])


def _tap_episode_share(watched_rows: list[dict]):
    from test_episode_view import build_view

    episodes = {"watched": watched_rows, "custom_stills": []}
    view, _page, _api = build_view(item_id=5, list_episodes=episodes)
    button = next(a for a in view.appbar.actions if isinstance(a, ft.IconButton) and a.icon == ft.Icons.SHARE_OUTLINED)
    with patch("views.title.episode_header.share_title_card") as share_card:
        button.on_click(None)
    return share_card.call_args


def build_library_share(*, rating: int | None):
    """Pick "Share" in a library card's menu for an item rated `rating`."""
    from test_library_view import build_view_with_items, get_grid, make_item

    view, _api, _page = build_view_with_items([make_item(id=12, rating=rating)])
    found = []

    def walk(control):
        if isinstance(control, ft.PopupMenuItem) and control.icon == ft.Icons.SHARE_OUTLINED:
            found.append(control)
        for attr in ("controls", "items"):
            for child in getattr(control, attr, None) or []:
                walk(child)
        content = getattr(control, "content", None)
        if isinstance(content, ft.Control):
            walk(content)

    walk(get_grid(view))
    with patch("views.library.library_view.share_title_card") as share_card:
        found[0].on_click(None)
    return share_card.call_args
