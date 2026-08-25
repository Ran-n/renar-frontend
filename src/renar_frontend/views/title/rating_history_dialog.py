#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 21:43:47.125358
Revised: 2026/08/21 21:43:47.125358

Per-rewatch rating history dialog.

Lists every individual rewatch event (newest first) with its saved rating and
an edit button each — lets the user rate or re-rate a specific watch-through
without touching the current-watch rating that the main arc button controls.

Reuses open_rating_dialog for the per-row rating gauge so the gauge UI stays
DRY; mirrors open_rewatch_history_dialog's list/refresh/error pattern for
consistency.
"""

import logging

import flet as ft

from api_client import log_api_failure
from i18n import tr
from views.title.rating_dialog import open_rating_dialog
from views.ui import make_notifier

_log = logging.getLogger(__name__)


def _format_watched_at(iso_ts: str) -> str:
    # Mirrors rewatch_widget._format_watched_at exactly — duplicated rather
    # than imported because that function is private (underscore-prefixed).
    return iso_ts.replace("T", " ")[:16]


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

    on_changed(summary: dict) is called after any rating change so the caller
    can refresh its own copy of the item/summary the same way
    open_rewatch_history_dialog's on_changed callers already do.
    """
    _ = tr(page)
    notify = make_notifier(page)
    list_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, tight=True)

    def refresh():
        try:
            events = api.list_rewatch_events(item_id, season, episode)
        except Exception:
            log_api_failure(_log, "could not load rewatch events for rating history, item_id=%r", item_id)
            list_column.controls = [
                ft.Text(_("Could not load rating history"), size=13, color=ft.Colors.ON_SURFACE_VARIANT)
            ]
            page.update()
            return

        if not events:
            list_column.controls = [ft.Text(_("No rewatches yet"), size=13, color=ft.Colors.ON_SURFACE_VARIANT)]
        else:
            list_column.controls = [
                ft.Row(
                    [
                        ft.Text(_format_watched_at(ev["watched_at"]), size=13, expand=True),
                        ft.Text(
                            str(ev["rating"]) if ev.get("rating") is not None else _("Unrated"),
                            size=13,
                            color=ft.Colors.PRIMARY if ev.get("rating") is not None else ft.Colors.ON_SURFACE_VARIANT,
                            width=36,
                            text_align=ft.TextAlign.RIGHT,
                        ),
                        ft.IconButton(
                            ft.Icons.EDIT_OUTLINED,
                            icon_size=18,
                            tooltip=_("Rate"),
                            on_click=lambda e, ev=ev: open_rating_dialog(
                                page,
                                _format_watched_at(ev["watched_at"]),
                                ev.get("rating"),
                                lambda v, eid=ev["id"]: rate(eid, v),
                            ),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.START,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
                for ev in events
            ]
        page.update()

    def rate(event_id: int, value: int | None):
        try:
            summary = api.rate_watch_event(item_id, event_id, value)
        except Exception:
            log_api_failure(_log, "could not rate rewatch event_id=%r", event_id)
            notify(_("Could not save rating — please try again."), error=True)
            return
        on_changed(summary)
        refresh()

    refresh()

    dialog = ft.AlertDialog(
        title=ft.Row([
            ft.Text(_("Rating history"), size=16, weight=ft.FontWeight.W_600, expand=True),
            ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.pop_dialog()),
        ]),
        content=ft.Container(content=list_column, width=300, height=200),
    )
    page.show_dialog(dialog)
