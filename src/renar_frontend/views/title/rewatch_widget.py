#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/03 00:00:00.000000
Revised: 2026/12/01 10:32:40.744673

Rewatch icon button and history dialog — a canvas-drawn tally-mark glyph
("bold & chunky" variant: two thick verticals struck through) instead of the
generic Material "replay" icon, plus a dialog listing individual rewatch
events (with per-event delete) backed by GET/DELETE /media/{id}/rewatch-events.
"""
# File-size reason: functions over the clean-code limits (`rewatch_icon_button` (bool flag `visible`),
# `open_rewatch_history_dialog`) until the split planned in BACKLOG.md B36 lands.

import flet as ft
import flet.canvas as cv

from i18n import tr
from views.title.rating_widget import toolbar_icon_button
from views.title.watch_date import event_date_control
from views.title.watch_events_dialog import WatchEventsDialog, WatchScope, redate_handler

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


def _rewatch_row(page: ft.Page, when: ft.Control, on_remove) -> ft.Row:
    """One rewatch, its date (with the pencil that changes it) and its delete
    button, which asks in place first."""
    _ = tr(page)
    row = ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

    def show(controls: list[ft.Control]):
        row.controls = controls
        page.update()

    rewatch = [
        ft.Container(content=when, expand=True),
        ft.IconButton(
            ft.Icons.DELETE_OUTLINE,
            icon_size=18,
            tooltip=_("Remove this rewatch"),
            on_click=lambda e: show(question),
        ),
    ]
    question = [
        ft.Text(_("Remove this rewatch?"), size=13, expand=True),
        ft.IconButton(ft.Icons.CLOSE, icon_size=18, tooltip=_("Cancel"), on_click=lambda e: show(rewatch)),
        ft.IconButton(
            ft.Icons.DELETE_OUTLINE,
            icon_size=18,
            icon_color=ft.Colors.ERROR,
            tooltip=_("Remove"),
            on_click=lambda e: on_remove(),
        ),
    ]
    row.controls = rewatch
    return row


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

    on_changed(summary: dict) is called after any delete, on a worker thread,
    so the caller can refresh its own copy of the item/summary the same way
    rewatch()/undo_rewatch() callers already do.
    """
    _ = tr(page)
    dialog = WatchEventsDialog(page, api, WatchScope(item_id, season, episode), on_changed)

    def remove(event_id: int):
        dialog.change(
            lambda: api.delete_rewatch_event(item_id, event_id),
            _("Could not remove that rewatch — please try again."),
        )

    dialog.load_failed = _("Could not load rewatches")
    # The first watch-through isn't a rewatch — list_rewatch_events returns
    # it too (rating_history_dialog needs it, to let the first watch be
    # rated), but showing it here with a "Remove this rewatch" delete button
    # let a user delete the record of their very first watch while the
    # episode/title stayed marked watched. Same is_initial exclusion
    # _ratings_summary's rewatch_count already uses.
    dialog.shows = lambda event: not event.get("is_initial")
    dialog.row = lambda event: _rewatch_row(
        page,
        event_date_control(page, api, event, redate_handler(dialog, api, item_id, event)),
        lambda: remove(event["id"]),
    )
    dialog.open(title, 280)
