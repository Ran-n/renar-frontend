#!/usr/bin/env python3
"""
Premium custom-backdrop picker for an owned library entry.

Mirrors poster_picker.py exactly, just landscape previews and the
backdrop endpoints/fields instead of the poster ones. Thin wrapper around
the shared `open_alternate_image_picker` dialog in ui.py.
"""

import base64

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.ui import open_alternate_image_picker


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
        apply_upload=lambda raw: api.set_custom_backdrop(item["id"], image_b64=base64.b64encode(raw).decode()),
        clear_custom=(lambda: api.clear_custom_backdrop(item["id"])) if item.get("custom_backdrop_url") else None,
        restore_label=_("Use default backdrop"),
        alternates_label=_("Official backdrops"),
        no_alternates_label=_("No alternate backdrops found"),
        load_error_label=_("Could not load backdrops"),
        on_changed=on_changed,
    )
