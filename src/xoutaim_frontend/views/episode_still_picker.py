#!/usr/bin/env python3
"""
Premium custom-episode-still picker.

TMDB alternates only — no upload, unlike poster_picker.py/backdrop_picker.py
— since a per-episode custom image is a smaller ask than a full custom-media
override. Thin wrapper around the shared `open_alternate_image_picker`
dialog in ui.py, same as the other two pickers.
"""

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.ui import open_alternate_image_picker


def open_episode_still_picker(
    page: ft.Page,
    api: ApiClient,
    item_id: int,
    tmdb_id: int,
    season: int,
    episode: int,
    custom_still_url: str | None,
    on_changed,
) -> None:
    """Calls `on_changed({"still_url": ...})` after the still is set or
    cleared (`still_url` is None once cleared)."""
    _ = tr(page)
    open_alternate_image_picker(
        page,
        api,
        locked_title=_("Custom episode stills"),
        locked_text=_("Changing episode stills is a premium feature."),
        dialog_title=_("Change episode still"),
        success_text=_("Episode still updated"),
        preview_width=160,
        preview_height=90,
        tmdb_alternates=lambda: api.tmdb_episode_stills(tmdb_id, season, episode),
        apply_tmdb=lambda url: api.set_custom_episode_still(item_id, season, episode, tmdb_url=url),
        clear_custom=(
            (lambda: api.clear_custom_episode_still(item_id, season, episode)) if custom_still_url else None
        ),
        restore_label=_("Use default still"),
        alternates_label=_("Official stills"),
        no_alternates_label=_("No alternate stills found"),
        load_error_label=_("Could not load stills"),
        on_changed=on_changed,
    )
