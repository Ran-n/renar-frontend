#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 08:30:14.250068
Revised: 2026/12/07 17:22:55.944248

Episode label style: pick how season/episode numbers are shown next to
episode titles (Upcoming, Title, Episode) — e.g. "1×05" vs "S01E05" vs
"Season 1 · Episode 5". Same premium-gated style-picker shape as
home_progress_style_view.py, just without the color pickers.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from api_params import ProfileUpdate
from branding import premium_icon
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, EPISODE_LABEL_STYLES, format_episode_label
from i18n import tr
from views.ui import (
    api_error_message,
    back_button,
    handle_401,
    loading_row,
    make_notifier,
    run_action,
    sync_own_settings,
)

_log = logging.getLogger(__name__)

_PREVIEW_SEASON = 1
_PREVIEW_EPISODE = 5


# Size reason: over the limits until BACKLOG B38 splits it.
def episode_label_style_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=14)
    notify = make_notifier(page)

    # Size reason: over the limits until BACKLOG B38 splits it.
    def fill(user: dict):
        premium = bool(user.get("is_premium"))
        current_style = (
            user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE) if premium else DEFAULT_EPISODE_LABEL_STYLE
        )

        def choose_style(key: str):
            if key == current_style:
                return

            def on_synced():
                api.cache_invalidate("home")
                load()

            run_action(
                page,
                api,
                lambda: api.update_profile(ProfileUpdate(episode_label_style=key)),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_synced,
            )

        def row_preview(what: str) -> ft.Container:
            """Mockup of an Upcoming/Library row — same poster+title+meta shape
            those screens actually render, so the style choice reads in context
            instead of as an abstract format string."""
            return ft.Container(
                content=ft.Row(
                    [
                        ft.Container(width=36, height=50, border_radius=6, bgcolor=ft.Colors.OUTLINE_VARIANT),
                        ft.Column(
                            [
                                ft.Text("Breaking Bad", size=13, weight=ft.FontWeight.W_600, max_lines=1),
                                ft.Text(what, size=11, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=1),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=10,
                ),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                border_radius=8,
                padding=8,
            )

        def style_option(key: str, spec: dict) -> ft.Container:
            selected = key == current_style
            locked = spec.get("premium") and not premium
            if locked:
                trailing = premium_icon(size=18)
            elif selected:
                trailing = ft.Icon(ft.Icons.CHECK_CIRCLE, size=20, color=ft.Colors.PRIMARY)
            else:
                trailing = ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=20, color=ft.Colors.ON_SURFACE_VARIANT)
            preview = format_episode_label(key, _PREVIEW_SEASON, _PREVIEW_EPISODE, page)
            return ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(_(spec["label"]), size=14, weight=ft.FontWeight.W_700, expand=True),
                                trailing,
                            ],
                        ),
                        row_preview(f"{preview} · Say My Name"),
                    ],
                    spacing=8,
                ),
                bgcolor=(
                    ft.Colors.with_opacity(0.12, ft.Colors.PRIMARY) if selected else ft.Colors.SURFACE_CONTAINER_HIGHEST
                ),
                border=ft.Border.all(2, ft.Colors.PRIMARY) if selected else None,
                border_radius=14,
                padding=12,
                on_click=(lambda e: page.navigate("/premium")) if locked else (lambda e, k=key: choose_style(k)),
                ink=True,
                opacity=1.0 if not locked else 0.75,
                tooltip=_("Requires Premium") if locked else None,
            )

        options = [style_option(k, v) for k, v in EPISODE_LABEL_STYLES.items()]

        content.controls = [
            ft.Text(
                _("Choose how season and episode numbers show up next to episode titles."),
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            *options,
        ]
        page.update()

    def load():
        try:
            user = api.me()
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
        # Every style pick routes back through this same `load()` on
        # success (see `choose_style`'s `on_synced`) — syncing here once,
        # right after the fetch that's about to render, keeps the
        # `settings_changed` echo that PATCH triggers from landing as a
        # second, redundant `reload_views()` (see `sync_own_settings`).
        sync_own_settings(page, user)
        fill(user)

    view = ft.View(
        route="/episode-label-style",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Episode label")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
