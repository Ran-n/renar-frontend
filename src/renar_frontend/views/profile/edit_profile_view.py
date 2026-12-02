#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.097455
Revised: 2026/11/30 08:43:41.986379

Edit profile page: avatar with camera badge, name and email fields.
"""
# File-size reason: functions over the clean-code limits (`edit_profile_view`, `set_status` (bool flag `error`),
# `open_delete_account`) until the split planned in BACKLOG.md B37 lands.

import base64
import logging

import flet as ft

from api_client import ApiClient, ApiError
from api_params import ProfileUpdate
from branding import primary_button, tappable_avatar
from i18n import tr
from views.auth.confirm_code import normalized, stamp_code_sent
from views.auth.current_account import (
    current_account,
    learn_days_left,
    open_confirm_email,
    refresh_account,
    remember_saved,
)
from views.image_position_dialog import open_position_dialog
from views.profile.pending_email import PendingEmailActions, pending_email_notice
from views.ui import (
    api_error_message,
    back_button,
    close_dialog,
    handle_401,
    image_file_picker,
    loading_row,
    make_notifier,
    navigate_safe,
    run_action,
    set_field_error,
    sync_own_settings,
)

_log = logging.getLogger(__name__)


def edit_profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=20,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
    state = {"code_sent": False}

    _ = tr(page)
    notify = make_notifier(page)

    photo_status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    def filled_in(tf: ft.TextField) -> str | None:
        """The text of a field that can't be empty; None after saying so."""
        value = (tf.value or "").strip()
        if not value:
            tf.error = _("Required")
            page.update()
        return value or None

    def save_fields(**fields) -> None:
        email = fields.get("email")
        user = remember_saved(page, api.update_profile(ProfileUpdate(**fields)), email)
        state["code_sent"] = bool(email) and user.get("pending_email") == normalized(email)
        if state["code_sent"]:
            # the current address authorizes the change first
            stamp_code_sent(page, user["email"])
        learn_days_left(page, api)

    rows: dict[str, tuple[ft.TextField, ft.IconButton]] = {}

    def is_stored(field_name: str, value: str) -> bool:
        """Whether saving `value` would change nothing. The current email must
        never be sent as if it were new: alone, it cancels a pending change."""
        stored = current_account(page).get(field_name) or ""
        if field_name == "email":
            return normalized(value) == normalized(stored)
        return value.strip() == stored

    def show_stored(field_name: str) -> None:
        tf, _icon = rows[field_name]
        tf.value = current_account(page).get(field_name) or ""
        for name, (field, save_icon) in rows.items():
            save_icon.disabled = is_stored(name, field.value or "")

    def show_saved(field_name: str) -> None:
        # what the server kept: a new email isn't the email yet
        show_stored(field_name)
        build()
        notify(_("A new code has been sent") if state["code_sent"] else _("Saved"))

    def field_row(label: str, field_name: str) -> tuple[ft.TextField, ft.Row]:
        """A field with its own inline save button, so username/email can be
        saved one at a time instead of only via the combined "Save changes" button."""
        tf = ft.TextField(label=label, expand=True)
        save_icon = ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), disabled=True)

        def on_change(e):
            tf.error = None
            save_icon.disabled = is_stored(field_name, tf.value or "")
            page.update()

        def save_field(e):
            value = filled_in(tf)
            if value is None:
                return
            if is_stored(field_name, value):
                show_stored(field_name)
                page.update()
                return
            run_action(
                page,
                api,
                lambda: save_fields(**{field_name: value}),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=lambda: show_saved(field_name),
                busy_control=save_icon,
            )

        tf.on_change = on_change
        save_icon.on_click = save_field
        rows[field_name] = tf, save_icon
        return tf, ft.Row([tf, save_icon], alignment=ft.MainAxisAlignment.CENTER, width=340)

    username_tf, username_row = field_row(_("Username"), "username")
    email_tf, email_row = field_row(_("Email"), "email")

    def set_status(msg: str, error: bool = False):
        photo_status.value = msg
        photo_status.color = ft.Colors.ERROR if error else ft.Colors.ON_SURFACE_VARIANT
        page.update()

    # ---------- picture ----------

    def apply_avatar(raw: bytes, crop: dict | None):
        set_status(_("Applying…"))

        def do_apply():
            remember_saved(
                page, api.update_profile(ProfileUpdate(avatar_b64=base64.b64encode(raw).decode(), avatar_crop=crop))
            )
            learn_days_left(page, api)

        def on_applied():
            set_status(_("Photo updated ✓"))
            sync_own_settings(page, current_account(page))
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
        username = current_account(page).get("username")
        confirm_tf = ft.TextField(
            label=_('Type "{username}" to confirm').format(username=username),
            dense=True,
        )
        err_text = ft.Text(color=ft.Colors.ERROR, visible=False)
        delete_btn = ft.IconButton(ft.Icons.DELETE_FOREVER, tooltip=_("Delete forever"), icon_color=ft.Colors.ERROR)

        def on_deleted():
            close_dialog(page, dialog)
            # Deletion is deferred (a grace period, not immediate) — the
            # session stays logged in, so route back to Profile instead of
            # Login; it reloads fresh from /auth/me and shows the
            # cancel-deletion banner (see profile_view.py).
            notify(_("Account scheduled for deletion — you can cancel any time before then"))
            navigate_safe(page, "/profile")

        def do_delete(e):
            if (confirm_tf.value or "").strip() != username:
                set_field_error(page, err_text, _("Username does not match"))
                return
            run_action(
                page,
                api,
                api.request_account_deletion,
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
                            "Your account, library, episode history, comments and follows will be deleted "
                            "after a waiting period. Until it ends, you can cancel from your profile."
                        )
                    ),
                    confirm_tf,
                    err_text,
                ],
                tight=True,
                width=320,
            ),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: close_dialog(page, dialog)),
                delete_btn,
            ],
        )
        page.show_dialog(dialog)

    # ---------- save ----------

    save_btn = primary_button(ft.Icons.CHECK, _("Save changes"), width=340)

    def on_saved():
        if state["code_sent"]:
            # stays here: the notice under the fields says what comes next
            show_saved("email")
            return
        notify(_("Profile saved"))
        navigate_safe(page, "/profile")

    def save(e):
        typed = {"username": filled_in(username_tf), "email": filled_in(email_tf)}
        if None in typed.values():
            return
        changed = {name: value for name, value in typed.items() if not is_stored(name, value)}
        if not changed:
            state["code_sent"] = False
            on_saved()
            return
        run_action(
            page,
            api,
            lambda: save_fields(**changed),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_saved,
            busy_control=save_btn,
        )

    save_btn.on_click = save

    # ---------- pending email change ----------

    def on_change_cancelled():
        build()
        notify(_("Email change cancelled"))

    def cancel_change(button: ft.Control):
        run_action(
            page,
            api,
            lambda: save_fields(email=current_account(page)["email"]),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_change_cancelled,
            busy_control=button,
        )

    pending_actions = PendingEmailActions(lambda: open_confirm_email(page), cancel_change)

    # ---------- layout ----------

    def build():
        user = current_account(page)
        notice = pending_email_notice(page, user, pending_actions)
        content.controls = [
            ft.Container(height=12),
            tappable_avatar(user, 56, api, pick_photo, camera_badge=True),
            photo_status,
            username_row,
            email_row,
            *([notice] if notice else []),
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
            refresh_account(page, api)
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(api_error_message(err, _), color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception as err:
            content.controls = [ft.Text(api_error_message(err, _), color=ft.Colors.ERROR)]
            page.update()
            return
        # only here: a new photo repaints the screen too, and must not take
        # away what is being typed
        username_tf.value = current_account(page).get("username") or ""
        email_tf.value = current_account(page).get("email") or ""
        build()

    view = ft.View(
        route="/edit-profile",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Edit profile")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
