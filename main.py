"""Xoutaim frontend — Flet app (desktop, web and mobile)."""
import os

import flet as ft

from api_client import ApiClient
from views.auth_views import login_view, register_view
from views.explore_view import explore_view
from views.library_view import library_view
from views.profile_view import profile_view
from views.stats_view import stats_view


def main(page: ft.Page):
    page.title = "Xoutaim"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 480
    page.window.height = 800

    api = ApiClient(base_url=os.environ.get("XOUTAIM_API_URL", "http://127.0.0.1:8000"))

    routes = {
        "/library": library_view,
        "/explore": explore_view,
        "/stats": stats_view,
        "/profile": profile_view,
    }

    def route_change(e: ft.RouteChangeEvent):
        page.views.clear()
        if api.token is None:
            page.views.append(
                register_view(page, api) if page.route == "/register"
                else login_view(page, api)
            )
        else:
            builder = routes.get(page.route, library_view)
            page.views.append(builder(page, api))
        page.update()

    page.on_route_change = route_change
    page.go("/login")


if __name__ == "__main__":
    ft.app(main)
