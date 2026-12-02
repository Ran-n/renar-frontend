#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.079500
Revised: 2026/11/30 01:17:42.663171

Episode detail page: still image, synopsis, guest cast and comments. The screen itself is views/title/episode_screen.py.

Browsable even when the show isn't in the user's library yet (`item_id` is then None and the watched/rate/rewatch
controls are hidden).
"""

import flet as ft

from api_client import ApiClient
from views.title.episode_screen import EpisodeScreen
from views.title.episode_state import EpisodeRef, Position, ShowRef


def episode_view(page: ft.Page, api: ApiClient) -> ft.View:
    ctx: dict = page.session.store.get("episode_ctx") or {}
    show = ShowRef(
        tmdb_id=ctx.get("tmdb_id"),
        item_id=ctx.get("item_id"),
        title=ctx.get("show_title", "?"),
        poster_url=ctx.get("show_poster_url"),
        status=ctx.get("show_status"),
    )
    ref = EpisodeRef(show, Position(ctx.get("season"), ctx.get("episode")), ctx.get("back", "/title"))
    screen = EpisodeScreen(page, api, ref)
    return screen.view()
