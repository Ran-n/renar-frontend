"""Profile view: identity header, quick numbers, and grouped settings list."""
import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar
from themes import DEFAULT_THEME, THEME_KEY, THEMES, apply_theme
from views.nav import build_navbar
from views.stats_view import format_watch_time


def _count_col(value: str, label: str) -> ft.Column:
    return ft.Column(
        [
            ft.Text(value, size=18, weight=ft.FontWeight.BOLD),
            ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=2,
    )


def profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    def tile(icon, title, on_click, color=None, subtitle=None, trailing_chevron=True):
        return ft.ListTile(
            leading=ft.Icon(icon, color=color),
            title=ft.Text(title, color=color),
            subtitle=ft.Text(subtitle, size=12,
                             color=ft.Colors.ON_SURFACE_VARIANT) if subtitle else None,
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT,
                             color=ft.Colors.ON_SURFACE_VARIANT)
            if trailing_chevron else None,
            on_click=on_click,
        )

    def section(title: str, tiles: list) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Container(
                        content=ft.Text(title.upper(), size=11,
                                        weight=ft.FontWeight.W_600,
                                        color=ft.Colors.PRIMARY),
                        padding=ft.padding.only(left=16, top=8),
                    ),
                    *tiles,
                ],
                spacing=0,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
        )

    # ---------- dialogs ----------

    def open_theme_dialog(e):
        try:
            current = page.client_storage.get(THEME_KEY) or DEFAULT_THEME
        except Exception:
            current = DEFAULT_THEME

        def on_change(e):
            apply_theme(page, e.control.value)
            page.close(dialog)
            page.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Theme"),
            content=ft.RadioGroup(
                value=current,
                on_change=on_change,
                content=ft.Column(
                    [ft.Radio(value=k, label=v["label"]) for k, v in THEMES.items()],
                    tight=True,
                ),
            ),
            actions=[ft.TextButton("Close", on_click=lambda e: page.close(dialog))],
        )
        page.open(dialog)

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
            notify("Password changed")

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
                            "episode history, comments and follows. There is no undo."),
                    err_text,
                ],
                tight=True, width=320,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.TextButton("Delete forever",
                              style=ft.ButtonStyle(color=ft.Colors.RED_400),
                              on_click=do_delete),
            ],
        )
        page.open(dialog)

    # ---------- layout ----------

    def fill(user, s, social):
        if user is None:
            content.controls.append(
                ft.Text("Could not load profile", color=ft.Colors.RED_400))
            return

        header = ft.Container(
            content=ft.Column(
                [
                    ft.GestureDetector(
                        content=avatar(user, 44),
                        on_tap=lambda e: page.go("/edit-profile"),
                        mouse_cursor=ft.MouseCursor.CLICK,
                    ),
                    ft.Text(user["username"], size=22, weight=ft.FontWeight.BOLD),
                    ft.Text(user["email"], size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
            ),
            padding=ft.padding.only(top=12, bottom=4),
            alignment=ft.alignment.center,
        )
        content.controls.append(header)

        numbers = []
        if s is not None:
            numbers += [
                _count_col(str(s["total_items"]), "Saved"),
                _count_col(format_watch_time(s["total_watch_minutes"]), "Watched"),
            ]
        if social is not None:
            numbers += [
                _count_col(str(social["followers"]), "Followers"),
                _count_col(str(social["following"]), "Following"),
            ]
        if numbers:
            content.controls.append(
                ft.Container(
                    content=ft.Row(numbers,
                                   alignment=ft.MainAxisAlignment.SPACE_EVENLY),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=14,
                )
            )

        content.controls.extend([
            section("Account", [
                tile(ft.Icons.PERSON_OUTLINE, "Edit profile",
                     lambda e: page.go("/edit-profile"),
                     subtitle="Name, email and photo"),
                tile(ft.Icons.LOCK_OUTLINE, "Change password", open_change_password),
            ]),
            section("Social", [
                tile(ft.Icons.DYNAMIC_FEED, "Activity feed",
                     lambda e: page.go("/social")),
                tile(ft.Icons.NOTIFICATIONS_NONE, "Notifications",
                     lambda e: page.go("/notifications")),
            ]),
            section("Appearance", [
                tile(ft.Icons.PALETTE_OUTLINED, "Theme", open_theme_dialog),
            ]),
            section("Session", [
                tile(ft.Icons.LOGOUT, "Sign out",
                     lambda e: (api.logout(), page.go("/login")),
                     trailing_chevron=False),
                tile(ft.Icons.DELETE_FOREVER, "Delete account",
                     open_delete_account, color=ft.Colors.RED_400,
                     trailing_chevron=False),
            ]),
        ])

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
