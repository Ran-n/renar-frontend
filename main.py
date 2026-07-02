"""Xoutaim frontend — Flet app (desktop, web and mobile)."""
import os

import flet as ft

from api_client import ApiClient
from views.auth_views import login_view, register_view
from views.library_view import library_view


def main(page: ft.Page):
    page.title = "Xoutaim"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 480
    page.window.height = 800

    api = ApiClient(base_url=os.environ.get("XOUTAIM_API_URL", "http://127.0.0.1:8000"))

    def route_change(e: ft.RouteChangeEvent):
        page.views.clear()
        if api.token is None and page.route != "/register":
            page.views.append(login_view(page, api))
        elif page.route == "/register":
            page.views.append(register_view(page, api))
        elif page.route == "/library":
            page.views.append(library_view(page, api))
        else:
            page.views.append(login_view(page, api))
        page.update()

    page.on_route_change = route_change
    page.go("/login")


if __name__ == "__main__":
    ft.app(main)
