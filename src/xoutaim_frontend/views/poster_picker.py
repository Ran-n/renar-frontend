#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/10 18:25:42.964457
Revised: 2026/07/10 18:25:42.964457

Premium custom-poster picker for an owned library entry.

Two sources, both stored server-side in the image store: TMDB's official
alternate posters (grid of previews) and a user upload. Free accounts get
an explanation dialog with a shortcut to the premium page instead — the
backend enforces the gate either way. Thin wrapper around the shared
`open_alternate_image_picker` dialog in ui.py.
"""

import base64

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.ui import open_alternate_image_picker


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
        apply_upload=lambda raw: api.set_custom_poster(item["id"], image_b64=base64.b64encode(raw).decode()),
        clear_custom=(lambda: api.clear_custom_poster(item["id"])) if item.get("custom_poster_url") else None,
        restore_label=_("Use default poster"),
        alternates_label=_("Official posters"),
        no_alternates_label=_("No alternate posters found"),
        load_error_label=_("Could not load posters"),
        on_changed=on_changed,
    )
