"""Profile view: account info, quick numbers, logout."""
import flet as ft

from api_client import ApiClient, ApiError
from views.nav import build_navbar
from views.stats_view import format_watch_time


def profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO, expand=True, spacing=16,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    user = None
    s = None
    try:
        user = api.me()
        s = api.stats()
    except ApiError as err:
        if err.status_code == 401:
            api.logout()
            page.go("/login")
    except Exception:
        pass

    if user is None:
        content.controls.append(ft.Text("Could not load profile", color=ft.Colors.RED_400))
    else:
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
        if s is not None:
            content.controls.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(str(s["total_items"]), size=20,
                                            weight=ft.FontWeight.BOLD),
                                    ft.Text("Saved", size=12),
                                ],
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Column(
                                [
                                    ft.Text(format_watch_time(s["total_watch_minutes"]),
                                            size=20, weight=ft.FontWeight.BOLD),
                                    ft.Text("Watch time", size=12),
                                ],
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Column(
                                [
                                    ft.Text(str(s["episodes_watched"]), size=20,
                                            weight=ft.FontWeight.BOLD),
                                    ft.Text("Episodes", size=12),
                                ],
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_EVENLY,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=16,
                    width=400,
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

    return ft.View(
        route="/profile",
        appbar=ft.AppBar(title=ft.Text("Profile")),
        navigation_bar=build_navbar(page, 3),
        controls=[content],
        padding=16,
    )
