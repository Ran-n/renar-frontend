"""Xoutaim frontend — Flet app (desktop, web and mobile)."""
import os

import flet as ft

from api_client import ApiClient
from themes import load_saved_theme
from views.auth_views import login_view, register_view
from views.catalog_detail_view import catalog_detail_view
from views.detail_view import detail_view
from views.edit_profile_view import edit_profile_view
from views.explore_view import explore_view
from views.library_view import library_view
from views.notifications_view import notifications_view
from views.profile_view import profile_view
from views.social_view import social_view
from views.stats_view import stats_view
from views.user_profile_view import user_profile_view


def main(page: ft.Page):
    page.title = "Xoutaim"
    load_saved_theme(page)
    page.window.width = 480
    page.window.height = 850

    api = ApiClient(base_url=os.environ.get("XOUTAIM_API_URL", "http://127.0.0.1:8000"))

    TOKEN_KEY = "xoutaim.token"
    api.on_logout = lambda: page.client_storage.remove(TOKEN_KEY)

    routes = {
        "/library": library_view,
        "/explore": explore_view,
        "/social": social_view,
        "/stats": stats_view,
        "/profile": profile_view,
        "/detail": detail_view,
        "/notifications": notifications_view,
        "/user": user_profile_view,
        "/edit-profile": edit_profile_view,
        "/catalog": catalog_detail_view,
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

    # restore a previous session so refreshes/restarts don't log the user out
    saved = page.client_storage.get(TOKEN_KEY)
    if saved:
        api.token = saved
        try:
            api.me()
            page.go("/library")
            return
        except Exception:
            api.token = None
            page.client_storage.remove(TOKEN_KEY)
    page.go("/login")


if __name__ == "__main__":
    ft.app(main, assets_dir="assets", upload_dir="uploads")
