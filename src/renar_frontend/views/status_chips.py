#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:24:59.333627
Revised: 2026/12/07 17:22:56.973424

Status filter chip bar shared by library and upcoming views.
"""

from collections.abc import Callable

import flet as ft

from i18n import tr
from media_labels import status_label

# chips start on the in-progress filter, not "All"
FILTER_ORDER = ["watching", "want_to_watch", "paused", "completed", "dropped"]


# Size reason: over the limits until BACKLOG B67 splits it.
def build_chip_bar(
    page: ft.Page,
    selected: list[str | None],
    on_change: Callable[[str | None], None],
    filters: list[tuple[str | None, str]],
) -> ft.Container:
    """Generic single-select chip row — status and media-type filter bars
    are both thin wrappers around this with their own `filters` list."""
    holder = ft.Container(
        padding=ft.Padding(left=4, right=12),
        height=50,
        alignment=ft.Alignment.TOP_LEFT,
    )

    def render() -> ft.Row:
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
                    padding=ft.Padding(left=14, right=14, top=7, bottom=7),
                    border_radius=18,
                    bgcolor=ft.Colors.PRIMARY if is_selected else ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    on_click=on_chip,
                    ink=True,
                )
            )
        chips.append(ft.Container(width=8))
        return ft.Row(chips, spacing=6, scroll=ft.ScrollMode.AUTO)

    holder.content = render()
    # lets callers force a re-render in place (e.g. after restoring a saved
    # filter) without losing the on_chip closures bound to this holder
    holder.rerender = lambda: render()
    return holder


def build_status_chip_bar(
    page: ft.Page,
    selected: list[str | None],
    on_change: Callable[[str | None], None],
) -> ft.Container:
    _ = tr(page)
    filters = [(None, _("All"))] + [(v, _(status_label(v))) for v in FILTER_ORDER]
    return build_chip_bar(page, selected, on_change, filters)
