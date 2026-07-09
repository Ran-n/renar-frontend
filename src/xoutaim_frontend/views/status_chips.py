#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:24:59.333627
Revised: 2026/07/08 18:07:34.716961

Status filter chip bar shared by library and upcoming views.
"""

from collections.abc import Callable

import flet as ft

from i18n import tr
from media_labels import status_label

# chips start on the in-progress filter, not "All"
FILTER_ORDER = ["watching", "want_to_watch", "paused", "completed", "dropped"]


def build_status_chip_bar(
    page: ft.Page,
    selected: list[str | None],
    on_change: Callable[[str | None], None],
    media_type: str | None = None,
) -> ft.Container:
    _ = tr(page)
    holder = ft.Container(
        padding=ft.padding.only(left=4, right=12),
        height=50,
        alignment=ft.alignment.top_left,
    )

    def render() -> ft.Row:
        filters = [(None, _("All"))] + [(v, _(status_label(media_type, v))) for v in FILTER_ORDER]
        chips = []
        for value, label in filters:
            is_selected = selected[0] == value

            def on_chip(e, v=value):
                selected[0] = v
                holder.content = render()
                page.update()
                on_change(v)

            chips.append(
                ft.Container(
                    content=ft.Text(
                        label,
                        size=12,
                        color=ft.Colors.ON_PRIMARY if is_selected else None,
                        weight=ft.FontWeight.W_600 if is_selected else None,
                    ),
                    padding=ft.padding.symmetric(horizontal=14, vertical=7),
                    border_radius=18,
                    bgcolor=ft.Colors.PRIMARY if is_selected else ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    on_click=on_chip,
                    ink=True,
                )
            )
        chips.append(ft.Container(width=8))
        return ft.Row(chips, spacing=6, scroll=ft.ScrollMode.AUTO)

    holder.content = render()
    return holder
