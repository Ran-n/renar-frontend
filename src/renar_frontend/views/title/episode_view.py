#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.079500
Revised: 2026/07/28 13:09:48.905741

Episode detail page: still image, synopsis, guest cast and comments.

Browsable even when the show isn't in the user's library yet (`item_id` is
then None and the watched/rate/rewatch controls are hidden).
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, format_episode_label
from i18n import get_lang, tr
from views.title.comments_widget import build_comments
from views.title.episode_still_picker import open_episode_still_picker
from views.title.mark_earlier_dialog import open_mark_earlier_dialog, open_unmark_later_dialog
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

    state: dict = {
        "ep": None,
        "watch": None,
        "eps": None,
        "watched_all": {},
        "custom_still_url": None,
        "custom_still_source_url": None,
        "episode_style": DEFAULT_EPISODE_LABEL_STYLE,
    }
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

        title_text.value = f"{show_title} · {format_episode_label(state['episode_style'], season, episode, page)}"

        still_url = state["custom_still_url"] or ep.get("still_url")

        still_edit_button = None
        if item_id:

            def on_still_changed(updated: dict):
                state["custom_still_url"] = updated["still_url"]
                state["custom_still_source_url"] = updated.get("still_source_url")
                build()

            still_edit_button = corner_edit_button(
                ft.Icons.IMAGE_OUTLINED,
                _("Change episode still"),
                lambda e: open_episode_still_picker(
                    page,
                    api,
                    item_id,
                    tmdb_id,
                    season,
                    episode,
                    state["custom_still_url"],
                    state["custom_still_source_url"],
                    ep.get("still_url"),
                    on_still_changed,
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

            def mark_earlier_gap():
                # Offer to catch up any unwatched episodes before this one —
                # within the currently loaded season, and in every earlier
                # season too (fetched fresh here since only the current
                # season's episode list is cached in state), so a user
                # skipping ahead — including straight into a new season —
                # doesn't leave gaps behind.
                eps = state["eps"] or []
                current_gap = [
                    prev
                    for prev in eps
                    if prev["episode"] < episode and (season, prev["episode"]) not in state["watched_all"]
                ]

                earlier_gap: dict[int, list[int]] = {}
                if season > 1:
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        futures = {
                            s: pool.submit(api.tmdb_season, tmdb_id, s, get_lang(page)) for s in range(1, season)
                        }
                        for s, fut in futures.items():
                            try:
                                season_eps = fut.result()
                            except Exception:
                                _log.warning(
                                    "could not load season %d for tmdb_id=%r while checking earlier gaps",
                                    s,
                                    tmdb_id,
                                    exc_info=True,
                                )
                                continue
                            missing = [
                                e["episode"] for e in season_eps if (s, e["episode"]) not in state["watched_all"]
                            ]
                            if missing:
                                earlier_gap[s] = missing

                total_gap = len(current_gap) + sum(len(v) for v in earlier_gap.values())
                if total_gap == 0:
                    return

                def on_confirm():
                    errors: list[int] = []

                    def mark_all_gaps():
                        for s, episodes in earlier_gap.items():
                            try:
                                api.bulk_episodes(item_id, s, episodes, watched=True)
                            except Exception:
                                _log.warning("could not bulk-mark season %d for item_id=%r", s, item_id, exc_info=True)
                                errors.append(s)
                        if current_gap:
                            try:
                                api.bulk_episodes(
                                    item_id, season, [prev["episode"] for prev in current_gap], watched=True
                                )
                            except Exception:
                                _log.warning(
                                    "could not bulk-mark season %d for item_id=%r", season, item_id, exc_info=True
                                )
                                errors.append(season)
                        # Refresh from the server rather than reconstructing
                        # state by hand — with several sequential requests in
                        # flight, a partial failure must never leave the UI
                        # claiming episodes are watched that the server
                        # didn't actually save (or vice versa).
                        watched_data = api.list_episodes(item_id)
                        state["watched_all"] = {(w["season"], w["episode"]): w for w in watched_data["watched"]}
                        state["watch"] = state["watched_all"].get((season, episode))

                    def on_done():
                        build()
                        if errors:
                            notify(_("Could not mark all earlier episodes — please try again"), error=True)

                    run_action(
                        page,
                        api,
                        mark_all_gaps,
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_done,
                    )

                open_mark_earlier_dialog(page, total_gap, on_confirm)

            def mark_later_gap():
                # Any episode already marked watched that comes after this
                # one — same season or any later season. Unlike the
                # earlier-gap case, this needs no extra fetch at all:
                # state["watched_all"] already spans the whole show (from
                # list_episodes), so later watched episodes are just a
                # filter over it, not something that has to be looked up
                # season by season.
                later = [
                    (s, e)
                    for (s, e) in state["watched_all"]
                    if (s, e) != (season, episode) and (s > season or (s == season and e > episode))
                ]
                if not later:
                    return

                def on_confirm():
                    errors: list[int] = []

                    def unmark_all_later():
                        by_season: dict[int, list[int]] = {}
                        for s, e in later:
                            by_season.setdefault(s, []).append(e)
                        for s, episodes in by_season.items():
                            try:
                                api.bulk_episodes(item_id, s, episodes, watched=False)
                            except Exception:
                                _log.warning(
                                    "could not bulk-unmark season %d for item_id=%r", s, item_id, exc_info=True
                                )
                                errors.append(s)
                        # Same reasoning as mark_earlier_gap's refresh: a
                        # partial failure across several sequential requests
                        # must never leave the UI out of sync with the server.
                        watched_data = api.list_episodes(item_id)
                        state["watched_all"] = {(w["season"], w["episode"]): w for w in watched_data["watched"]}
                        state["watch"] = state["watched_all"].get((season, episode))

                    def on_done():
                        build()
                        if errors:
                            notify(_("Could not unmark all later episodes — please try again"), error=True)

                    run_action(
                        page,
                        api,
                        unmark_all_later,
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_done,
                    )

                open_unmark_later_dialog(page, len(later), on_confirm)

            def toggle(e):
                w = state["watch"]
                rw = (w or {}).get("rewatch_count") or 0

                if w is not None and rw > 0:
                    # Already rewatched at least once — step down one
                    # rewatch instead of jumping straight to fully
                    # unwatched, same as the season-list rows.
                    def on_undone():
                        state["watch"] = {**w, "rewatch_count": rw - 1}
                        state["watched_all"][(season, episode)] = state["watch"]
                        build()

                    run_action(
                        page,
                        api,
                        lambda: api.undo_rewatch(item_id, season, episode),
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_undone,
                    )
                    return

                now_watched = w is None

                def on_toggled():
                    state["watch"] = (
                        {"season": season, "episode": episode, "rating": None, "rewatch_count": 0}
                        if now_watched
                        else None
                    )
                    if state["watch"] is None:
                        state["watched_all"].pop((season, episode), None)
                    else:
                        state["watched_all"][(season, episode)] = state["watch"]
                    build()
                    if now_watched:
                        mark_earlier_gap()
                    else:
                        mark_later_gap()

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
            # Long-pressing the checkmark once watched logs a rewatch
            # (badge shows the count), same as the season-list rows — no
            # separate rewatch icon needed. Tapping it again steps a
            # rewatched episode down by one instead of fully unwatching it
            # (see toggle()); only once rewatch_count is back to 0 does a
            # tap actually unmark the episode.
            if watch is None:
                check_tooltip = _("Mark watched")
            elif rewatch_count > 0:
                check_tooltip = _("Tap to undo last rewatch · long-press to log another")
            else:
                check_tooltip = _("Tap to unmark · long-press to log a rewatch")
            check_btn = ft.IconButton(
                icon=ft.Icons.CHECK_CIRCLE if watch is not None else ft.Icons.RADIO_BUTTON_UNCHECKED,
                icon_color=ft.Colors.PRIMARY if watch is not None else ft.Colors.ON_SURFACE_VARIANT,
                icon_size=28,
                badge=str(rewatch_count) if rewatch_count else None,
                tooltip=check_tooltip,
                on_click=toggle,
                on_long_press=(lambda e: do_rewatch(e)) if watch is not None else None,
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

        # the season, the user's watch history and their (premium-gated)
        # episode label style are all independent — fetch together so the
        # spinner shows for one round-trip, not three. The style is
        # re-derived from a fresh /auth/me on every load() rather than
        # trusted from a cache, so a lapsed subscription can't keep a
        # premium format showing indefinitely for the life of the app
        # process (same reasoning as home_view.py's equivalent fetch).
        with ThreadPoolExecutor(max_workers=3) as pool:
            eps_future = pool.submit(api.tmdb_season, tmdb_id, season, get_lang(page))
            watched_future = pool.submit(api.list_episodes, item_id) if item_id else None
            me_future = pool.submit(api.me)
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
            state["custom_still_source_url"] = None
            if watched_future is not None:
                try:
                    watched_data = watched_future.result()
                    state["watched_all"] = {(w["season"], w["episode"]): w for w in watched_data["watched"]}
                    state["watch"] = state["watched_all"].get((season, episode))
                    custom_still = next(
                        (
                            s
                            for s in watched_data.get("custom_stills", [])
                            if s["season"] == season and s["episode"] == episode
                        ),
                        None,
                    )
                    if custom_still is not None:
                        state["custom_still_url"] = custom_still["still_url"]
                        state["custom_still_source_url"] = custom_still.get("still_source_url")
                except Exception:
                    _log.warning("could not load watch history for item_id=%r", item_id, exc_info=True)
                    state["watch"] = None
                    state["watched_all"] = {}

            try:
                user = me_future.result()
                state["episode_style"] = (
                    user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE)
                    if user.get("is_premium")
                    else DEFAULT_EPISODE_LABEL_STYLE
                )
            except Exception:
                _log.warning("could not refresh episode label style — using free default", exc_info=True)
                state["episode_style"] = DEFAULT_EPISODE_LABEL_STYLE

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
