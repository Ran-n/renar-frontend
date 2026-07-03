"""Profile view: account info, social counts, quick numbers, logout."""
import flet as ft

from api_client import ApiClient, ApiError
from views.nav import build_navbar
from views.stats_view import format_watch_time


def _count_col(value: str, label: str) -> ft.Column:
    return ft.Column(
        [
            ft.Text(value, size=20, weight=ft.FontWeight.BOLD),
            ft.Text(label, size=12),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )


def profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO, expand=True, spacing=16,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    def load():
        user = s = social = None
        try:
            user = api.me()
            s = api.stats()
            social = api.get_user(user["id"])
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
        except Exception:
            pass
        content.controls.clear()
        fill(user, s, social)
        page.update()

    def fill(user, s, social):
        if user is None:
            content.controls.append(
                ft.Text("Could not load profile", color=ft.Colors.RED_400))
            return
        joined = (user.get("created_at") or "")[:10]
        content.controls.extend(
            [
                ft.Container(height=8),
                ft.CircleAvatar(
                    content=ft.Text(user["username"][:1].upper(), size=36),
                    radius=48,
                ),
                ft.Text(user["username"], size=26, weight=ft.FontWeight.BOLD),
                ft.Text(user["email"], size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(f"Member since {joined}", size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT),
            ]
        )
        if social is not None:
            content.controls.append(
                ft.Row(
                    [
                        _count_col(str(social["followers"]), "Followers"),
                        _count_col(str(social["following"]), "Following"),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=40,
                )
            )
        if s is not None:
            content.controls.append(
                ft.Container(
                    content=ft.Row(
                        [
                            _count_col(str(s["total_items"]), "Saved"),
                            _count_col(format_watch_time(s["total_watch_minutes"]),
                                       "Watch time"),
                            _count_col(str(s["episodes_watched"]), "Episodes"),
                            _count_col(str(s.get("favorites", 0)), "Favorites"),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_EVENLY,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=16,
                    width=440,
                )
            )
        content.controls.extend(
            [
                ft.Container(height=8),
                ft.OutlinedButton(
                    "Log out",
                    icon=ft.Icons.LOGOUT,
                    on_click=lambda e: (api.logout(), page.go("/login")),
                ),
            ]
        )

    view = ft.View(
        route="/profile",
        appbar=ft.AppBar(title=ft.Text("Profile")),
        navigation_bar=build_navbar(page, 4),
        controls=[content],
        padding=16,
    )
    content.controls = [ft.Row([ft.ProgressRing()],
                               alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
