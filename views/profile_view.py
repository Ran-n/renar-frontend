"""Profile view: avatar, account info, social counts, appearance, account management."""
import base64
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar
from themes import DEFAULT_THEME, THEME_KEY, THEMES, apply_theme
from views.nav import build_navbar
from views.stats_view import format_watch_time

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"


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

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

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

    # ---------- edit profile (username, email, picture) ----------

    def open_edit_profile(user: dict):
        username_tf = ft.TextField(label="Username", value=user["username"])
        email_tf = ft.TextField(label="Email", value=user["email"])
        err_text = ft.Text(color=ft.Colors.RED_400, visible=False)
        picked_b64: list = [None]
        pic_status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)

        def send_avatar(raw: bytes):
            picked_b64[0] = base64.b64encode(raw).decode()
            pic_status.value = "Picture ready — press Save"
            page.update()

        def on_upload(e: ft.FilePickerUploadEvent):
            if e.progress == 1:
                path = UPLOAD_DIR / e.file_name
                try:
                    send_avatar(path.read_bytes())
                finally:
                    try:
                        path.unlink()
                    except OSError:
                        pass

        def on_pick(e: ft.FilePickerResultEvent):
            if not e.files:
                return
            f = e.files[0]
            if f.path:  # desktop: direct file access
                try:
                    send_avatar(Path(f.path).read_bytes())
                except OSError:
                    pic_status.value = "Could not read that file"
                    page.update()
            else:  # web: upload to the flet server first
                pic_status.value = "Uploading…"
                page.update()
                picker.upload([
                    ft.FilePickerUploadFile(
                        f.name, upload_url=page.get_upload_url(f.name, 600)
                    )
                ])

        picker = ft.FilePicker(on_result=on_pick, on_upload=on_upload)
        page.overlay.append(picker)
        page.update()

        def save(e):
            try:
                api.update_profile(
                    username=(username_tf.value or "").strip() or None,
                    email=(email_tf.value or "").strip() or None,
                    avatar_b64=picked_b64[0],
                )
            except ApiError as err:
                err_text.value = err.detail
                err_text.visible = True
                page.update()
                return
            page.close(dialog)
            notify("Profile updated")
            load()

        dialog = ft.AlertDialog(
            title=ft.Text("Edit profile"),
            content=ft.Column(
                [
                    username_tf,
                    email_tf,
                    ft.Row([
                        ft.OutlinedButton(
                            "Choose picture", icon=ft.Icons.ADD_A_PHOTO,
                            on_click=lambda e: picker.pick_files(
                                allow_multiple=False,
                                allowed_extensions=["png", "jpg", "jpeg", "webp"],
                            ),
                        ),
                        pic_status,
                    ]),
                    err_text,
                ],
                tight=True, width=340,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.FilledButton("Save", on_click=save),
            ],
        )
        page.open(dialog)

    # ---------- change password / delete account ----------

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
        joined = (user.get("created_at") or "")[:10]

        try:
            current_theme = page.client_storage.get(THEME_KEY) or DEFAULT_THEME
        except Exception:
            current_theme = DEFAULT_THEME

        def on_theme_change(e):
            apply_theme(page, e.control.value)
            page.update()

        theme_dd = ft.Dropdown(
            label="Theme", width=260, value=current_theme,
            options=[ft.dropdown.Option(k, v["label"]) for k, v in THEMES.items()],
            on_change=on_theme_change,
        )

        content.controls.extend(
            [
                ft.Container(height=8),
                avatar(user, 48),
                ft.Text(user["username"], size=26, weight=ft.FontWeight.BOLD),
                ft.Text(user["email"], size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(f"Member since {joined}", size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT),
                ft.TextButton("Edit profile", icon=ft.Icons.EDIT,
                              on_click=lambda e, u=user: open_edit_profile(u)),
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
        content.controls.extend(
            [
                theme_dd,
                ft.Container(height=4),
                ft.Row(
                    [
                        ft.OutlinedButton("Log out", icon=ft.Icons.LOGOUT,
                                          on_click=lambda e: (api.logout(),
                                                              page.go("/login"))),
                        ft.OutlinedButton("Change password", icon=ft.Icons.LOCK_OUTLINE,
                                          on_click=open_change_password),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=12,
                ),
                ft.TextButton("Delete account", icon=ft.Icons.DELETE_FOREVER,
                              style=ft.ButtonStyle(color=ft.Colors.RED_400),
                              on_click=open_delete_account),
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
