#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/16 12:00:00.000000
Revised: 2026/12/22 11:35:39.712202

Bottom update banner, shown at start when a newer APK is published. Unlike a
SnackBar it stays until closed with its ✕: tapping Update downloads in place
and the banner shows the progress the Profile tile shows ("Downloading…
42%"), then hands the verified APK to Android's installer. It lives in
page.overlay, so it stays put while the user moves between screens.
"""

from collections.abc import Callable

import flet as ft

import app_update
from branding.themes import surface_colors
from views.ui import loading_row
from views.update_actions import downloading_text, is_downloading, ready_text, update_tap_handler

# page.overlay covers only the body, above a View's navigation bar (see
# welcome_view.py), so the same gap as the sides keeps it just above the bar.
SIDE_MARGIN = 12
BOTTOM_OFFSET = SIDE_MARGIN


# Size reason: over the limits until BACKLOG B62 splits it.
def show_update_banner(page: ft.Page, notify, _, on_dismiss: Callable[[str], None]) -> ft.Container | None:  # noqa: PLR0914, PLR0915 until BACKLOG B62 splits it
    """Add the banner to page.overlay; `on_dismiss(version)` runs when its ✕
    is tapped. None when there is no controller or no newer release."""
    ctl = app_update.controller()
    snap = ctl.snapshot() if ctl is not None else None
    if snap is None or snap.release is None:
        return None
    bg, fg = surface_colors(page)
    title = ft.Text(size=14, weight=ft.FontWeight.BOLD, color=fg)
    status = ft.Text(size=12, color=fg, visible=False)
    action = ft.Container()
    banner = ft.Container(bgcolor=bg, border_radius=12, padding=ft.Padding(16, 8, 4, 8))
    banner.left, banner.right, banner.bottom = SIDE_MARGIN, SIDE_MARGIN, BOTTOM_OFFSET
    on_update_click = update_tap_handler(page, ctl, notify, _)

    def render(current: app_update.Snapshot) -> None:
        title.value = _("Renar {version} is available").format(version=current.release["version"])
        downloading = is_downloading(current)
        status.value = downloading_text(current, _) if downloading else (ready_text(current, _) or "")
        status.visible = bool(status.value)
        action.content = (
            ft.Container(loading_row(page), width=48)
            if downloading
            else ft.FilledButton(_("Update"), on_click=on_update_click)
        )

    def remove() -> None:
        ctl.unsubscribe(listener)
        if banner in page.overlay:
            page.overlay.remove(banner)
            page.update()

    def listener(current: app_update.Snapshot) -> None:
        if current.release is None:
            remove()
            return
        render(current)
        banner.update()

    def on_close(e) -> None:
        release = ctl.snapshot().release or snap.release
        remove()
        on_dismiss(release["version"])

    close = ft.IconButton(ft.Icons.CLOSE, icon_color=fg, tooltip=_("Close"), on_click=on_close)
    text = ft.Column([title, status], spacing=2, expand=True, tight=True)
    banner.content = ft.Row([text, action, close], vertical_alignment=ft.CrossAxisAlignment.CENTER)
    render(snap)
    ctl.subscribe(listener)
    page.overlay.append(banner)
    page.update()
    return banner
