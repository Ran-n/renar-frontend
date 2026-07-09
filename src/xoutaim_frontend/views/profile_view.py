#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.950835
Revised: 2026/07/09 08:04:06.524213

Profile view: identity header, quick numbers, and grouped settings list.
"""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar
from i18n import LANGUAGES, apply_lang, flag_image, get_lang, tr
from themes import DEFAULT_THEME, THEME_KEY, THEMES, apply_theme
from views.nav import build_navbar
from views.stats_view import format_watch_time
from views.ui import loading_row, make_notifier, set_field_error

_log = logging.getLogger(__name__)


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
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)

    notify = make_notifier(page)

    def tile(icon, title, on_click, color=None, subtitle=None, trailing_chevron=True):
        return ft.ListTile(
            leading=ft.Icon(icon, color=color),
            title=ft.Text(title, color=color),
            subtitle=ft.Text(subtitle, size=12, color=ft.Colors.ON_SURFACE_VARIANT) if subtitle else None,
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.ON_SURFACE_VARIANT) if trailing_chevron else None,
            on_click=on_click,
        )

    def section(title: str, tiles: list) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Container(
                        content=ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY),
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
            title=ft.Text(_("Theme")),
            content=ft.RadioGroup(
                value=current,
                on_change=on_change,
                content=ft.Column(
                    [ft.Radio(value=k, label=_(v["label"])) for k, v in THEMES.items()],
                    tight=True,
                ),
            ),
            actions=[ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.close(dialog))],
        )
        page.open(dialog)

    def open_language_dialog(e):
        current = get_lang(page)

        def sync_language(code: str):
            try:
                api.update_profile(language=code)
            except Exception:
                # UI already switched; it'll just re-sync next time this
                # dialog is used, or on next login elsewhere
                _log.warning("could not sync language to backend", exc_info=True)

        def choose(code: str):
            page.close(dialog)
            if code != current:
                apply_lang(page, code, api.user_id)
                threading.Thread(target=sync_language, args=(code,), daemon=True).start()
                # rebuild the whole stack in the new language. page.go("/profile")
                # would not work here: navigating to the current route makes Flet
                # reuse the mounted view and skip the retranslated one.
                reload = getattr(page, "reload_views", None)
                if reload:
                    reload()
                else:
                    page.go("/profile")

        def lang_row(code: str, name: str) -> ft.Control:
            selected = code == current
            return ft.Container(
                content=ft.Row(
                    [
                        flag_image(code, height=24),
                        ft.Text(
                            name,
                            size=15,
                            weight=ft.FontWeight.W_600 if selected else None,
                            color=ft.Colors.PRIMARY if selected else None,
                            expand=True,
                        ),
                        ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.PRIMARY) if selected else ft.Container(),
                    ],
                    spacing=14,
                ),
                on_click=lambda e, c=code: choose(c),
                ink=True,
                border_radius=8,
                padding=ft.padding.symmetric(horizontal=8, vertical=10),
            )

        dialog = ft.AlertDialog(
            title=ft.Text(_("Language")),
            content=ft.Column(
                [lang_row(code, name) for code, name in LANGUAGES.items()],
                tight=True,
                width=300,
                spacing=2,
            ),
            actions=[ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.close(dialog))],
        )
        page.open(dialog)

    def open_change_password(e):
        current_tf = ft.TextField(label=_("Current password"), password=True, can_reveal_password=True)
        new_tf = ft.TextField(label=_("New password (min 8 chars)"), password=True, can_reveal_password=True)
        err_text = ft.Text(color=ft.Colors.ERROR, visible=False)

        def save(e):
            try:
                api.change_password(current_tf.value or "", new_tf.value or "")
            except ApiError as err:
                set_field_error(page, err_text, err.detail)
                return
            page.close(dialog)
            notify(_("Password changed"))

        dialog = ft.AlertDialog(
            title=ft.Text(_("Change password")),
            content=ft.Column([current_tf, new_tf, err_text], tight=True, width=320),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: page.close(dialog)),
                ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), on_click=save),
            ],
        )
        page.open(dialog)

    # ---------- layout ----------

    def fill(user, s, social):
        if user is None:
            content.controls.append(ft.Text(_("Could not load profile"), color=ft.Colors.ERROR))
            return

        header = ft.Container(
            content=ft.Column(
                [
                    ft.GestureDetector(
                        content=avatar(user, 44, api),
                        on_tap=lambda e: page.go("/edit-profile"),
                        mouse_cursor=ft.MouseCursor.CLICK,
                    ),
                    ft.Text(user["username"], size=22, weight=ft.FontWeight.BOLD),
                    ft.Text(user["email"], size=13, color=ft.Colors.ON_SURFACE_VARIANT),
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
                _count_col(str(s["total_items"]), _("Saved")),
                _count_col(format_watch_time(s["total_watch_minutes"]), _("Watched")),
            ]
        if social is not None:
            numbers += [
                _count_col(str(social["followers"]), _("Followers")),
                _count_col(str(social["following"]), _("Following")),
            ]
        if numbers:
            content.controls.append(
                ft.Container(
                    content=ft.Row(numbers, alignment=ft.MainAxisAlignment.SPACE_EVENLY),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=14,
                )
            )

        # Language tile carries its own flag indicator instead of a chevron
        lang_code = get_lang(page)
        language_tile = ft.ListTile(
            leading=ft.Icon(ft.Icons.TRANSLATE),
            title=ft.Text(_("Language")),
            subtitle=ft.Text(LANGUAGES[lang_code], size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            trailing=flag_image(lang_code, height=22),
            on_click=open_language_dialog,
        )

        content.controls.extend([
            section(
                _("Account"),
                [
                    tile(
                        ft.Icons.PERSON_OUTLINE,
                        _("Edit profile"),
                        lambda e: page.go("/edit-profile"),
                        subtitle=_("Name, email and photo"),
                    ),
                    tile(ft.Icons.LOCK_OUTLINE, _("Change password"), open_change_password),
                    tile(
                        ft.Icons.MOVE_TO_INBOX,
                        _("Import from TV Time"),
                        lambda e: page.go("/import-tvtime"),
                        subtitle=_("Upload your GDPR export zip"),
                    ),
                ],
            ),
            section(
                _("Social"),
                [
                    tile(ft.Icons.DYNAMIC_FEED, _("Activity feed"), lambda e: page.go("/social")),
                    tile(ft.Icons.NOTIFICATIONS_NONE, _("Notifications"), lambda e: page.go("/notifications")),
                ],
            ),
            section(
                _("Appearance"),
                [
                    tile(ft.Icons.PALETTE_OUTLINED, _("Theme"), open_theme_dialog),
                    language_tile,
                ],
            ),
            section(
                _("Session"),
                [
                    tile(
                        ft.Icons.LOGOUT,
                        _("Sign out"),
                        lambda e: (api.logout(), page.go("/login")),
                        trailing_chevron=False,
                    ),
                ],
            ),
        ])

    def load():
        cached = api.cache_get("profile")
        if cached is not None:
            content.controls.clear()
            fill(*cached)  # paint the last-known profile instantly, then refresh below
            page.update()

        user = s = social = None
        try:
            user = api.me()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
        except Exception:
            # fill() shows "Could not load profile" for whatever stayed None
            _log.warning("profile load failed", exc_info=True)

        if user is not None:
            # stats and the social counters are independent of each other —
            # fetch them at once so the wait is one round-trip, not two
            with ThreadPoolExecutor(max_workers=2) as pool:
                stats_future = pool.submit(api.stats)
                social_future = pool.submit(api.get_user, user["id"])
                try:
                    s = stats_future.result()
                except Exception:
                    _log.warning("could not load stats for profile", exc_info=True)
                try:
                    social = social_future.result()
                except Exception:
                    _log.warning("could not load social counters for profile", exc_info=True)

        if user is None and cached is not None:
            return  # keep showing the stale-but-valid profile rather than an error
        api.cache_set("profile", (user, s, social))
        content.controls.clear()
        fill(user, s, social)
        page.update()

    view = ft.View(
        route="/profile",
        appbar=ft.AppBar(title=ft.Text(_("Profile"))),
        navigation_bar=build_navbar(page, 4),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
