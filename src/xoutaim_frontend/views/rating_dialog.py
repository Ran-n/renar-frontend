#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 18:07:57.524679
Revised: 2026/07/08 18:08:24.193853

Shared 1-10 slider rating dialog, used by the title and episode pages.
"""

import flet as ft

from i18n import tr


def open_rating_dialog(page: ft.Page, title: str, current: int | None, on_save):
    _ = tr(page)
    value_text = ft.Text(f"{int(current or 7)}", size=42, weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY)

    def on_slide(e):
        value_text.value = str(int(e.control.value))
        page.update()

    slider = ft.Slider(min=1, max=10, divisions=9, value=float(current or 7), label="{value}", on_change=on_slide)

    def save(e):
        page.pop_dialog()
        on_save(int(slider.value))

    dialog = ft.AlertDialog(
        title=ft.Text(title),
        content=ft.Column(
            [
                ft.Row(
                    [value_text, ft.Text("/10", size=18, color=ft.Colors.ON_SURFACE_VARIANT)],
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                    spacing=2,
                ),
                slider,
            ],
            tight=True,
            width=300,
        ),
        actions=[
            ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.pop_dialog()),
            ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), on_click=save),
        ],
    )
    page.show_dialog(dialog)
