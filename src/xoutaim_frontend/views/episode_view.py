#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.079500
Revised: 2026/07/08 18:07:36.821782

Episode detail page: still image, synopsis, guest cast and comments.

Browsable even when the show isn't in the user's library yet (`item_id` is
then None and the watched/rate/rewatch controls are hidden).
"""

from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from views.comments_widget import build_comments
from views.people_row import build_people_row
from views.rating_dialog import open_rating_dialog
from views.ui import loading_row, make_notifier, poster_image


def episode_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    ctx: dict = page.session.get("episode_ctx") or {}
    tmdb_id: int = ctx.get("tmdb_id")
    item_id: int | None = ctx.get("item_id")
    season: int = ctx.get("season")
    episode: int = ctx.get("episode")
    back_route: str = ctx.get("back", "/title")

    state: dict = {"ep": None, "watch": None}
    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
    title_text = ft.Text(_("Episode"))

    # Built once and reused across build() calls: rebuilding the comments
    # widget would refetch the thread and discard a half-typed draft; the
    # guest cast never changes after load.
    cached: dict = {"comments": None, "guest_row": None}

    notify = make_notifier(page)

    def section(label: str) -> ft.Text:
        return ft.Text(label, size=16, weight=ft.FontWeight.W_600)

    def build():
        ep = state["ep"]
        if ep is None:
            body.controls = [ft.Text(_("Episode not found"), color=ft.Colors.ERROR)]
            page.update()
            return

        title_text.value = f"S{season:02d}E{episode:02d}"

        # TMDB stills are 16:9, so 400x225 matches the image's natural shape
        still = poster_image(
            api, ep.get("still_url"), ft.Icons.MOVIE, width=400, height=225, size=None, border_radius=12, icon_size=40
        )

        watch = state["watch"]
        controls = [
            still,
            ft.Text(ep["name"], size=20, weight=ft.FontWeight.BOLD),
            ft.Text(ep.get("air_date") or "", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
        ]

        if item_id:

            def toggle(e):
                now_watched = state["watch"] is None
                try:
                    api.set_episode(item_id, season, episode, watched=now_watched)
                except ApiError as err:
                    notify(err.detail, error=True)
                    return
                state["watch"] = (
                    {"season": season, "episode": episode, "rating": None, "rewatch_count": 0} if now_watched else None
                )
                build()

            def rate(e):
                def save(value: int):
                    try:
                        api.set_episode(item_id, season, episode, watched=True, rating=value)
                    except ApiError as err:
                        notify(err.detail, error=True)
                        return
                    state["watch"] = {**(state["watch"] or {}), "season": season, "episode": episode, "rating": value}
                    build()

                open_rating_dialog(
                    page, _("Rate {name}").format(name=ep["name"]), (state["watch"] or {}).get("rating"), save
                )

            def do_rewatch(e):
                try:
                    api.rewatch(item_id, season, episode)
                except ApiError as err:
                    notify(err.detail, error=True)
                    return
                w = state["watch"] or {"season": season, "episode": episode, "rating": None}
                w["rewatch_count"] = (w.get("rewatch_count") or 0) + 1
                state["watch"] = w
                build()

            rating = (watch or {}).get("rating")
            rewatch_count = (watch or {}).get("rewatch_count") or 0
            check_btn = ft.IconButton(
                icon=ft.Icons.CHECK_CIRCLE if watch is not None else ft.Icons.RADIO_BUTTON_UNCHECKED,
                icon_color=ft.Colors.PRIMARY if watch is not None else ft.Colors.ON_SURFACE_VARIANT,
                icon_size=28,
                tooltip=_("Mark unwatched") if watch is not None else _("Mark watched"),
                on_click=toggle,
            )
            actions_row = [check_btn]
            if watch is not None:
                actions_row.append(
                    ft.IconButton(
                        icon=ft.Icons.STAR if rating else ft.Icons.STAR_BORDER,
                        icon_color=ft.Colors.PRIMARY if rating else ft.Colors.ON_SURFACE_VARIANT,
                        icon_size=26,
                        badge=str(rating) if rating else None,
                        tooltip=_("Your rating: {rating}/10").format(rating=rating) if rating else _("Rate"),
                        on_click=rate,
                    )
                )
                actions_row.append(
                    ft.IconButton(
                        icon=ft.Icons.REPLAY,
                        icon_size=24,
                        badge=str(rewatch_count) if rewatch_count else None,
                        tooltip=_("Mark as rewatched"),
                        on_click=do_rewatch,
                    )
                )
            controls.append(ft.Row(actions_row, alignment=ft.MainAxisAlignment.START, spacing=0))

        if ep.get("overview"):
            controls += [section(_("Overview")), ft.Text(ep["overview"], size=14)]

        if ep.get("guest_stars"):
            if cached["guest_row"] is None:
                cached["guest_row"] = build_people_row(ep["guest_stars"], api)
            controls += [section(_("Guest cast")), cached["guest_row"]]

        if cached["comments"] is None:
            cached["comments"] = build_comments(
                page, api, notify, "tv_show", tmdb_id, ep["name"], season=season, episode=episode
            )
        controls += [section(_("Comments")), cached["comments"]]

        body.controls = controls
        page.update()

    def load():
        # the season and the user's watch history are independent — fetch both
        # at once so the spinner shows for one round-trip, not two
        with ThreadPoolExecutor(max_workers=2) as pool:
            eps_future = pool.submit(api.tmdb_season, tmdb_id, season)
            watched_future = pool.submit(api.list_episodes, item_id) if item_id else None
            try:
                eps = eps_future.result()
            except Exception:
                body.controls = [ft.Text(_("Could not load this episode"), color=ft.Colors.ERROR)]
                page.update()
                return
            state["ep"] = next((e for e in eps if e["episode"] == episode), None)

            if watched_future is not None:
                try:
                    watched_data = watched_future.result()
                    state["watch"] = next(
                        (w for w in watched_data["watched"] if w["season"] == season and w["episode"] == episode),
                        None,
                    )
                except Exception:
                    state["watch"] = None

        build()

    view = ft.View(
        route="/episode",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.go(back_route)),
            title=title_text,
        ),
        controls=[body],
        padding=16,
    )
    body.controls = [loading_row()]
    page.run_thread(load)
    return view
