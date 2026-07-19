#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.079500
Revised: 2026/07/19 03:24:54.416796

Episode detail page: still image, synopsis, guest cast and comments.

Browsable even when the show isn't in the user's library yet (`item_id` is
then None and the watched/rate/rewatch controls are hidden).
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient
from i18n import get_lang, tr
from views.title.comments_widget import build_comments
from views.title.episode_still_picker import open_episode_still_picker
from views.title.people_row import build_people_row
from views.title.rating_dialog import open_rating_dialog
from views.ui import back_button, backdrop_banner, corner_edit_button, loading_row, make_notifier, run_action

_log = logging.getLogger(__name__)


def episode_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    ctx: dict = page.session.store.get("episode_ctx") or {}
    tmdb_id: int = ctx.get("tmdb_id")
    item_id: int | None = ctx.get("item_id")
    show_title: str = ctx.get("show_title", "?")
    season: int = ctx.get("season")
    episode: int = ctx.get("episode")
    back_route: str = ctx.get("back", "/title")

    state: dict = {"ep": None, "watch": None, "eps": None, "custom_still_url": None}
    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
    title_text = ft.Text(_("Episode"))

    def open_series(e=None):
        ctx_out = {"back": "/episode"}
        if item_id:
            ctx_out["item_id"] = item_id
        else:
            ctx_out["catalog"] = {"tmdb_id": tmdb_id, "title": show_title}
            ctx_out["media_type"] = "tv_show"
        page.session.store.set("title_ctx", ctx_out)
        page.navigate("/title")

    title_button = ft.Container(
        content=title_text,
        on_click=open_series if tmdb_id else None,
        ink=bool(tmdb_id),
        border_radius=6,
        padding=ft.Padding.symmetric(horizontal=4),
    )

    # Reused across build() calls within the same episode: rebuilding the
    # comments widget would refetch the thread and discard a half-typed
    # draft; the guest cast never changes after load. load() clears these
    # whenever it moves to a different episode (prev/next).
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

        title_text.value = f"{show_title} · {season}×{episode:02d}"

        still_url = state["custom_still_url"] or ep.get("still_url")

        still_edit_button = None
        if item_id:

            def on_still_changed(updated: dict):
                state["custom_still_url"] = updated["still_url"]
                build()

            still_edit_button = corner_edit_button(
                ft.Icons.IMAGE_OUTLINED,
                _("Change episode still"),
                lambda e: open_episode_still_picker(
                    page, api, item_id, tmdb_id, season, episode, state["custom_still_url"], on_still_changed
                ),
                top=10,
                right=10,
            )

        still = backdrop_banner(
            page,
            api,
            still_url,
            overlay_content=ft.Column(
                [
                    ft.Text(ep["name"], size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, max_lines=2),
                    ft.Text(ep.get("air_date") or "", size=13, color=ft.Colors.WHITE_70),
                ],
                spacing=2,
            ),
            edit_button=still_edit_button,
            size="w300",
            zoom_size="original",
        )

        watch = state["watch"]
        controls = [c for c in [still] if c is not None]
        if not still_url:
            controls += [
                ft.Text(ep["name"], size=20, weight=ft.FontWeight.BOLD),
                ft.Text(ep.get("air_date") or "", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
            ]

        if item_id:

            def toggle(e):
                now_watched = state["watch"] is None

                def on_toggled():
                    state["watch"] = (
                        {"season": season, "episode": episode, "rating": None, "rewatch_count": 0}
                        if now_watched
                        else None
                    )
                    build()

                run_action(
                    page,
                    api,
                    lambda: api.set_episode(item_id, season, episode, watched=now_watched),
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_toggled,
                )

            def rate(e):
                def save(value: int):
                    def on_rated():
                        state["watch"] = {
                            **(state["watch"] or {}),
                            "season": season,
                            "episode": episode,
                            "rating": value,
                        }
                        build()

                    run_action(
                        page,
                        api,
                        lambda: api.set_episode(item_id, season, episode, watched=True, rating=value),
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_rated,
                    )

                open_rating_dialog(
                    page, _("Rate {name}").format(name=ep["name"]), (state["watch"] or {}).get("rating"), save
                )

            def do_rewatch(e):
                def on_rewatched():
                    w = state["watch"] or {"season": season, "episode": episode, "rating": None}
                    w["rewatch_count"] = (w.get("rewatch_count") or 0) + 1
                    state["watch"] = w
                    build()

                run_action(
                    page,
                    api,
                    lambda: api.rewatch(item_id, season, episode),
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_rewatched,
                )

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
                page, api, notify, "tv_show", tmdb_id, ep["name"], season=season, episode=episode, scroll_container=body
            )
        controls += [section(_("Comments")), cached["comments"]]

        body.controls = controls
        page.update()

    def load():
        # comments/guest cast are cached per-episode below; a fresh load()
        # (initial or after prev/next) always means a different episode
        cached["comments"] = None
        cached["guest_row"] = None

        # the season and the user's watch history are independent — fetch both
        # at once so the spinner shows for one round-trip, not two
        with ThreadPoolExecutor(max_workers=2) as pool:
            eps_future = pool.submit(api.tmdb_season, tmdb_id, season, get_lang(page))
            watched_future = pool.submit(api.list_episodes, item_id) if item_id else None
            try:
                eps = eps_future.result()
            except Exception:
                _log.warning("could not load episode %d×%02d for tmdb_id=%r", season, episode, tmdb_id, exc_info=True)
                body.controls = [ft.Text(_("Could not load this episode"), color=ft.Colors.ERROR)]
                page.update()
                return
            state["eps"] = eps
            state["ep"] = next((e for e in eps if e["episode"] == episode), None)

            state["custom_still_url"] = None
            if watched_future is not None:
                try:
                    watched_data = watched_future.result()
                    state["watch"] = next(
                        (w for w in watched_data["watched"] if w["season"] == season and w["episode"] == episode),
                        None,
                    )
                    state["custom_still_url"] = next(
                        (
                            s["still_url"]
                            for s in watched_data.get("custom_stills", [])
                            if s["season"] == season and s["episode"] == episode
                        ),
                        None,
                    )
                except Exception:
                    _log.warning("could not load watch history for item_id=%r", item_id, exc_info=True)
                    state["watch"] = None

        build()

    def go_to(direction: int):
        """direction is -1 (previous episode) or +1 (next episode). Steps
        within the loaded season list first; only hits the API again when
        crossing a season boundary."""
        nonlocal season, episode
        eps = state["eps"] or []
        idx = next((i for i, e in enumerate(eps) if e["episode"] == episode), None)
        new_idx = None if idx is None else idx + direction
        if idx is not None and 0 <= new_idx < len(eps):
            episode = eps[new_idx]["episode"]
            load()
            return

        target_season = season + direction
        if target_season < 1:
            notify(_("No more episodes"))
            return
        try:
            adj_eps = api.tmdb_season(tmdb_id, target_season, language=get_lang(page))
        except Exception:
            _log.warning("could not load adjacent season %d for tmdb_id=%r", target_season, tmdb_id, exc_info=True)
            adj_eps = None
        if not adj_eps:
            notify(_("No more episodes"))
            return
        season = target_season
        episode = adj_eps[0]["episode"] if direction > 0 else adj_eps[-1]["episode"]
        load()

    def nav_click(direction: int):
        def handler(e):
            body.controls = [loading_row(page)]
            page.update()
            page.run_thread(lambda: go_to(direction))

        return handler

    # Swipe right-to-left advances to the next episode; swipe left-to-right
    # goes back — mirrors a gallery/carousel. primary_velocity is Flutter's
    # signed speed along the drag axis: negative == moving left.
    SWIPE_THRESHOLD = 200

    def on_swipe_end(e: ft.DragEndEvent):
        v = e.primary_velocity or 0
        if v <= -SWIPE_THRESHOLD:
            nav_click(1)(e)  # right-to-left (negative velocity) → next episode
        elif v >= SWIPE_THRESHOLD:
            nav_click(-1)(e)  # left-to-right (positive velocity) → previous episode

    swipe_area = ft.GestureDetector(content=body, on_horizontal_drag_end=on_swipe_end, expand=True)

    view = ft.View(
        route="/episode",
        appbar=ft.AppBar(
            leading=back_button(page, back_route),
            title=title_button,
        ),
        controls=[swipe_area],
        padding=16,
    )
    body.controls = [loading_row(page)]
    page.run_thread(load)
    return view
