#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.642563
Revised: 2026/12/23 16:26:56.437699

Public profile of another user: info, follow button, their library, and
an overflow menu to report or block them.
"""

import logging

import flet as ft

from api_client import USER_MEDIA_PAGE_SIZE, ApiClient, ApiError
from branding import avatar, header_backdrop, profile_header_stack, username_controls
from branding.themes import themed_view
from i18n import tr
from media_labels import TYPE_ICONS, status_label
from views.lazy_list import apply_on_ui, cancel_fill, fill_chunked
from views.load_failure import failure_with_retry
from views.offset_pages import OffsetPages
from views.profile.badge_shelf import BadgeShelf
from views.profile.crew_line import crew_line
from views.social.block_action import block_menu_item, confirm_block
from views.social.people_counts import profile_counts
from views.social.report_action import ReportCalls, report_menu_item, toggle_report
from views.stats.stats_shared import format_watch_time
from views.title.rating_widget import mini_arc_badge
from views.ui import (
    api_error_message,
    back_button,
    go_back,
    handle_401,
    loading_row,
    make_follow_button,
    make_notifier,
    poster_image,
)

_log = logging.getLogger(__name__)

# where Back (and leaving after a block) lands when /user is the first screen
_FALLBACK_ROUTE = "/social"
# the server answers 410 Gone for an account an admin suspended
_SUSPENDED_STATUS = 410


def _suspended_notice(_) -> ft.Column:
    """The whole profile of a suspended account: one calm line, no name, library,
    stats, follow button or report/block menu."""
    return ft.Column(
        [
            ft.Icon(ft.Icons.PERSON_OFF_OUTLINED, size=48, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(
                _("This account is suspended"),
                size=16,
                color=ft.Colors.ON_SURFACE_VARIANT,
                text_align=ft.TextAlign.CENTER,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER,
        expand=True,
    )


# Size reason: over the limits until BACKLOG B37 splits it.
def user_profile_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    user_id = page.session.store.get("profile_user_id")
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)

    notify = make_notifier(page)
    report_calls = ReportCalls(api.report_user, api.unreport_user, _("Profile reported"))
    appbar = ft.AppBar(
        # reachable from social, comments on titles, and comments on
        # episodes — return to wherever the user actually came from
        leading=back_button(page, fallback=_FALLBACK_ROUTE),
        title=ft.Text(_("Profile")),
    )

    def show_suspended() -> None:
        """The whole screen for a suspended account. A library page still loading must not paint over it, so the
        fill is cancelled first; the menu and the follow button go with the rest of the profile."""
        cancel_fill(content)

        def apply():
            appbar.actions = []
            content.controls = [_suspended_notice(_)]
            page.update()

        apply_on_ui(page, apply)

    def library_failed(err: Exception) -> bool:
        """A library page that fails: a suspended account ends the list with the notice; a 401 signs out."""
        if isinstance(err, ApiError) and err.status_code == _SUSPENDED_STATUS:
            show_suspended()
            return True
        return isinstance(err, ApiError) and handle_401(page, api, err)

    def paint_menu(user: dict) -> None:
        """The AppBar overflow menu (report, block), only on someone else's
        profile: nobody reports or blocks themselves."""
        if user["is_me"]:
            appbar.actions = []
            return

        def report(e):
            toggle_report(
                page, api, notify, _, report_calls, user, on_changed=lambda: (paint_menu(user), page.update())
            )

        def block(e):
            # the profile is a 404 once blocked, so leave it
            confirm_block(page, api, user["id"], user["username"], on_done=lambda: go_back(page, _FALLBACK_ROUTE))

        appbar.actions = [
            ft.PopupMenuButton(
                icon=ft.Icons.MORE_VERT,
                tooltip=_("More options"),
                items=[report_menu_item(_, user, report), block_menu_item(_("Block"), block)],
            )
        ]

    def item_card(item: dict) -> ft.Card:
        text_parts = [_(status_label(item["status"], item["media_type"]))]
        if item.get("year"):
            text_parts.append(str(item["year"]))
        if item["media_type"] == "tv_show" and item.get("episodes_watched"):
            eps = item["episodes_watched"]
            if item.get("total_episodes"):
                total = item["total_episodes"]
                text_parts.append(_("{eps}/1 ep" if total == 1 else "{eps}/{total} eps").format(eps=eps, total=total))
            else:
                text_parts.append(_("1 ep" if eps == 1 else "{eps} eps").format(eps=eps))
        sub_controls: list[ft.Control] = [ft.Text(" · ".join(text_parts), size=12, color=ft.Colors.ON_SURFACE_VARIANT)]
        if item.get("rating"):
            sub_controls += [
                ft.Text(" · ", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                mini_arc_badge(page, item["rating"]),
            ]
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
                subtitle=ft.Row(sub_controls, spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            )
        )

    def retry() -> None:
        content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def load():
        try:
            user = api.get_user(user_id)
            items = api.user_media(user_id)
        except ApiError as err:
            if err.status_code == _SUSPENDED_STATUS:
                _log.info("profile answered 410: the account is suspended")
                show_suspended()
                return
            if handle_401(page, api, err):
                return
            content.controls = [failure_with_retry(page, api_error_message(err, _), retry)]
            page.update()
            return
        except Exception as err:
            content.controls = [failure_with_retry(page, api_error_message(err, _), retry)]
            page.update()
            return

        paint_menu(user)
        follow_btn = make_follow_button(
            user,
            user_id,
            api,
            page,
            _,
            notify,
            load,
            icon_color=ft.Colors.PRIMARY,
            visible=not user["is_me"],
            on_gone=show_suspended,
        )

        header_col = ft.Column(
            [
                avatar(user, 40, api),
                ft.Row(
                    username_controls(
                        user,
                        page=page,
                        size=24,
                        weight=ft.FontWeight.BOLD,
                        badge_size=20,
                        _=_,
                        on_image=bool(header_backdrop(user, api)),
                    ),
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                *crew_line(user, _),
                ft.Text(
                    profile_counts(user, _),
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
        shelf = BadgeShelf(page, api, lambda: api.user_badges(user_id))
        pages = OffsetPages(
            lambda offset: api.user_media(user_id, offset=offset),
            USER_MEDIA_PAGE_SIZE,
            len(items),
            on_failure=library_failed,
        )
        fill_chunked(
            page,
            content,
            items,
            item_card,
            load_more=pages.load_more,
            prefix=[
                profile_header_stack(user, api, header_col, padding=10),
                shelf,
                ft.Text(_("Library"), size=16, weight=ft.FontWeight.W_600),
            ],
            empty_state=ft.Text(_("Nothing saved yet"), color=ft.Colors.ON_SURFACE_VARIANT),
        )
        shelf.load()

    view = themed_view(
        page,
        route="/user",
        appbar=appbar,
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
