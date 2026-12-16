#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.091201
Revised: 2026/12/14 19:31:47.799805

Social view: activity feed of followed users, user search, following list.
"""

import logging
import threading

import flet as ft

from api_client import FEED_PAGE_SIZE, ApiClient, ApiError
from branding import avatar, username_controls
from branding.themes import themed_view
from i18n import tr
from media_labels import format_moment_day, status_verb
from views.lazy_list import fill_chunked
from views.load_failure import failure_with_retry
from views.offset_pages import OffsetPages
from views.social.people_counts import search_row_counts
from views.title.rating_widget import mini_arc_badge
from views.ui import (
    api_error_message,
    back_button,
    handle_401,
    loading_row,
    make_follow_button,
    make_notifier,
    open_user_profile,
    poster_image,
)

_log = logging.getLogger(__name__)

# the Feed / Find / Following tab last open, kept per account across runs
_TAB_KEY = "renar.social.tab"


def _tab_key(user_id: int | None) -> str:
    return f"{_TAB_KEY}.{user_id}" if user_id is not None else _TAB_KEY


async def save_social_tab(api: ApiClient, index: int) -> None:
    try:
        await ft.SharedPreferences().set(_tab_key(api.user_id), index)
    except Exception:
        # the tab still switches this session; it just won't be remembered
        _log.warning("could not save the social tab", exc_info=True)


async def load_social_tab(api: ApiClient) -> int | None:
    try:
        return await ft.SharedPreferences().get(_tab_key(api.user_id))
    except Exception:
        _log.warning("could not read the saved social tab — using the default", exc_info=True)
        return None


# Size reason: over the limits until BACKLOG B61 splits it.
def social_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B61 splits it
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
        text_parts = []
        if entry["media_type"] == "tv_show" and entry.get("episodes_watched"):
            eps = entry["episodes_watched"]
            if entry.get("total_episodes"):
                total = entry["total_episodes"]
                text_parts.append(_("{eps}/1 ep" if total == 1 else "{eps}/{total} eps").format(eps=eps, total=total))
            else:
                text_parts.append(_("1 ep" if eps == 1 else "{eps} eps").format(eps=eps))
        if entry["media_type"] == "book" and entry.get("pages_read"):
            text_parts.append(_("Page {n}").format(n=entry["pages_read"]))
        leading = poster_image(api, entry.get("poster_url"), ft.Icons.MOVIE, width=40, height=60, border_radius=4)

        # Build subtitle: text parts + optional arc rating badge + date fallback.
        sub_controls: list[ft.Control] = []
        if text_parts:
            sub_controls.append(ft.Text(" · ".join(text_parts), size=12, color=ft.Colors.ON_SURFACE_VARIANT))
        if entry.get("rating"):
            if sub_controls:
                sub_controls.append(ft.Text(" · ", size=12, color=ft.Colors.ON_SURFACE_VARIANT))
            sub_controls.append(mini_arc_badge(page, entry["rating"]))
        if not sub_controls:
            sub_controls.append(
                ft.Text(format_moment_day(entry["updated_at"], _), size=12, color=ft.Colors.ON_SURFACE_VARIANT)
            )
        subtitle_widget = ft.Row(sub_controls, spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER)

        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Row(
                    spacing=2,
                    controls=[
                        # TextSpan can't hold a widget, so the badge sits in a
                        # Row right after the username and the rest wraps in
                        # its own expanding Text.
                        *username_controls(entry, page=page, size=14, _=_),
                        ft.Text(f" {verb} {entry['title']}", size=14, weight=ft.FontWeight.W_500, expand=True),
                    ],
                ),
                subtitle=subtitle_widget,
                on_click=lambda e, uid=entry["user_id"]: open_user_profile(page, uid),
            )
        )

    def feed_pages(first: list[dict]) -> OffsetPages:
        """The feed's pages after `first`, asked for as the user scrolls to the end."""
        return OffsetPages(
            lambda offset: api.feed(offset=offset),
            FEED_PAGE_SIZE,
            len(first),
            on_failure=lambda err: isinstance(err, ApiError) and handle_401(page, api, err),
        )

    def render_feed(entries: list[dict]) -> None:
        # a copy: the lazy list appends later pages to the list it is given,
        # and the cache must keep only the first page
        entries = list(entries)
        fill_chunked(
            page,
            feed_column,
            entries,
            feed_tile,
            load_more=feed_pages(entries).load_more,
            empty_state=ft.Container(
                content=ft.Text(_("Your feed is empty — follow people in Find!"), color=ft.Colors.ON_SURFACE_VARIANT),
                padding=30,
                alignment=ft.Alignment.CENTER,
            ),
        )

    latest_feed: dict = {"token": None}

    def retry_feed() -> None:
        feed_column.controls = [loading_row(page)]
        page.update()
        page.run_thread(load_feed)

    def load_feed():
        token = latest_feed["token"] = object()
        cached = api.cache_get("feed")
        if cached is not None:
            render_feed(cached)  # paint the last-known feed instantly, then refresh below
        try:
            entries = api.feed()
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            message = api_error_message(err, _)  # logs the failure, once
            if latest_feed["token"] is not token:
                return  # a newer load is on its way: its answer wins
            if cached is None:
                feed_column.controls = [failure_with_retry(page, message, retry_feed)]
                page.update()
            elif page.route == "/social":  # the last-known feed stays on screen; say the refresh did not happen
                notify(message, error=True)  # (not once the reader has left Social: no toast there)
            return
        if latest_feed["token"] is not token:
            return  # checked before the cache write: a superseded answer must not overwrite the newer one
        if api.cache_set_changed("feed", entries):
            render_feed(entries)  # unchanged data keeps the rows already on screen

    # ---------- find / follow ----------

    def user_tile(u: dict, on_done) -> ft.ListTile:
        button = make_follow_button(u, u["id"], api, page, _, notify, on_done)

        return ft.ListTile(
            leading=avatar(u, 20, api),
            title=ft.Row(username_controls(u, page=page, size=14, _=_, expand=True), spacing=4),
            subtitle=ft.Text(search_row_counts(u, _)),
            trailing=button,
            on_click=lambda e, uid=u["id"]: open_user_profile(page, uid),
        )

    latest_search: dict = {"token": None}

    def do_search():
        q = (search_field.value or "").strip()
        if not q:
            return
        token = latest_search["token"] = object()
        search_results.controls = [loading_row(page)]  # the spinner shows while the search runs
        page.update()
        try:
            users = api.search_users(q)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            if latest_search["token"] is token:
                search_results.controls = []  # the spinner must not outlive a failed search
                page.update()
                notify(api_error_message(err, _), error=True)
            return
        if latest_search["token"] is not token:
            return  # a newer search is on its way: its results win
        search_results.controls = [user_tile(u, do_search) for u in users] if users else [ft.Text(_("No users found"))]
        page.update()

    # a heavy social user can follow hundreds of people — page 1 paints
    # immediately, the rest streams in progressively/on-scroll like the
    # library view, instead of one unbounded fetch blocking the first render
    _FOLLOWING_PAGE_SIZE = 60

    def render_following(users: list[dict], load_more=None) -> None:
        fill_chunked(
            page,
            following_column,
            users,
            lambda u: user_tile(u, load_following),
            empty_state=ft.Text(_("You are not following anyone yet"), color=ft.Colors.ON_SURFACE_VARIANT),
            load_more=load_more,
        )

    # the newest load wins: an earlier tab switch's answer must not paint over it
    latest_following: dict = {"token": None}

    def retry_following() -> None:
        following_column.controls = [loading_row(page)]
        page.update()
        page.run_thread(load_following)

    def show_following_failure(err: Exception) -> None:
        following_column.controls = [failure_with_retry(page, api_error_message(err, _), retry_following)]
        page.update()

    def load_following():
        token = latest_following["token"] = object()

        def current() -> bool:
            return latest_following["token"] is token

        try:
            # me() already ran at login/startup and populated user_id — only
            # fall back to a fresh round-trip if it somehow hasn't
            user_id = api.user_id or api.me()["id"]
            users = api.following(user_id, limit=_FOLLOWING_PAGE_SIZE, offset=0)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            if current():
                show_following_failure(err)
            return
        if not current():
            return  # a newer load is on its way: its list wins

        state = {"offset": len(users), "has_more": len(users) == _FOLLOWING_PAGE_SIZE}
        fetch_lock = threading.Lock()

        def fetch_more() -> list[dict]:
            # guards overlapping scroll-triggered calls from fill_chunked so
            # neither double-fetches a page; a superseded list fetches nothing
            with fetch_lock:
                if not state["has_more"] or not current():
                    return []
                try:
                    more = api.following(user_id, limit=_FOLLOWING_PAGE_SIZE, offset=state["offset"])
                except Exception as err:
                    if isinstance(err, ApiError) and handle_401(page, api, err):
                        return []
                    raise  # the lazy list logs it; a later scroll tries again: the list hasn't ended
                state["offset"] += len(more)
                state["has_more"] = len(more) == _FOLLOWING_PAGE_SIZE
                return more

        # `users` is handed to fill_chunked by reference — fetch_more() extends
        # it in place as the user scrolls, so already-rendered tiles never get
        # rebuilt, new pages just become available for the next chunk
        render_following(users, load_more=fetch_more if state["has_more"] else None)

    # ---------- layout ----------

    feed_tab = ft.Column([feed_column], expand=True)
    find_tab = ft.Column(
        [
            ft.Row([
                search_field,
                ft.IconButton(ft.Icons.SEARCH, tooltip=_("Search"), on_click=lambda e: page.run_thread(do_search)),
            ]),
            search_results,
        ],
        expand=True,
    )
    following_tab = ft.Column([following_column], expand=True)

    def on_tab_change(e: ft.ControlEvent):
        idx = e.control.selected_index
        page.run_task(save_social_tab, api, idx)
        content.content = [feed_tab, find_tab, following_tab][idx]
        if idx == 0:
            page.run_thread(load_feed)
        elif idx == 2:
            if not following_column.controls:
                following_column.controls = [loading_row(page)]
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

    view = themed_view(
        page,
        route="/social",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Social")),
        ),
        controls=[tabs, content],
    )

    async def restore_tab():
        # reopen the tab used last time (the feed loads on its own when the
        # default is kept, the following list when it is the restored one)
        idx = await load_social_tab(api)
        if idx not in (1, 2):
            page.run_thread(load_feed)
            return
        tabs.selected_index = idx
        content.content = [feed_tab, find_tab, following_tab][idx]
        if idx == 2:
            following_column.controls = [loading_row(page)]
            page.run_thread(load_following)
        page.update()

    feed_column.controls = [loading_row(page)]
    page.run_task(restore_tab)
    return view
