#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/03 00:00:00.000000
Revised: 2026/08/24 11:07:30.654215

Rewatch icon button and history dialog — a canvas-drawn tally-mark glyph
("bold & chunky" variant: two thick verticals struck through) instead of the
generic Material "replay" icon, plus a dialog listing individual rewatch
events (with per-event delete) backed by GET/DELETE /media/{id}/rewatch-events.
"""

import logging

import flet as ft
import flet.canvas as cv

from api_client import log_api_failure
from i18n import tr
from views.title.rating_widget import toolbar_icon_button
from views.ui import make_notifier

_log = logging.getLogger(__name__)

_SZ: float = 32.0
_STROKE_W: float = 4.0
_V1_X: float = 12.0
_V2_X: float = 20.0
_V_TOP: float = 5.3
_V_BOTTOM: float = 26.7
_STRIKE_FROM: tuple[float, float] = (8.0, 22.7)
_STRIKE_TO: tuple[float, float] = (24.0, 9.3)


def make_rewatch_arc_shapes(count: int) -> list:
    """
    Canvas shapes for the rewatch icon: two bold tally-mark verticals struck
    through by a diagonal, overhanging both ends — muted when never
    rewatched, accent-colored once count > 0, the same binary "outline vs
    filled" language as the rating arc icon.
    """
    color = ft.Colors.PRIMARY if count > 0 else ft.Colors.ON_SURFACE_VARIANT
    paint = ft.Paint(color=color, stroke_width=_STROKE_W, style=ft.PaintingStyle.STROKE, stroke_cap=ft.StrokeCap.ROUND)
    return [
        cv.Line(_V1_X, _V_TOP, _V1_X, _V_BOTTOM, paint=paint),
        cv.Line(_V2_X, _V_TOP, _V2_X, _V_BOTTOM, paint=paint),
        cv.Line(*_STRIKE_FROM, *_STRIKE_TO, paint=paint),
    ]


def rewatch_icon_button(
    count: int,
    on_click=None,
    on_long_press=None,
    tooltip: str | None = None,
    visible: bool = True,
    label: str | None = None,
) -> ft.Container:
    """Clickable rewatch-tally icon, sharing rating_widget.toolbar_icon_button's
    box/layout so it always matches the rating button's size, caption
    height, and icon fill proportion.

    label: optional caption under the icon (e.g. "1×"). When None, refresh
    in place via `container.content.shapes = make_rewatch_arc_shapes(new_count)`;
    with a label, the button is rebuilt fresh instead."""
    canvas = cv.Canvas(shapes=make_rewatch_arc_shapes(count), width=_SZ, height=_SZ)
    return toolbar_icon_button(
        canvas, _SZ, _SZ, label, on_click=on_click, on_long_press=on_long_press, tooltip=tooltip, visible=visible
    )


def _format_watched_at(iso_ts: str) -> str:
    # backend sends ISO-8601 UTC; keep it simple — date + time, no timezone
    # conversion (matches how the rest of the app shows raw timestamps).
    return iso_ts.replace("T", " ")[:16]


def open_rewatch_history_dialog(
    page: ft.Page,
    api,
    item_id: int,
    title: str,
    season: int | None,
    episode: int | None,
    on_changed,
):
    """
    Lists every individual rewatch event (newest first) with a delete button
    each — lets the user remove a specific rewatch, not just undo the latest.

    on_changed(summary: dict) is called after any delete, so the caller can
    refresh its own copy of the item/summary the same way rewatch()/undo_
    rewatch() callers already do.
    """
    _ = tr(page)
    notify = make_notifier(page)
    list_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, tight=True)

    def refresh():
        try:
            events = api.list_rewatch_events(item_id, season, episode)
        except Exception:
            log_api_failure(_log, "could not load rewatch events for item_id=%r", item_id)
            list_column.controls = [ft.Text(_("Could not load rewatches"), size=13, color=ft.Colors.ON_SURFACE_VARIANT)]
            page.update()
            return
        # The first watch-through isn't a rewatch — list_rewatch_events
        # returns it too (rating_history_dialog needs it, to let the first
        # watch be rated), but showing it here with a "Remove this rewatch"
        # delete button let a user delete the record of their very first
        # watch while the episode/title stayed marked watched. This dialog
        # is specifically about rewatches, so only show real ones — same
        # is_initial exclusion _ratings_summary's rewatch_count already uses.
        events = [ev for ev in events if not ev.get("is_initial")]
        if not events:
            list_column.controls = [ft.Text(_("No rewatches yet"), size=13, color=ft.Colors.ON_SURFACE_VARIANT)]
        else:
            list_column.controls = [
                ft.Row(
                    [
                        ft.Text(_format_watched_at(ev["watched_at"]), size=13),
                        ft.IconButton(
                            ft.Icons.DELETE_OUTLINE,
                            icon_size=18,
                            tooltip=_("Remove this rewatch"),
                            on_click=lambda e, eid=ev["id"]: remove(eid),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                )
                for ev in events
            ]
        page.update()

    def remove(event_id: int):
        try:
            summary = api.delete_rewatch_event(item_id, event_id)
        except Exception:
            log_api_failure(_log, "could not delete rewatch event_id=%r", event_id)
            notify(_("Could not remove that rewatch — please try again."), error=True)
            return
        on_changed(summary)
        refresh()

    refresh()

    dialog = ft.AlertDialog(
        title=ft.Row([
            ft.Text(title, size=16, weight=ft.FontWeight.W_600, expand=True),
            ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.pop_dialog()),
        ]),
        content=ft.Container(content=list_column, width=280, height=200),
    )
    page.show_dialog(dialog)
