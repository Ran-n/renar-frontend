#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 18:07:57.524679
Revised: 2026/12/07 17:22:57.257690

Shared 1-100 semicircle gauge rating dialog, used by the title and episode pages.
"""

import flet as ft

from i18n import tr
from views.title.rating_widget import build_rating_gauge
from views.ui import close_dialog


# Size reason: over the limits until BACKLOG B36 splits it.
def open_rating_dialog(page: ft.Page, title: str, current: int | None, on_save):
    _ = tr(page)

    # Mutable holder so the save callback sees the latest value, whichever
    # input method (drag, tap, or typing the number itself) last set it.
    state = {"value": current or 70}

    def on_change(v: int) -> None:
        state["value"] = v

    gauge = build_rating_gauge(page, current, on_change)

    def save(e):
        close_dialog(page, dialog)
        on_save(state["value"])

    def clear(e):
        close_dialog(page, dialog)
        on_save(None)

    actions = [ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: close_dialog(page, dialog))]
    if current is not None:
        # Only offered once a rating actually exists to remove — nothing to
        # clear on a fresh, never-rated dialog.
        actions.append(ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip=_("Remove rating"), on_click=clear))
    actions.append(ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), on_click=save))

    dialog = ft.AlertDialog(
        title=ft.Text(title),
        content=ft.Column(
            [gauge],
            tight=True,
            width=300,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
        ),
        actions=actions,
    )
    page.show_dialog(dialog)
