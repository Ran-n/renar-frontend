#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/20 13:20:00.000000
Revised: 2026/07/21 09:51:28.911166

Email confirmation code entry — reached from register_view (right after
account creation) and from login_view (when /auth/login 403s with
"email_not_confirmed", the grace period having expired). See
routers/auth.py's /auth/confirm-email + /auth/resend-confirmation on the
backend, and their docstrings for why both are credential- (username +
password), not token-based: an unconfirmed account past its grace period has
no way to obtain a token at all otherwise.
"""

import asyncio
import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import animated_logo, drawing_logo, primary_button
from i18n import tr
from views.auth.auth_views import complete_login
from views.ui import make_notifier, set_field_error

_log = logging.getLogger(__name__)


def confirm_email_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    draft = getattr(page, "_auth_draft", {})
    username = (draft.get("username") or "").strip()
    password = draft.get("password") or ""

    if not username or not password:
        # Lost state — e.g. the app was killed and relaunched mid-flow, or
        # this route was reached directly. Nothing to confirm with; send the
        # user back rather than build a form that can only ever 401.
        return ft.View(
            route="/confirm-email",
            controls=[
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(_("Please log in again to continue."), size=16),
                            ft.TextButton(_("Back to login"), on_click=lambda e: page.navigate("/login")),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=16,
                    ),
                    expand=True,
                    alignment=ft.Alignment.CENTER,
                ),
            ],
        )

    # Mutable, not a plain local: do_edit_email's closure needs to update it
    # after a successful edit, and info_text's initial value below needs to
    # read it before that closure even exists.
    email_state = {"value": draft.get("email") or ""}

    def _sent_to_text() -> str:
        if email_state["value"]:
            return _("We sent a code to {email}.").format(email=email_state["value"])
        return _("We sent a confirmation code to your email.")

    code = ft.TextField(
        label=_("6-digit code"),
        autofocus=True,
        width=320,
        max_length=6,
        keyboard_type=ft.KeyboardType.NUMBER,
        text_align=ft.TextAlign.CENTER,
    )
    info_text = ft.Text(_sent_to_text(), size=13, text_align=ft.TextAlign.CENTER)
    error_text = ft.Text(color=ft.Colors.ERROR, visible=False)

    async def do_edit_email(e):
        email_field = ft.TextField(label=_("Email"), value=email_state["value"], width=280, autofocus=True)
        dialog_error = ft.Text(color=ft.Colors.ERROR, visible=False)

        async def save(ev):
            new_email = (email_field.value or "").strip()
            if not new_email:
                set_field_error(page, dialog_error, _("Enter an email address"))
                return
            try:
                result = await asyncio.to_thread(api.change_unconfirmed_email, username, password, new_email)
                email_state["value"] = result["email"]
                draft["email"] = result["email"]
                info_text.value = _sent_to_text()
                code.value = ""
                error_text.visible = False
                page.pop_dialog()
                page.update()
                notify(_("A new code has been sent"))
            except ApiError as err:
                set_field_error(page, dialog_error, err.detail)
            except Exception:
                _log.warning("change-unconfirmed-email request failed", exc_info=True)
                set_field_error(page, dialog_error, _("Cannot reach server — is the backend running?"))

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(_("Edit email address")),
                content=ft.Column([email_field, dialog_error], tight=True, width=280),
                actions=[
                    ft.TextButton(_("Cancel"), on_click=lambda e: page.pop_dialog()),
                    ft.TextButton(_("Save"), on_click=lambda e: page.run_task(save, e)),
                ],
            )
        )

    confirm_button = primary_button(ft.Icons.CHECK_CIRCLE, _("Confirm"), on_click=None)
    loading_ring = animated_logo(24, page=page)
    loading_overlay = ft.Container(loading_ring, alignment=ft.Alignment.CENTER, width=320, height=48, visible=False)
    notify = make_notifier(page)

    def set_busy(busy: bool):
        code.disabled = busy
        confirm_button.disabled = busy
        confirm_button.icon_color = ft.Colors.TRANSPARENT if busy else None
        loading_overlay.visible = busy
        page.update()

    async def do_confirm(e):
        error_text.visible = False
        entered = (code.value or "").strip()
        if len(entered) != 6:
            set_field_error(page, error_text, _("Enter the 6-digit code"))
            return
        set_busy(True)
        try:
            result = await asyncio.to_thread(api.confirm_email, username, password, entered)
            if result.get("status") == "change_pending_new_email":
                # the OLD address just authorized the change — not done yet:
                # a fresh code was sent to the NEW address, still on this screen
                code.value = ""
                info_text.value = _("Now check your new email address for another code.")
                page.update()
                notify(_("A new code was sent to your new email address"))
            else:
                await asyncio.to_thread(api.login, username, password)
                await complete_login(page, api)
        except ApiError as err:
            set_field_error(page, error_text, err.detail)
        except Exception:
            _log.warning("confirm-email request failed", exc_info=True)
            set_field_error(page, error_text, _("Cannot reach server — is the backend running?"))
        finally:
            set_busy(False)

    async def do_resend(e):
        try:
            await asyncio.to_thread(api.resend_confirmation, username, password)
            notify(_("A new code has been sent"))
        except ApiError as err:
            notify(err.detail, error=True)
        except Exception:
            _log.warning("resend-confirmation request failed", exc_info=True)
            notify(_("Cannot reach server — is the backend running?"), error=True)

    confirm_button.on_click = do_confirm
    code.on_submit = do_confirm

    form = ft.Column(
        [
            drawing_logo(96, page=page),
            ft.Text(_("Confirm your email"), size=28, weight=ft.FontWeight.BOLD),
            ft.Container(height=8),
            info_text,
            ft.TextButton(_("Wrong email? Edit"), on_click=lambda e: page.run_task(do_edit_email, e)),
            ft.Container(height=8),
            code,
            error_text,
            ft.Container(height=10),
            ft.Stack([confirm_button, loading_overlay]),
            ft.TextButton(_("Resend code"), on_click=do_resend),
            ft.IconButton(ft.Icons.ARROW_BACK, tooltip=_("Back to login"), on_click=lambda e: page.navigate("/login")),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    return ft.View(
        route="/confirm-email",
        controls=[ft.Container(content=form, expand=True, alignment=ft.Alignment.CENTER)],
    )
