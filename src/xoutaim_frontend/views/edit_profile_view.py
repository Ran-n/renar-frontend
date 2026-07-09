#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.097455
Revised: 2026/07/08 18:07:37.191975

Edit profile page: avatar with camera badge, name and email fields.
"""

import base64
import logging
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar, primary_button
from i18n import tr
from views.ui import loading_row, make_notifier, set_field_error

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)  # flet won't create it, and uploads fail without it

_log = logging.getLogger(__name__)


def edit_profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=20,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
    state: dict = {"user": None}

    _ = tr(page)
    notify = make_notifier(page)

    username_tf = ft.TextField(label=_("Username"), width=340)
    email_tf = ft.TextField(label=_("Email"), width=340)
    photo_status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    def set_status(msg: str, error: bool = False):
        photo_status.value = msg
        photo_status.color = ft.Colors.ERROR if error else ft.Colors.ON_SURFACE_VARIANT
        page.update()

    # ---------- picture ----------

    def apply_avatar(raw: bytes):
        set_status(_("Applying…"))
        try:
            state["user"] = api.update_profile(avatar_b64=base64.b64encode(raw).decode())
        except ApiError as err:
            set_status(err.detail, error=True)
            return
        set_status(_("Photo updated ✓"))
        build()

    def on_upload(e: ft.FilePickerUploadEvent):
        if e.error:
            set_status(_("Upload failed: {error}").format(error=e.error), error=True)
            return
        if e.progress == 1:
            path = UPLOAD_DIR / e.file_name
            try:
                apply_avatar(path.read_bytes())
            except OSError as exc:
                set_status(_("Could not read upload: {error}").format(error=exc), error=True)
            finally:
                try:
                    path.unlink()
                except OSError:
                    _log.warning("could not delete uploaded temp file %s", path, exc_info=True)

    def on_pick(e: ft.FilePickerResultEvent):
        if not e.files:
            set_status(_("No file selected"))
            return
        f = e.files[0]
        if f.path:  # desktop
            try:
                apply_avatar(Path(f.path).read_bytes())
            except OSError:
                set_status(_("Could not read that file"), error=True)
        else:  # web: upload to the flet server first
            set_status(_("Uploading…"))
            try:
                picker.upload([ft.FilePickerUploadFile(f.name, upload_url=page.get_upload_url(f.name, 600))])
            except Exception as exc:
                set_status(_("Upload error: {error}").format(error=exc), error=True)

    picker = ft.FilePicker(on_result=on_pick, on_upload=on_upload)
    page.overlay.append(picker)

    def pick_photo(e=None):
        picker.pick_files(allow_multiple=False, allowed_extensions=["png", "jpg", "jpeg", "webp"])

    # ---------- danger zone ----------

    def open_delete_account(e):
        username = state["user"]["username"]
        confirm_tf = ft.TextField(
            label=_('Type "{username}" to confirm').format(username=username),
            dense=True,
        )
        err_text = ft.Text(color=ft.Colors.ERROR, visible=False)

        def do_delete(e):
            if (confirm_tf.value or "").strip() != username:
                set_field_error(page, err_text, _("Username does not match"))
                return
            try:
                api.delete_account()
            except ApiError as err:
                set_field_error(page, err_text, err.detail)
                return
            page.close(dialog)
            page.go("/login")

        dialog = ft.AlertDialog(
            title=ft.Text(_("Delete account?")),
            content=ft.Column(
                [
                    ft.Text(
                        _(
                            "This permanently removes your account, library, episode history, "
                            "comments and follows. There is no undo."
                        )
                    ),
                    confirm_tf,
                    err_text,
                ],
                tight=True,
                width=320,
            ),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.close(dialog)),
                ft.IconButton(
                    ft.Icons.DELETE_FOREVER, tooltip=_("Delete forever"), icon_color=ft.Colors.ERROR, on_click=do_delete
                ),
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
        notify(_("Profile saved"))
        page.go("/profile")

    # ---------- layout ----------

    def build():
        user = state["user"]
        avatar_stack = ft.Stack(
            [
                avatar(user, 56, api),
                ft.Container(
                    content=ft.Icon(ft.Icons.PHOTO_CAMERA, size=18, color=ft.Colors.ON_PRIMARY),
                    width=36,
                    height=36,
                    bgcolor=ft.Colors.PRIMARY,
                    border_radius=18,
                    alignment=ft.alignment.center,
                    right=0,
                    bottom=0,
                ),
            ],
            width=112,
            height=112,
        )
        username_tf.value = user["username"]
        email_tf.value = user["email"]
        content.controls = [
            ft.Container(height=12),
            ft.GestureDetector(content=avatar_stack, on_tap=pick_photo, mouse_cursor=ft.MouseCursor.CLICK),
            ft.IconButton(ft.Icons.PHOTO_LIBRARY, tooltip=_("Change photo"), on_click=pick_photo),
            photo_status,
            username_tf,
            email_tf,
            ft.Container(height=4),
            primary_button(ft.Icons.CHECK, _("Save changes"), on_click=save, width=340),
            ft.Container(height=40),
            ft.Divider(),
            ft.IconButton(
                ft.Icons.DELETE_OUTLINE,
                tooltip=_("Delete account…"),
                icon_color=ft.Colors.ON_SURFACE_VARIANT,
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
            content.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            content.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        build()

    view = ft.View(
        route="/edit-profile",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.go("/profile")),
            title=ft.Text(_("Edit profile")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
