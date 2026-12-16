#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/12/13 22:30:29.612217

Shared image-picker openers for poster, backdrop, and episode stills.

All three are thin wrappers around `open_alternate_image_picker` in ui.py;
they live here together so the common imports and _encode_image helper are
defined once rather than repeated across modules. Callers import the
openers from here.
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
        alternates=(lambda: api.catalog_artwork(item["title_id"], "poster")) if item.get("title_id") else None,
        apply_alternate=lambda artwork_id: api.set_custom_poster(item["id"], artwork_id=artwork_id),
        apply_upload=lambda raw: api.set_custom_poster(item["id"], image_b64=_encode_image(raw)),
        clear_custom=(lambda: api.clear_custom_poster(item["id"])) if item.get("custom_poster_url") else None,
        restore_label=_("Use default poster"),
        alternates_label=_("Official posters"),
        no_alternates_label=_("No alternate posters found"),
        load_error_label=_("Could not load posters"),
        # the alternate this item's custom poster was picked from, if known
        current_artwork_id=item.get("custom_poster_artwork_id"),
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
        alternates=(lambda: api.catalog_artwork(item["title_id"], "backdrop")) if item.get("title_id") else None,
        apply_alternate=lambda artwork_id: api.set_custom_backdrop(item["id"], artwork_id=artwork_id),
        apply_upload=lambda raw: api.set_custom_backdrop(item["id"], image_b64=_encode_image(raw)),
        clear_custom=(lambda: api.clear_custom_backdrop(item["id"])) if item.get("custom_backdrop_url") else None,
        restore_label=_("Use default backdrop"),
        alternates_label=_("Official backdrops"),
        no_alternates_label=_("No alternate backdrops found"),
        load_error_label=_("Could not load backdrops"),
        current_artwork_id=item.get("custom_backdrop_artwork_id"),
        on_changed=on_changed,
    )


# Size reason: over the limits until BACKLOG B36 splits it.
def open_episode_still_picker(
    page: ft.Page,
    api: ApiClient,
    item_id: int,
    title_id: int,
    season: int,
    episode: int,
    custom_still_url: str | None,
    custom_still_artwork_id: str | None,
    on_changed,
) -> None:
    """Calls `on_changed({"still_url": ..., "still_artwork_id": ...})` after
    the still is set or cleared (both None once cleared)."""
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
        alternates=lambda: api.catalog_episode_stills(title_id, season, episode),
        apply_alternate=lambda artwork_id: api.set_custom_episode_still(
            EpisodeKey(item_id, season, episode), artwork_id=artwork_id
        ),
        clear_custom=((lambda: api.clear_custom_episode_still(item_id, season, episode)) if custom_still_url else None),
        restore_label=_("Use default still"),
        alternates_label=_("Official stills"),
        no_alternates_label=_("No alternate stills found"),
        load_error_label=_("Could not load stills"),
        current_artwork_id=custom_still_artwork_id,
        on_changed=on_changed,
    )
