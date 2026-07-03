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
        content.controls.append(
            ft.FilledTonalButton(
                "Social — feed, find people, following",
                icon=ft.Icons.PEOPLE,
                on_click=lambda e: page.go("/social"),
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
        def open_change_password(e):
            current_tf = ft.TextField(label="Current password", password=True,
                                      can_reveal_password=True)
            new_tf = ft.TextField(label="New password (min 8 chars)", password=True,
                                  can_reveal_password=True)
            err_text = ft.Text(color=ft.Colors.RED_400, visible=False)

            def save(e):
                try:
                    api.change_password(current_tf.value or "", new_tf.value or "")
                except ApiError as err:
                    err_text.value = err.detail
                    err_text.visible = True
                    page.update()
                    return
                page.close(dialog)
                page.open(ft.SnackBar(ft.Text("Password changed")))

            dialog = ft.AlertDialog(
                title=ft.Text("Change password"),
                content=ft.Column([current_tf, new_tf, err_text], tight=True, width=320),
                actions=[
                    ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                    ft.FilledButton("Save", on_click=save),
                ],
            )
            page.open(dialog)

        def open_delete_account(e):
            err_text = ft.Text(color=ft.Colors.RED_400, visible=False)

            def do_delete(e):
                try:
                    api.delete_account()
                except ApiError as err:
                    err_text.value = err.detail
                    err_text.visible = True
                    page.update()
                    return
                page.close(dialog)
                page.go("/login")

            dialog = ft.AlertDialog(
                title=ft.Text("Delete account?"),
                content=ft.Column(
                    [
                        ft.Text("This permanently removes your account, library, "
                                "episode history, comments and follows. "
                                "There is no undo."),
                        err_text,
                    ],
                    tight=True, width=320,
                ),
                actions=[
                    ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                    ft.TextButton(
                        "Delete forever",
                        style=ft.ButtonStyle(color=ft.Colors.RED_400),
                        on_click=do_delete,
                    ),
                ],
            )
            page.open(dialog)

        content.controls.extend(
            [
                ft.Container(height=8),
                ft.Row(
                    [
                        ft.OutlinedButton(
                            "Log out",
                            icon=ft.Icons.LOGOUT,
                            on_click=lambda e: (api.logout(), page.go("/login")),
                        ),
                        ft.OutlinedButton(
                            "Change password",
                            icon=ft.Icons.LOCK_OUTLINE,
                            on_click=open_change_password,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=12,
                ),
                ft.TextButton(
                    "Delete account",
                    icon=ft.Icons.DELETE_FOREVER,
                    style=ft.ButtonStyle(color=ft.Colors.RED_400),
                    on_click=open_delete_account,
                ),
            ]
        )

    view = ft.View(
        route="/profile",
        appbar=ft.AppBar(title=ft.Text("Profile")),
        navigation_bar=build_navbar(page, 3),
        controls=[content],
        padding=16,
    )
    content.controls = [ft.Row([ft.ProgressRing()],
                               alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
