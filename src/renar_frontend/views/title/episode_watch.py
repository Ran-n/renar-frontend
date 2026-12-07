#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.756102
Revised: 2026/12/07 17:22:57.138485

The watch controls of one episode as they are drawn: the check that marks it watched, the rating and
rewatch buttons beside it, and when and where it was watched under them. Shown only for a show in the user's library.
What the buttons do lives in episode_watch_handlers.py.
"""

import flet as ft

from i18n import tr
from media_labels import format_air_date, is_future_episode
from views.single_action import SingleAction
from views.title.episode_history import refresh_watch
from views.title.episode_state import EpisodeSnapshot, ScreenPort
from views.title.episode_watch_handlers import WatchHandlers, build_handlers
from views.title.rating_widget import clamp_rating, rating_icon_button
from views.title.rewatch_widget import rewatch_icon_button
from views.title.watch_date import WatchDate, watch_date_line
from views.title.watch_place import WatchPlaceChip, date_and_place
from views.title.watch_place_marks import place_of


def watch_section(screen: ScreenPort, snap: EpisodeSnapshot) -> list:
    """The watch controls for `snap`: a retry row when the watch history failed to load (no buttons, since marking from
    a guess could wipe a saved rating), the action row otherwise, nothing for a show outside the library."""
    if not screen.show.item_id:
        return []
    if screen.state["history_failed"]:
        return [_retry_row(screen)]
    saving = SingleAction(screen.page, screen.api, lambda msg: screen.notify(msg, error=True))
    return [action_row(screen, snap, saving), *_date_line(screen, snap)]


def _date_line(screen: ScreenPort, snap: EpisodeSnapshot) -> list:
    """When and where the episode was first watched, under its check; nothing when it isn't watched."""
    here = snap.here
    item_id = screen.show.item_id

    def saved() -> None:
        refresh_watch(screen, here)
        screen.repaint()

    line = watch_date_line(
        screen.page,
        screen.api,
        WatchDate.of(snap.watch),
        lambda moment: screen.api.set_watch_date(item_id, moment, here.season, here.episode),
        saved,
    )
    where = place_of(snap.watch)
    chip = None
    if line is not None and where is not None:
        chip = WatchPlaceChip(
            screen.page,
            screen.api,
            where,
            lambda new: screen.api.set_watch_place(item_id, new, here.season, here.episode),
            saved,
        )
    return date_and_place(line, chip)


def _retry_row(screen: ScreenPort) -> ft.Row:
    _ = tr(screen.page)
    return ft.Row([
        ft.Text(_("Could not load what you have watched"), color=ft.Colors.ERROR, expand=True),
        ft.IconButton(ft.Icons.REFRESH, tooltip=_("Try again"), on_click=lambda e: screen.reload(e)),
    ])


def action_row(screen: ScreenPort, snap: EpisodeSnapshot, saving: SingleAction) -> ft.Row:
    handlers = build_handlers(screen, snap, saving)
    rewatch_count = (snap.watch or {}).get("rewatch_count") or 0
    buttons = [_check_button(screen, snap, handlers, rewatch_count)]
    if snap.watch is not None:
        buttons += _grade_and_rewatch_buttons(screen, handlers, snap, rewatch_count)
    return ft.Row(
        buttons,
        alignment=ft.MainAxisAlignment.START,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
    )


# Size reason: over the limits until BACKLOG B36 splits it.
def _check_button(screen: ScreenPort, snap: EpisodeSnapshot, handlers: WatchHandlers, rewatch_count: int) -> ft.Control:
    _ = tr(screen.page)
    watch = snap.watch
    unaired = watch is None and is_future_episode(snap.ep.get("air_date"))
    return ft.IconButton(
        icon=ft.Icons.CHECK_CIRCLE if watch is not None else ft.Icons.RADIO_BUTTON_UNCHECKED,
        icon_size=28,
        badge=str(rewatch_count) if rewatch_count else None,
        tooltip=_check_tooltip(screen, snap, rewatch_count, unaired),
        disabled=unaired,
        # A flat icon_color renders unchanged in the DISABLED state too (same
        # gotcha branding.py's primary_button documents), so the style is per state:
        # an unaired episode's checkmark actually looks disabled.
        style=ft.ButtonStyle(
            color={
                ft.ControlState.DISABLED: ft.Colors.with_opacity(0.38, ft.Colors.ON_SURFACE),
                ft.ControlState.DEFAULT: ft.Colors.PRIMARY if watch is not None else ft.Colors.ON_SURFACE_VARIANT,
            }
        ),
        on_click=handlers.toggle,
        on_long_press=(lambda e: handlers.rewatch(e)) if watch is not None else None,
    )


# Size reason: over the limits until BACKLOG B36 splits it.
def _check_tooltip(screen: ScreenPort, snap: EpisodeSnapshot, rewatch_count: int, unaired: bool) -> str:
    _ = tr(screen.page)
    if unaired:
        return _("Airs on {date}").format(date=format_air_date(snap.ep["air_date"], _))
    if snap.watch is None:
        return _("Mark watched")
    if rewatch_count > 0:
        return _("Tap to undo last rewatch · long-press to log another")
    return _("Tap to unmark · long-press to log a rewatch")


# Size reason: over the limits until BACKLOG B36 splits it.
def _grade_and_rewatch_buttons(
    screen: ScreenPort, handlers: WatchHandlers, snap: EpisodeSnapshot, rewatch_count: int
) -> list:
    """Labeled boxes, same as the film/title-level toolbar buttons: this is a full page, not a tight list row."""
    _ = tr(screen.page)
    rating = clamp_rating((snap.watch or {}).get("rating"))
    return [
        rating_icon_button(
            rating,
            tooltip=_("Your rating: {rating}/100").format(rating=rating) if rating else _("Rate"),
            on_click=handlers.rate,
            on_long_press=handlers.rating_history if rewatch_count > 0 else None,
            label=str(rating) if rating else _("Rate"),
        ),
        rewatch_icon_button(
            rewatch_count,
            tooltip=_("Tap to log a rewatch · long-press to see/remove past rewatches"),
            on_click=handlers.rewatch,
            on_long_press=handlers.rewatch_history,
            label=_("{n}×").format(n=rewatch_count) if rewatch_count else _("Rewatch"),
        ),
    ]
