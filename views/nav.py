"""Shared bottom navigation bar."""
import flet as ft

ROUTES = ["/library", "/explore", "/upcoming", "/stats", "/profile"]


def build_navbar(page: ft.Page, selected_index: int) -> ft.NavigationBar:
    def on_change(e: ft.ControlEvent):
        page.go(ROUTES[e.control.selected_index])

    return ft.NavigationBar(
        selected_index=selected_index,
        on_change=on_change,
        destinations=[
            ft.NavigationBarDestination(
                icon=ft.Icons.VIDEO_LIBRARY_OUTLINED,
                selected_icon=ft.Icons.VIDEO_LIBRARY,
                label="Library",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.EXPLORE_OUTLINED,
                selected_icon=ft.Icons.EXPLORE,
                label="Explore",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.UPCOMING_OUTLINED,
                selected_icon=ft.Icons.UPCOMING,
                label="Upcoming",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.BAR_CHART_OUTLINED,
                selected_icon=ft.Icons.BAR_CHART,
                label="Stats",
            ),
            ft.NavigationBarDestination(
                icon=ft.Icons.PERSON_OUTLINE,
                selected_icon=ft.Icons.PERSON,
                label="Profile",
            ),
        ],
    )
