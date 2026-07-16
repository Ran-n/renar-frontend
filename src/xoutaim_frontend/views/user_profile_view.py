#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.642563
Revised: 2026/07/16 09:54:37.825559

Public profile of another user: info, follow button, their library.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar, profile_header_stack, username_controls
from i18n import tr
from media_labels import TYPE_ICONS, status_label
from views.lazy_list import fill_chunked
from views.stats_shared import format_watch_time
from views.ui import back_button, handle_401, loading_row, make_notifier, poster_image, run_action

_log = logging.getLogger(__name__)


def user_profile_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    user_id = page.session.store.get("profile_user_id")
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)

    notify = make_notifier(page)

    def item_card(item: dict) -> ft.Card:
        subtitle = [_(status_label(item["media_type"], item["status"]))]
        if item.get("year"):
            subtitle.append(str(item["year"]))
        if item["media_type"] == "tv_show" and item.get("episodes_watched"):
            total = f"/{item['total_episodes']}" if item.get("total_episodes") else ""
            subtitle.append(_("{eps}{total} eps").format(eps=item["episodes_watched"], total=total))
        if item.get("rating"):
            subtitle.append(f"★ {item['rating']}/10")
        leading = poster_image(
            api,
            item.get("poster_url"),
            TYPE_ICONS.get(item["media_type"], ft.Icons.APPS),
            width=40,
            height=60,
            border_radius=4,
        )
        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(item["title"], weight=ft.FontWeight.W_500),
                subtitle=ft.Text(" · ".join(subtitle)),
            )
        )

    def load():
        try:
            user = api.get_user(user_id)
            items = api.user_media(user_id)
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            _log.warning("could not load user profile for user_id=%r", user_id, exc_info=True)
            content.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return

        follow_btn = ft.IconButton(
            ft.Icons.CHECK_CIRCLE if user["is_following"] else ft.Icons.ADD_CIRCLE_OUTLINE,
            tooltip=_("Unfollow") if user["is_following"] else _("Follow"),
            icon_color=ft.Colors.PRIMARY,
            visible=not user["is_me"],
        )

        def do_toggle():
            if user["is_following"]:
                api.unfollow(user_id)
            else:
                api.follow(user_id)

        def toggle_follow(e):
            run_action(
                page,
                api,
                do_toggle,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
                busy_control=follow_btn,
            )

        follow_btn.on_click = toggle_follow

        header_col = ft.Column(
            [
                avatar(user, 40, api),
                ft.Row(
                    username_controls(user, size=24, weight=ft.FontWeight.BOLD, badge_size=20, _=_),
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                ft.Text(
                    _("{followers} followers · {following} following · {items} saved").format(
                        followers=user["followers"], following=user["following"], items=user["items"]
                    ),
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Text(
                    _("{time} watched").format(time=format_watch_time(user["total_watch_minutes"], _)),
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                follow_btn,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )
        fill_chunked(
            page,
            api,
            content,
            items,
            item_card,
            prefix=[
                profile_header_stack(user, api, header_col, padding=10),
                ft.Text(_("Library"), size=16, weight=ft.FontWeight.W_600),
            ],
            empty_state=ft.Text(_("Nothing saved yet"), color=ft.Colors.ON_SURFACE_VARIANT),
        )

    view = ft.View(
        route="/user",
        appbar=ft.AppBar(
            # reachable from social, comments on titles, and comments on
            # episodes — return to wherever the user actually came from
            leading=back_button(page, fallback="/social"),
            title=ft.Text(_("Profile")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
