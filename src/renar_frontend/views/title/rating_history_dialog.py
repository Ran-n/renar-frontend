#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 21:43:47.125358
Revised: 2026/12/13 23:13:43.912556

Per-rewatch rating history dialog.

Lists every individual rewatch event (newest first) with its saved rating and
an edit button each — lets the user rate or re-rate a specific watch-through
without touching the current-watch rating that the main arc button controls.

Reuses open_rating_dialog for the per-row rating gauge so the gauge UI stays
DRY; mirrors open_rewatch_history_dialog's list/refresh/error pattern for
consistency.
"""

import flet as ft

from branding.text_colors import text_primary
from i18n import tr
from media_labels import format_moment
from views.title.rating_dialog import open_rating_dialog
from views.title.watch_date import event_date_control
from views.title.watch_events_dialog import WatchEventsDialog, WatchScope, redate_handler


# Size reason: over the limits until BACKLOG B36 splits it.
def open_rating_history_dialog(
    page: ft.Page,
    api,
    item_id: int,
    title: str,
    season: int | None,
    episode: int | None,
    on_changed,
):
    """
    Lists every rewatch event with its per-watch-through rating, and an edit
    button that opens the shared rating gauge dialog for that specific event.

    on_changed(summary: dict) is called after any rating change, on a worker
    thread, so the caller can refresh its own copy of the item/summary the same way
    open_rewatch_history_dialog's on_changed callers already do.
    """
    _ = tr(page)
    dialog = WatchEventsDialog(page, api, WatchScope(item_id, season, episode), on_changed)

    def rate(event_id: int, value: int | None):
        dialog.change(
            lambda: api.rate_watch_event(item_id, event_id, value),
            _("Could not save rating — please try again."),
        )

    dialog.load_failed = _("Could not load rating history")
    dialog.row = lambda event: _rating_row(
        page,
        event,
        lambda value: rate(event["id"], value),
        event_date_control(page, api, event, redate_handler(dialog, api, item_id, event)),
    )
    dialog.open(_("Rating history"), 300)


# Size reason: over the limits until BACKLOG B36 splits it.
def _rating_row(page: ft.Page, event: dict, on_rated, date_control: ft.Control) -> ft.Row:
    _ = tr(page)
    when = format_moment(event["watched_at"], _, event.get("utc_offset_minutes"))
    rating = event.get("rating")
    return ft.Row(
        [
            ft.Container(content=date_control, expand=True),
            ft.Text(
                str(rating) if rating is not None else _("Unrated"),
                size=13,
                color=text_primary() if rating is not None else ft.Colors.ON_SURFACE_VARIANT,
                text_align=ft.TextAlign.RIGHT,
            ),
            ft.IconButton(
                ft.Icons.EDIT_OUTLINED,
                icon_size=18,
                tooltip=_("Rate"),
                on_click=lambda e: open_rating_dialog(page, when, rating, on_save=on_rated),
            ),
        ],
        alignment=ft.MainAxisAlignment.START,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
