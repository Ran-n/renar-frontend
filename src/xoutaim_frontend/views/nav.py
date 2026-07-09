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


def build_navbar(page: ft.Page, selected_index: int) -> ft.NavigationBar:
    _ = tr(page)

    def on_change(e: ft.ControlEvent):
        page.go(ROUTES[e.control.selected_index])

    return ft.NavigationBar(
        selected_index=selected_index,
        on_change=on_change,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icons.VIDEO_LIBRARY_OUTLINED,
                selected_icon=ft.Icons.VIDEO_LIBRARY,
                label=_("Library"),
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.EXPLORE_OUTLINED,
                selected_icon=ft.Icons.EXPLORE,
                label=_("Explore"),
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.UPCOMING_OUTLINED,
                selected_icon=ft.Icons.UPCOMING,
                label=_("Upcoming"),
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.BAR_CHART_OUTLINED,
                selected_icon=ft.Icons.BAR_CHART,
                label=_("Stats"),
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.PERSON_OUTLINE,
                selected_icon=ft.Icons.PERSON,
                label=_("Profile"),
            ),
        ],
    )
