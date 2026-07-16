#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.091201
Revised: 2026/07/16 09:54:37.332508

Social view: activity feed of followed users, user search, following list.
"""

import logging
import threading

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar, badge_icon, username_controls
from i18n import tr
from media_labels import status_verb
from views.lazy_list import fill_chunked
from views.ui import handle_401, loading_row, make_notifier, open_user_profile, poster_image, run_action

_log = logging.getLogger(__name__)


def social_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    feed_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    search_results = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    following_column = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    search_field = ft.TextField(
        label=_("Find people"),
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_submit=lambda e: page.run_thread(do_search),
    )

    notify = make_notifier(page)

    # ---------- feed ----------

    def feed_tile(entry: dict) -> ft.Card:
        verb = _(status_verb(entry))
        detail_parts = []
        if entry["media_type"] == "tv_show" and entry.get("episodes_watched"):
            total = f"/{entry['total_episodes']}" if entry.get("total_episodes") else ""
            detail_parts.append(_("{eps}{total} eps").format(eps=entry["episodes_watched"], total=total))
        if entry.get("rating"):
            detail_parts.append(f"★ {entry['rating']}/10")
        leading = poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE, width=40, height=60, border_radius=4)
        badge = badge_icon(entry, size=14, _=_)

        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Row(
                    spacing=2,
                    controls=[
                        # TextSpan can't hold a widget, so the badge sits in a
                        # Row right after the username and the rest wraps in
                        # its own expanding Text.
                        ft.Text(
                            entry["username"],
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=entry.get("name_color"),
                        ),
                        *([badge] if badge is not None else []),
                        ft.Text(f" {verb} {entry['title']}", size=14, weight=ft.FontWeight.W_500, expand=True),
                    ],
                ),
                subtitle=ft.Text(" · ".join(detail_parts) or entry["updated_at"][:10]),
                on_click=lambda e, uid=entry["user_id"]: open_user_profile(page, uid),
            )
        )

    def render_feed(entries: list[dict]) -> None:
        fill_chunked(
            page,
            api,
            feed_column,
            entries,
            feed_tile,
            empty_state=ft.Container(
                content=ft.Text(_("Your feed is empty — follow people in Find!"), color=ft.Colors.ON_SURFACE_VARIANT),
                padding=30,
                alignment=ft.Alignment.CENTER,
            ),
        )

    def load_feed():
        cached = api.cache_get("feed")
        if cached is not None:
            render_feed(cached)  # paint the last-known feed instantly, then refresh below
        try:
            entries = api.feed()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            if cached is None:
                feed_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
                page.update()
            return
        except Exception:
            _log.warning("could not load social feed", exc_info=True)
            if cached is None:
                feed_column.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
                page.update()
            return
        if api.cache_set_changed("feed", entries):
            render_feed(entries)  # unchanged data keeps the rows already on screen

    # ---------- find / follow ----------

    def user_tile(u: dict, on_done) -> ft.ListTile:
        def do_toggle():
            if u["is_following"]:
                api.unfollow(u["id"])
            else:
                api.follow(u["id"])

        def toggle(e):
            run_action(
                page,
                api,
                do_toggle,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_done,
                busy_control=button,
            )

        button = ft.IconButton(
            ft.Icons.CHECK_CIRCLE if u["is_following"] else ft.Icons.ADD_CIRCLE_OUTLINE,
            tooltip=_("Unfollow") if u["is_following"] else _("Follow"),
            on_click=toggle,
        )

        return ft.ListTile(
            leading=avatar(u, 20, api),
            title=ft.Row(username_controls(u, size=14, _=_, expand=True), spacing=4),
            subtitle=ft.Text(
                _("{items} saved · {followers} followers").format(items=u["items"], followers=u["followers"])
            ),
            trailing=button,
            on_click=lambda e, uid=u["id"]: open_user_profile(page, uid),
        )

    def do_search():
        q = (search_field.value or "").strip()
        if not q:
            return
        try:
            users = api.search_users(q)
        except ApiError as err:
            if not handle_401(page, api, err):
                notify(err.detail, error=True)
            return
        except Exception:
            _log.warning("user search failed", exc_info=True)
            notify(_("Cannot reach server"), error=True)
            return
        api.prefetch_images([u.get("avatar") for u in users])  # in parallel, not one per tile
        search_results.controls = [user_tile(u, do_search) for u in users] if users else [ft.Text(_("No users found"))]
        page.update()

    # a heavy social user can follow hundreds of people — page 1 paints
    # immediately, the rest streams in progressively/on-scroll like the
    # library view, instead of one unbounded fetch blocking the first render
    _FOLLOWING_PAGE_SIZE = 60

    def render_following(users: list[dict], load_more=None) -> None:
        fill_chunked(
            page,
            api,
            following_column,
            users,
            lambda u: user_tile(u, load_following),
            empty_state=ft.Text(_("You are not following anyone yet"), color=ft.Colors.ON_SURFACE_VARIANT),
            load_more=load_more,
        )

    def load_following():
        try:
            # me() already ran at login/startup and populated user_id — only
            # fall back to a fresh round-trip if it somehow hasn't
            user_id = api.user_id or api.me()["id"]
        except ApiError as err:
            if handle_401(page, api, err):
                return
            following_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            _log.warning("could not resolve user_id for following list", exc_info=True)
            following_column.controls = [ft.Text(_("Cannot reach server"))]
            page.update()
            return

        def fetch_page(offset: int) -> list[dict]:
            return api.following(user_id, limit=_FOLLOWING_PAGE_SIZE, offset=offset)

        try:
            users = fetch_page(0)
        except ApiError as err:
            if handle_401(page, api, err):
                return
            following_column.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            _log.warning("could not load following list", exc_info=True)
            following_column.controls = [ft.Text(_("Cannot reach server"))]
            page.update()
            return
        api.prefetch_images([u.get("avatar") for u in users])  # in parallel, not one per tile

        state = {"offset": len(users), "has_more": len(users) == _FOLLOWING_PAGE_SIZE}
        fetch_lock = threading.Lock()

        def fetch_more() -> list[dict]:
            # shared by the background loop below and any scroll-triggered
            # fetch from fill_chunked, so neither double-fetches a page
            with fetch_lock:
                if not state["has_more"]:
                    return []
                try:
                    more = fetch_page(state["offset"])
                except Exception:
                    _log.warning("following fetch_more failed at offset %d", state["offset"], exc_info=True)
                    state["has_more"] = False
                    return []
                api.prefetch_images([u.get("avatar") for u in more])
                state["offset"] += len(more)
                state["has_more"] = len(more) == _FOLLOWING_PAGE_SIZE
                return more

        # `users` is handed to fill_chunked by reference — the background
        # loop below extends it in place, so already-rendered tiles never
        # get rebuilt, new pages just become available for the next scroll
        render_following(users, load_more=fetch_more if state["has_more"] else None)

        while state["has_more"]:
            more = fetch_more()
            if not more:
                break
            users.extend(more)

    # ---------- layout ----------

    feed_tab = ft.Column([feed_column], expand=True)
    find_tab = ft.Column(
        [
            ft.Row([search_field, ft.IconButton(ft.Icons.SEARCH, on_click=lambda e: page.run_thread(do_search))]),
            search_results,
        ],
        expand=True,
    )
    following_tab = ft.Column([following_column], expand=True)

    def on_tab_change(e: ft.ControlEvent):
        idx = e.control.selected_index
        content.content = [feed_tab, find_tab, following_tab][idx]
        if idx == 0:
            page.run_thread(load_feed)
        elif idx == 2:
            page.run_thread(load_following)
        page.update()

    content = ft.Container(content=feed_tab, expand=True)
    tabs = ft.Tabs(
        length=3,
        selected_index=0,
        on_change=on_tab_change,
        content=ft.TabBar(
            tabs=[
                ft.Tab(label=_("Feed"), icon=ft.Icons.DYNAMIC_FEED),
                ft.Tab(label=_("Find"), icon=ft.Icons.PERSON_SEARCH),
                ft.Tab(label=_("Following"), icon=ft.Icons.GROUP),
            ]
        ),
    )

    view = ft.View(
        route="/social",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/profile")),
            title=ft.Text(_("Social")),
        ),
        controls=[tabs, content],
    )
    feed_column.controls = [loading_row()]
    page.run_thread(load_feed)
    return view
