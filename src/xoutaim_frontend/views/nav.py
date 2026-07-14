#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.645646
Revised: 2026/07/08 18:07:34.552879

Shared bottom navigation bar.
"""

import flet as ft

from i18n import tr

ROUTES = ["/library", "/explore", "/upcoming", "/stats", "/profile"]


def _destinations(_):
    return [
        (ft.Icons.VIDEO_LIBRARY_OUTLINED, ft.Icons.VIDEO_LIBRARY, _("Library")),
        (ft.Icons.EXPLORE_OUTLINED, ft.Icons.EXPLORE, _("Explore")),
        (ft.Icons.UPCOMING_OUTLINED, ft.Icons.UPCOMING, _("Upcoming")),
        (ft.Icons.BAR_CHART_OUTLINED, ft.Icons.BAR_CHART, _("Stats")),
        (ft.Icons.PERSON_OUTLINE, ft.Icons.PERSON, _("Profile")),
    ]


def build_navbar(page: ft.Page, selected_index: int) -> ft.NavigationBar:
    _ = tr(page)

    def on_change(e: ft.ControlEvent):
        page.navigate(ROUTES[e.control.selected_index])

    return ft.NavigationBar(
        selected_index=selected_index,
        on_change=on_change,
        destinations=[
            ft.NavigationBarDestination(icon=icon, selected_icon=selected_icon, label=label)
            for icon, selected_icon, label in _destinations(_)
        ],
    )


def build_home_bottom_bar(page: ft.Page) -> ft.BottomAppBar:
    """Bottom bar for Home: same destinations as `build_navbar`, but none is
    highlighted, since Home isn't one of `ROUTES` and has no tab of its own.
    `ft.NavigationBar.selected_index` can't express "nothing selected" (it
    asserts the index is in range), so this renders as a plain BottomAppBar
    with every icon in its unselected style instead."""
    _ = tr(page)

    def item(icon, label, route) -> ft.Control:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(icon, size=24, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
            expand=True,
            alignment=ft.Alignment.CENTER,
            on_click=lambda e, r=route: page.navigate(r),
            ink=True,
        )

    return ft.BottomAppBar(
        height=80,
        bgcolor=ft.Colors.SURFACE_CONTAINER,
        padding=ft.Padding(top=12, bottom=16, left=0, right=0),
        content=ft.Row(
            [item(icon, label, route) for (icon, _sel, label), route in zip(_destinations(_), ROUTES, strict=True)],
            spacing=0,
        ),
    )
