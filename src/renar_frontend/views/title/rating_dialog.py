#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 18:07:57.524679
Revised: 2026/12/13 23:13:43.837082

Shared 1-100 semicircle gauge rating dialog, used by the title and episode pages.
"""

import flet as ft

from i18n import tr
from views.title.rating_widget import build_rating_gauge, rating_from_text
from views.ui import close_dialog, make_notifier


def open_rating_dialog(page: ft.Page, title: str, current: int | None, *, on_save):
    _ = tr(page)

    # The gauge's text field is what Save reads: whichever input method (drag, tap, or typing the number) last moved
    # the gauge, a typed value is the one that is kept, so the saved number is always the one on screen.
    fields: list[ft.TextField] = []
    gauge = build_rating_gauge(page, current, lambda v: None, field_sink=fields.append)

    def save(e):
        value = _saved_rating(page, fields[0])
        if value is None:
            return
        close_dialog(page, dialog)
        on_save(value)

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


def _saved_rating(page: ft.Page, field: ft.TextField) -> int | None:
    """The rating a Save keeps: the typed number, clamped into 1-100 (a 0 keeps 1, a 250 keeps 100), and the field is
    rewritten to show it. A field with no number keeps the dialog open and says why; None is returned then."""
    value = rating_from_text(field.value)
    if value is None:
        make_notifier(page)(tr(page)("Enter a rating from 1 to 100"), error=True)
        return None
    field.value = str(value)
    return value
