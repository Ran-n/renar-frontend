#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.097455
Revised: 2026/07/16 09:54:36.537852

Edit profile page: avatar with camera badge, name and email fields.
"""

import base64
import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar, primary_button
from i18n import tr
from views.image_position_dialog import open_position_dialog
from views.ui import (
    handle_401,
    image_file_picker,
    loading_row,
    make_notifier,
    navigate_safe,
    run_action,
    set_field_error,
)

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

    def apply_avatar(raw: bytes, crop: dict | None):
        set_status(_("Applying…"))

        def do_apply():
            state["user"] = api.update_profile(avatar_b64=base64.b64encode(raw).decode(), avatar_crop=crop)

        def on_applied():
            set_status(_("Photo updated ✓"))
            build()

        run_action(
            page,
            api,
            do_apply,
            on_error=lambda msg: set_status(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_applied,
        )

    def position_avatar(raw: bytes):
        open_position_dialog(page, raw, aspect=1.0, on_confirm=apply_avatar, _=_, circular=True)

    pick_photo = image_file_picker(page, position_avatar, set_status, _)

    # ---------- danger zone ----------

    def open_delete_account(e):
        username = state["user"]["username"]
        confirm_tf = ft.TextField(
            label=_('Type "{username}" to confirm').format(username=username),
            dense=True,
        )
        err_text = ft.Text(color=ft.Colors.ERROR, visible=False)
        delete_btn = ft.IconButton(ft.Icons.DELETE_FOREVER, tooltip=_("Delete forever"), icon_color=ft.Colors.ERROR)

        def on_deleted():
            page.pop_dialog()
            navigate_safe(page, "/login")

        def do_delete(e):
            if (confirm_tf.value or "").strip() != username:
                set_field_error(page, err_text, _("Username does not match"))
                return
            run_action(
                page,
                api,
                api.delete_account,
                on_error=lambda msg: set_field_error(page, err_text, msg),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_deleted,
                busy_control=delete_btn,
            )

        delete_btn.on_click = do_delete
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
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.pop_dialog()),
                delete_btn,
            ],
        )
        page.show_dialog(dialog)

    # ---------- save ----------

    save_btn = primary_button(ft.Icons.CHECK, _("Save changes"), width=340)

    def on_saved():
        notify(_("Profile saved"))
        navigate_safe(page, "/profile")

    def save(e):
        run_action(
            page,
            api,
            lambda: api.update_profile(
                username=(username_tf.value or "").strip() or None,
                email=(email_tf.value or "").strip() or None,
            ),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_saved,
            busy_control=save_btn,
        )

    save_btn.on_click = save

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
                    alignment=ft.Alignment.CENTER,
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
            photo_status,
            username_tf,
            email_tf,
            ft.Container(height=4),
            save_btn,
            ft.Container(height=40),
            ft.Divider(),
            ft.TextButton(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.DELETE_FOREVER, color=ft.Colors.RED),
                        ft.Text(_("Delete account…"), color=ft.Colors.RED, weight=ft.FontWeight.BOLD),
                    ],
                    spacing=8,
                    tight=True,
                ),
                tooltip=_("Delete account…"),
                on_click=open_delete_account,
            ),
        ]
        page.update()

    def load():
        try:
            state["user"] = api.me()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            _log.warning("could not load user for edit profile", exc_info=True)
            content.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        build()

    view = ft.View(
        route="/edit-profile",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/profile")),
            title=ft.Text(_("Edit profile")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
