#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/12/07 17:22:57.194194

Shared image-picker openers for poster, backdrop, and episode stills.

All three are thin wrappers around `open_alternate_image_picker` in ui.py;
they live here together so the common imports and _encode_image helper are
defined once rather than repeated across modules. The individual
poster_picker / backdrop_picker / episode_still_picker modules re-export
from here for backward-compatible callers.
"""

import base64

import flet as ft

from api_client import ApiClient
from api_params import EpisodeKey
from i18n import tr
from views.ui import open_alternate_image_picker


def _encode_image(raw: bytes) -> str:
    """Return the base64 string the backend expects for image uploads."""
    return base64.b64encode(raw).decode()


# Size reason: over the limits until BACKLOG B36 splits it.
def open_poster_picker(page: ft.Page, api: ApiClient, item: dict, on_changed) -> None:
    """Open the picker for `item` (an owned library entry). Calls
    `on_changed(updated_item)` after the poster is set or cleared."""
    _ = tr(page)
    open_alternate_image_picker(
        page,
        api,
        locked_title=_("Custom posters"),
        locked_text=_("Changing posters is a premium feature."),
        dialog_title=_("Change poster"),
        success_text=_("Poster updated"),
        preview_width=92,
        preview_height=138,
        tmdb_alternates=(
            (lambda: api.tmdb_posters(item["media_type"], item["tmdb_id"])) if item.get("tmdb_id") else None
        ),
        apply_tmdb=lambda url: api.set_custom_poster(item["id"], tmdb_url=url),
        apply_upload=lambda raw: api.set_custom_poster(item["id"], image_b64=_encode_image(raw)),
        clear_custom=(lambda: api.clear_custom_poster(item["id"])) if item.get("custom_poster_url") else None,
        restore_label=_("Use default poster"),
        alternates_label=_("Official posters"),
        no_alternates_label=_("No alternate posters found"),
        load_error_label=_("Could not load posters"),
        # Falls back to the poster actually on screen (the default TMDB one,
        # same URL shape as the alternates list) when there's no custom
        # override yet, so the picker can highlight the default pick too —
        # not just a previously-chosen alternate.
        current_url=item.get("custom_poster_source_url") or item.get("poster_url"),
        on_changed=on_changed,
    )


# Size reason: over the limits until BACKLOG B36 splits it.
def open_backdrop_picker(page: ft.Page, api: ApiClient, item: dict, on_changed) -> None:
    """Open the picker for `item` (an owned library entry). Calls
    `on_changed(updated_item)` after the backdrop is set or cleared."""
    _ = tr(page)
    open_alternate_image_picker(
        page,
        api,
        locked_title=_("Custom backdrops"),
        locked_text=_("Changing backdrops is a premium feature."),
        dialog_title=_("Change backdrop"),
        success_text=_("Backdrop updated"),
        preview_width=160,
        preview_height=90,
        tmdb_alternates=(
            (lambda: api.tmdb_backdrops(item["media_type"], item["tmdb_id"])) if item.get("tmdb_id") else None
        ),
        apply_tmdb=lambda url: api.set_custom_backdrop(item["id"], tmdb_url=url),
        apply_upload=lambda raw: api.set_custom_backdrop(item["id"], image_b64=_encode_image(raw)),
        clear_custom=(lambda: api.clear_custom_backdrop(item["id"])) if item.get("custom_backdrop_url") else None,
        restore_label=_("Use default backdrop"),
        alternates_label=_("Official backdrops"),
        no_alternates_label=_("No alternate backdrops found"),
        load_error_label=_("Could not load backdrops"),
        current_url=item.get("custom_backdrop_source_url") or item.get("backdrop_url"),
        on_changed=on_changed,
    )


# Size reason: over the limits until BACKLOG B36 splits it.
def open_episode_still_picker(
    page: ft.Page,
    api: ApiClient,
    item_id: int,
    tmdb_id: int,
    season: int,
    episode: int,
    custom_still_url: str | None,
    custom_still_source_url: str | None,
    default_still_url: str | None,
    on_changed,
) -> None:
    """Calls `on_changed({"still_url": ..., "still_source_url": ...})` after
    the still is set or cleared (both None once cleared). `default_still_url`
    is the episode's own TMDB still (shown when there's no custom override)
    — passed so the picker can highlight it too, not just a previously-
    chosen alternate."""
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
        apply_tmdb=lambda url: api.set_custom_episode_still(EpisodeKey(item_id, season, episode), tmdb_url=url),
        clear_custom=((lambda: api.clear_custom_episode_still(item_id, season, episode)) if custom_still_url else None),
        restore_label=_("Use default still"),
        alternates_label=_("Official stills"),
        no_alternates_label=_("No alternate stills found"),
        load_error_label=_("Could not load stills"),
        current_url=custom_still_source_url or default_still_url,
        on_changed=on_changed,
    )
