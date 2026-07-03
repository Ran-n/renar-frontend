"""Edit profile page: avatar with camera badge, name and email fields."""
import base64
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"


def edit_profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO, expand=True, spacing=20,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
    state: dict = {"user": None}

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

    username_tf = ft.TextField(label="Username", width=340)
    email_tf = ft.TextField(label="Email", width=340)

    # ---------- picture ----------

    def apply_avatar(raw: bytes):
        try:
            state["user"] = api.update_profile(
                avatar_b64=base64.b64encode(raw).decode()
            )
        except ApiError as err:
            notify(err.detail, error=True)
            return
        notify("Photo updated")
        build()

    def on_upload(e: ft.FilePickerUploadEvent):
        if e.progress == 1:
            path = UPLOAD_DIR / e.file_name
            try:
                apply_avatar(path.read_bytes())
            finally:
                try:
                    path.unlink()
                except OSError:
                    pass

    def on_pick(e: ft.FilePickerResultEvent):
        if not e.files:
            return
        f = e.files[0]
        if f.path:  # desktop
            try:
                apply_avatar(Path(f.path).read_bytes())
            except OSError:
                notify("Could not read that file", error=True)
        else:  # web: upload to the flet server first
            notify("Uploading…")
            picker.upload([
                ft.FilePickerUploadFile(f.name,
                                        upload_url=page.get_upload_url(f.name, 600))
            ])

    picker = ft.FilePicker(on_result=on_pick, on_upload=on_upload)
    page.overlay.append(picker)

    def pick_photo(e=None):
        picker.pick_files(allow_multiple=False,
                          allowed_extensions=["png", "jpg", "jpeg", "webp"])

    # ---------- save ----------

    def save(e):
        try:
            api.update_profile(
                username=(username_tf.value or "").strip() or None,
                email=(email_tf.value or "").strip() or None,
            )
        except ApiError as err:
            notify(err.detail, error=True)
            return
        notify("Profile saved")
        page.go("/profile")

    # ---------- layout ----------

    def build():
        user = state["user"]
        avatar_stack = ft.Stack(
            [
                avatar(user, 56),
                ft.Container(
                    content=ft.Icon(ft.Icons.PHOTO_CAMERA, size=18,
                                    color=ft.Colors.ON_PRIMARY),
                    width=36, height=36,
                    bgcolor=ft.Colors.PRIMARY,
                    border_radius=18,
                    alignment=ft.alignment.center,
                    right=0, bottom=0,
                ),
            ],
            width=112, height=112,
        )
        username_tf.value = user["username"]
        email_tf.value = user["email"]
        content.controls = [
            ft.Container(height=12),
            ft.GestureDetector(content=avatar_stack, on_tap=pick_photo,
                               mouse_cursor=ft.MouseCursor.CLICK),
            ft.TextButton("Change photo", icon=ft.Icons.PHOTO_LIBRARY,
                          on_click=pick_photo),
            username_tf,
            email_tf,
            ft.Container(height=4),
            ft.FilledButton("Save changes", width=340, on_click=save),
        ]
        page.update()

    def load():
        try:
            state["user"] = api.me()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            content.controls = [ft.Text("Cannot reach server", color=ft.Colors.RED_400)]
            page.update()
            return
        build()

    view = ft.View(
        route="/edit-profile",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/profile")),
            title=ft.Text("Edit profile"),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [ft.Row([ft.ProgressRing()],
                               alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
