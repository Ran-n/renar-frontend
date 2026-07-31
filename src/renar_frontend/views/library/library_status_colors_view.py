#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/20 09:27:54.845985
Revised: 2026/07/21 09:51:29.307869

Library status colors: premium users can override the per-status accent
(Library card badge bar / progress fill) for each of the five watch
statuses. Free accounts keep the fixed theme-accent mapping in
library_view.STATUS_ACCENTS — this page only ever writes
user.status_colors, never touches that default table.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding import needs_halo, premium_icon
from branding.themes import accents
from i18n import tr
from media_labels import STATUS_VALUES, status_label
from views.library.library_view import STATUS_ACCENTS
from views.ui import handle_401, loading_row, make_notifier, run_action

_log = logging.getLogger(__name__)


def library_status_colors_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=14)
    notify = make_notifier(page)

    def mini_card(color: str) -> ft.Container:
        """Small stand-in for a Library poster tile, scaled down — same
        gradient + bottom accent bar as the real card in library_view.py's
        media_tile, so the swatch a user picks here reads exactly like it
        will on the actual grid instead of as an abstract color dot."""
        return ft.Container(
            width=42,
            height=60,
            border_radius=6,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Stack(
                [
                    ft.Container(bgcolor=ft.Colors.OUTLINE_VARIANT, top=0, left=0, right=0, bottom=0),
                    ft.Container(
                        gradient=ft.LinearGradient(
                            begin=ft.Alignment.TOP_CENTER,
                            end=ft.Alignment.BOTTOM_CENTER,
                            colors=[
                                ft.Colors.with_opacity(0, ft.Colors.BLACK),
                                ft.Colors.with_opacity(0.55, ft.Colors.BLACK),
                            ],
                            stops=[0.4, 1.0],
                        ),
                        top=0,
                        left=0,
                        right=0,
                        bottom=0,
                    ),
                    ft.Container(
                        bgcolor=color,
                        height=3,
                        left=0,
                        right=0,
                        bottom=0,
                        border=ft.Border(top=ft.BorderSide(1, ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)))
                        if needs_halo(color)
                        else None,
                    ),
                ],
                expand=True,
            ),
        )

    def swatch(color: str | None, selected: bool, on_pick, default_color: str) -> ft.Container:
        inner = ft.Icon(ft.Icons.REPLAY, size=16, color=ft.Colors.ON_SURFACE_VARIANT) if color is None else None
        return ft.Container(
            content=inner,
            width=30,
            height=30,
            border_radius=15,
            bgcolor=color or default_color,
            border=ft.Border.all(3, ft.Colors.ON_SURFACE) if selected else ft.Border.all(1, ft.Colors.OUTLINE),
            on_click=lambda e, c=color: on_pick(c),
            opacity=1.0 if color is not None else 0.6,
            ink=True,
        )

    def status_row(
        status: str,
        current: str | None,
        default_color: str,
        palette: list[str],
        on_pick,
        locked: bool = False,
    ) -> ft.Container:
        preview_color = current or default_color
        header = [
            mini_card(preview_color),
            ft.Text(_(status_label(None, status)), size=13, weight=ft.FontWeight.W_600, expand=True),
        ]
        header.append(premium_icon(size=16) if locked else ft.Container())
        body = [ft.Row(header, spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        if not locked:
            body.append(
                ft.Row(
                    [swatch(None, current is None, on_pick, default_color)]
                    + [swatch(c, c == current, on_pick, default_color) for c in palette],
                    wrap=True,
                    spacing=8,
                    run_spacing=8,
                )
            )
        return ft.Container(
            content=ft.Column(body, spacing=8),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=14,
            opacity=0.75 if locked else 1.0,
            on_click=(lambda e: page.navigate("/premium")) if locked else None,
            ink=locked,
        )

    def fill(user: dict, palette: list[str]):
        premium = bool(user.get("is_premium"))
        stored = (user.get("status_colors") or {}) if premium else {}
        theme_accents = accents(page)

        def pick(status: str, color: str | None):
            # nothing to invalidate: Library re-fetches the user's own
            # status_colors fresh every time the view is (re)built, since
            # colors aren't part of the cached media-list payload
            run_action(
                page,
                api,
                lambda: api.update_premium_style(status_colors={status: color}),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
            )

        if premium:
            rows = [
                status_row(
                    s,
                    stored.get(s),
                    theme_accents[STATUS_ACCENTS[s]],
                    palette,
                    lambda c, s=s: pick(s, c),
                )
                for s in STATUS_VALUES
            ]
            content.controls = [
                ft.Text(
                    _("Choose an accent color for each status. It shows up as the badge bar on Library cards."),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                *rows,
            ]
        else:
            content.controls = [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCK_OUTLINE, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            _("Custom status colors are a Premium feature."),
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                            expand=True,
                        ),
                    ],
                    spacing=8,
                ),
                ft.OutlinedButton(
                    _("Unlock with Premium"),
                    icon=ft.Icons.WORKSPACE_PREMIUM,
                    on_click=lambda e: page.navigate("/premium"),
                ),
                *[status_row(s, None, theme_accents[STATUS_ACCENTS[s]], [], None, locked=True) for s in STATUS_VALUES],
            ]
        page.update()

    def load():
        try:
            user = api.me()
            palette = api.premium_palette() if user.get("is_premium") else []
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            log_api_failure(_log, "library status colors page load failed")
            content.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        fill(user, palette)

    view = ft.View(
        route="/library-status-colors",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/profile")),
            title=ft.Text(_("Status colors")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
