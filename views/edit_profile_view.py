"""Edit profile page: avatar with camera badge, name and email fields."""
import base64
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)  # flet won't create it, and uploads fail without it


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
    photo_status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    def set_status(msg: str, error: bool = False):
        photo_status.value = msg
        photo_status.color = ft.Colors.RED_400 if error else ft.Colors.ON_SURFACE_VARIANT
        page.update()

    # ---------- picture ----------

    def apply_avatar(raw: bytes):
        set_status("Applying…")
        try:
            state["user"] = api.update_profile(
                avatar_b64=base64.b64encode(raw).decode()
            )
        except ApiError as err:
            set_status(err.detail, error=True)
            return
        set_status("Photo updated ✓")
        build()

    def on_upload(e: ft.FilePickerUploadEvent):
        if e.error:
            set_status(f"Upload failed: {e.error}", error=True)
            return
        if e.progress == 1:
            path = UPLOAD_DIR / e.file_name
            try:
                apply_avatar(path.read_bytes())
            except OSError as exc:
                set_status(f"Could not read upload: {exc}", error=True)
            finally:
                try:
                    path.unlink()
                except OSError:
                    pass

    def on_pick(e: ft.FilePickerResultEvent):
        if not e.files:
            set_status("No file selected")
            return
        f = e.files[0]
        if f.path:  # desktop
            try:
                apply_avatar(Path(f.path).read_bytes())
            except OSError:
                set_status("Could not read that file", error=True)
        else:  # web: upload to the flet server first
            set_status("Uploading…")
            try:
                picker.upload([
                    ft.FilePickerUploadFile(
                        f.name, upload_url=page.get_upload_url(f.name, 600))
                ])
            except Exception as exc:
                set_status(f"Upload error: {exc}", error=True)

    picker = ft.FilePicker(on_result=on_pick, on_upload=on_upload)
    page.overlay.append(picker)

    def pick_photo(e=None):
        picker.pick_files(allow_multiple=False,
                          allowed_extensions=["png", "jpg", "jpeg", "webp"])

    # ---------- danger zone ----------

    def open_delete_account(e):
        username = state["user"]["username"]
        confirm_tf = ft.TextField(
            label=f'Type "{username}" to confirm', dense=True,
        )
        err_text = ft.Text(color=ft.Colors.RED_400, visible=False)

        def do_delete(e):
            if (confirm_tf.value or "").strip() != username:
                err_text.value = "Username does not match"
                err_text.visible = True
                page.update()
                return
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
                    confirm_tf,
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
                avatar(user, 56, api),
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
            photo_status,
            username_tf,
            email_tf,
            ft.Container(height=4),
            ft.FilledButton("Save changes", width=340, on_click=save),
            ft.Container(height=40),
            ft.Divider(),
            ft.TextButton(
                "Delete account…",
                style=ft.ButtonStyle(color=ft.Colors.ON_SURFACE_VARIANT),
                on_click=open_delete_account,
            ),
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
