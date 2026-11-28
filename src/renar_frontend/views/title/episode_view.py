#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:32.079500
Revised: 2026/11/25 09:42:32.255478

Episode detail page: still image, synopsis, guest cast and comments.

Browsable even when the show isn't in the user's library yet (`item_id` is
then None and the watched/rate/rewatch controls are hidden).
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, accents, format_episode_label
from i18n import get_lang, tr
from media_labels import episode_air_status_fact, format_air_date, is_future_episode
from share import share_title_card
from views.single_action import SingleAction
from views.title.comments_widget import build_comments
from views.title.episode_still_picker import open_episode_still_picker
from views.title.mark_earlier_dialog import open_mark_earlier_dialog, open_unmark_later_dialog
from views.title.people_row import build_people_row
from views.title.rating_dialog import open_rating_dialog
from views.title.rating_history_dialog import open_rating_history_dialog
from views.title.rating_widget import clamp_rating, rating_badges_row, rating_icon_button
from views.title.rewatch_widget import open_rewatch_history_dialog, rewatch_icon_button
from views.ui import (
    back_button,
    backdrop_banner,
    corner_edit_button,
    handle_401,
    loading_row,
    make_notifier,
    run_action,
)

_log = logging.getLogger(__name__)


def episode_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    ctx: dict = page.session.store.get("episode_ctx") or {}
    tmdb_id: int = ctx.get("tmdb_id")
    item_id: int | None = ctx.get("item_id")
    show_title: str = ctx.get("show_title", "?")
    show_poster_url: str | None = ctx.get("show_poster_url")
    show_status: tuple[str, bool] | None = ctx.get("show_status")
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
        "ep_ratings": {"average": None, "count": 0},
        "history_failed": False,
        "busy": False,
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
    share_button = ft.IconButton(ft.Icons.SHARE_OUTLINED, tooltip=_("Share"))

    # Reused across build() calls within the same episode: rebuilding the
    # comments widget would refetch the thread and discard a half-typed
    # draft; the guest cast never changes after load. load() clears these
    # whenever it moves to a different episode (prev/next).
    cached: dict = {"comments": None, "guest_row": None}

    notify = make_notifier(page)

    def section(label: str) -> ft.Text:
        return ft.Text(label, size=16, weight=ft.FontWeight.W_600)

    def set_watch(where: tuple[int, int], watch: dict | None):
        """Record what is now known of one episode's watch, whether or not it
        is still the one on screen."""
        if watch is None:
            state["watched_all"].pop(where, None)
        else:
            state["watched_all"][where] = watch
        if where == (season, episode):
            state["watch"] = watch

    def repaint():
        # while the next episode is on its way, its own load() repaints
        if not state["busy"]:
            build()

    def build():
        # The handlers below may finish after the viewer moved on to another
        # episode: they act on the episode they were drawn for, never on
        # whichever one is on screen by then.
        here = here_season, here_episode = season, episode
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
                if here != (season, episode):
                    return  # the viewer moved on; that episode's load reads its own still
                state["custom_still_url"] = updated["still_url"]
                state["custom_still_source_url"] = updated.get("still_source_url")
                repaint()

            still_edit_button = corner_edit_button(
                ft.Icons.IMAGE_OUTLINED,
                _("Change episode still"),
                lambda e: open_episode_still_picker(
                    page,
                    api,
                    item_id,
                    tmdb_id,
                    here_season,
                    here_episode,
                    state["custom_still_url"],
                    state["custom_still_source_url"],
                    ep.get("still_url"),
                    on_still_changed,
                ),
                top=10,
                right=10,
            )

        # visible "Unaired" callout instead of a plain air date — the
        # disabled watched-checkmark below is a quiet guard, not a label a
        # viewer would notice at a glance (see TODO.md's
        # "Not-yet-released content" item).
        unaired_ep = is_future_episode(ep.get("air_date"))
        aired_on = format_air_date(ep["air_date"], _) if ep.get("air_date") else ""
        muted_color = ft.Colors.WHITE_70 if still_url else ft.Colors.ON_SURFACE_VARIANT
        air_date_banner_text = ft.Text(
            f"{_('Unaired')} · {aired_on}" if unaired_ep else aired_on,
            size=13,
            color=accents(page)["yellow"] if unaired_ep else muted_color,
            weight=ft.FontWeight.W_600 if unaired_ep else None,
        )

        still = backdrop_banner(
            page,
            api,
            still_url,
            overlay_content=ft.Column(
                [
                    ft.Text(
                        ep["name"],
                        size=20,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.WHITE if still_url else None,
                        max_lines=2,
                    ),
                    air_date_banner_text,
                ],
                spacing=2,
            ),
            edit_button=still_edit_button,
            size="w300",
            zoom_size="original",
        )

        watch = state["watch"]
        # Same overall/Renar/TMDB badge trio as title_view's show/film page,
        # just at episode granularity: TMDB's own per-episode vote_average,
        # Renar's per-episode community average (every user's own
        # EpisodeWatch.rating for this exact episode, via /media/episode-
        # ratings), and a votes-weighted blend of the two when both exist.
        tmdb_vote = ep.get("vote_average")
        tmdb_vote_count = ep.get("vote_count") or 0
        ep_ratings = state["ep_ratings"]
        renar_avg = ep_ratings.get("average")
        renar_count = ep_ratings.get("count") or 0
        badge_pairs: list[tuple[str | None, int | float | None, str | None]] = []
        if renar_avg and tmdb_vote:
            total_votes = renar_count + tmdb_vote_count
            if total_votes > 0:
                overall = (float(renar_avg) * renar_count + float(tmdb_vote) * tmdb_vote_count) / total_votes
            else:
                overall = (float(renar_avg) + float(tmdb_vote)) / 2
            badge_pairs.append(("overall", round(overall), None))
        if renar_avg:
            renar_tip = _("{count} ratings").format(count=renar_count) if renar_count else None
            badge_pairs.append(("renar", renar_avg, renar_tip))
        if tmdb_vote:
            badge_pairs.append(("tmdb", tmdb_vote, None))
        scores_row = rating_badges_row(page, badge_pairs)
        scores_row.visible = bool(badge_pairs)

        overall_rating = (
            badge_pairs[0][1] if badge_pairs and badge_pairs[0][0] == "overall" else (renar_avg or tmdb_vote)
        )
        overall_source = (
            "overall" if (renar_avg and tmdb_vote) else ("renar" if renar_avg else ("tmdb" if tmdb_vote else None))
        )
        episode_status_text, episode_status_kind = episode_air_status_fact(ep.get("air_date"), _)
        share_button.on_click = lambda e: share_title_card(
            page,
            api,
            title=ep["name"],
            poster_url=show_poster_url,
            backdrop_url=still_url,
            air_date=aired_on or None,
            rating=overall_rating,
            rating_source=overall_source,
            # the viewer's own grade for this episode, used instead when they
            # chose to share their own rating; read at tap time
            own_rating=(state["watch"] or {}).get("rating"),
            # "TV Show · Episode" — episodes only ever belong to a TV show
            # (never a film), so the eyebrow leads with that same media-type
            # word the title/film card's own eyebrow uses, then the more
            # specific "Episode" after it — not just "Episode" alone, which
            # read as a category label floating with no media type attached.
            # Composed from the two existing translation keys rather than a
            # new combined phrase, so no locale needs a fresh string for it.
            kind=f"{_('TV Show')} · {_('Episode')}",
            show_name=show_title,
            show_status=show_status,
            episode_label=format_episode_label(state["episode_style"], season, episode, page),
            # the episode's own aired/unaired fact — separate from show_status
            # above (the show's overall production status): a still-airing
            # show can have plenty of already-aired episodes, and a soon-
            # ending show can still have an unaired episode queued up
            extra_meta=[episode_status_text] if episode_status_text else None,
            episode_status_kind=episode_status_kind,
        )
        controls = [c for c in [still] if c is not None]
        if still is None:
            controls += [
                ft.Text(ep["name"], size=20, weight=ft.FontWeight.BOLD),
                air_date_banner_text,
            ]
        if scores_row.visible:
            controls.append(scores_row)

        if item_id and state["history_failed"]:
            # no watch buttons: marking from a guess could wipe a saved rating
            controls.append(
                ft.Row([
                    ft.Text(_("Could not load what you have watched"), color=ft.Colors.ERROR, expand=True),
                    ft.IconButton(ft.Icons.REFRESH, tooltip=_("Try again"), on_click=reload),
                ])
            )
        elif item_id:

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
                    if prev["episode"] < here_episode
                    and (here_season, prev["episode"]) not in state["watched_all"]
                    and not is_future_episode(prev.get("air_date"))
                ]

                earlier_gap: dict[int, list[int]] = {}
                if here_season > 1:
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        futures = {
                            s: pool.submit(api.tmdb_season, tmdb_id, s, get_lang(page)) for s in range(1, here_season)
                        }
                        for s, fut in futures.items():
                            try:
                                season_eps = fut.result()
                            except Exception:
                                log_api_failure(
                                    _log,
                                    "could not load season %d for tmdb_id=%r while checking earlier gaps",
                                    s,
                                    tmdb_id,
                                )
                                continue
                            missing = [
                                e["episode"]
                                for e in season_eps
                                if (s, e["episode"]) not in state["watched_all"]
                                and not is_future_episode(e.get("air_date"))
                            ]
                            if missing:
                                earlier_gap[s] = missing

                total_gap = len(current_gap) + sum(len(v) for v in earlier_gap.values())
                if total_gap == 0 or here != (season, episode):
                    return

                def on_confirm():
                    errors: list[int] = []

                    def mark_all_gaps():
                        for s, episodes in earlier_gap.items():
                            try:
                                api.bulk_episodes(item_id, s, episodes, watched=True)
                            except Exception:
                                log_api_failure(_log, "could not bulk-mark season %d for item_id=%r", s, item_id)
                                errors.append(s)
                        if current_gap:
                            try:
                                api.bulk_episodes(
                                    item_id, here_season, [prev["episode"] for prev in current_gap], watched=True
                                )
                            except Exception:
                                log_api_failure(
                                    _log, "could not bulk-mark season %d for item_id=%r", here_season, item_id
                                )
                                errors.append(here_season)
                        # Refresh from the server rather than reconstructing
                        # state by hand — with several sequential requests in
                        # flight, a partial failure must never leave the UI
                        # claiming episodes are watched that the server
                        # didn't actually save (or vice versa).
                        watched_data = api.list_episodes(item_id)
                        state["watched_all"] = {(w["season"], w["episode"]): w for w in watched_data["watched"]}
                        state["watch"] = state["watched_all"].get((season, episode))

                    def on_done():
                        repaint()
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
                    if (s, e) != here and (s > here_season or (s == here_season and e > here_episode))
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
                                log_api_failure(_log, "could not bulk-unmark season %d for item_id=%r", s, item_id)
                                errors.append(s)
                        # Same reasoning as mark_earlier_gap's refresh: a
                        # partial failure across several sequential requests
                        # must never leave the UI out of sync with the server.
                        watched_data = api.list_episodes(item_id)
                        state["watched_all"] = {(w["season"], w["episode"]): w for w in watched_data["watched"]}
                        state["watch"] = state["watched_all"].get((season, episode))

                    def on_done():
                        repaint()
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

            # a second tap must not undo two rewatches or ask twice
            saving = SingleAction(page, api, lambda msg: notify(msg, error=True))

            def toggle(e):
                w = state["watch"]
                rw = (w or {}).get("rewatch_count") or 0

                if w is not None and rw > 0:
                    # Already rewatched at least once — step down one
                    # rewatch instead of jumping straight to fully
                    # unwatched, same as the season-list rows. The backend
                    # also clears any rating on this same tap (see
                    # undo_rewatch's docstring) so the rating never survives
                    # an "unmark" the user thought was complete.
                    holder: dict = {}

                    def on_undone():
                        set_watch(here, {**w, "rewatch_count": rw - 1, "rating": None})
                        repaint()
                        if holder["s"].get("rating_cleared"):
                            notify(_("Rating removed"))

                    saving.run(
                        lambda: holder.__setitem__("s", api.undo_rewatch(item_id, here_season, here_episode)),
                        on_undone,
                    )
                    return

                now_watched = w is None
                if now_watched and is_future_episode(ep.get("air_date")):
                    # Belt-and-braces: check_btn is already disabled for an
                    # unaired episode, but toggle() guards independently too
                    # in case it's ever reachable another way.
                    return

                def on_toggled():
                    new_watch = {"season": here_season, "episode": here_episode, "rating": None, "rewatch_count": 0}
                    set_watch(here, new_watch if now_watched else None)
                    repaint()
                    if here != (season, episode):
                        return  # no questions about an episode no longer on screen
                    if now_watched:
                        mark_earlier_gap()
                    else:
                        mark_later_gap()

                saving.run(lambda: api.set_episode(item_id, here_season, here_episode, watched=now_watched), on_toggled)

            def rate(e):
                def save(value: int | None):
                    def on_rated():
                        known = state["watched_all"].get(here) or {}
                        set_watch(here, {**known, "season": here_season, "episode": here_episode, "rating": value})
                        refresh_ep_ratings(here)
                        comments.refresh_my_rating(value)
                        repaint()

                    run_action(
                        page,
                        api,
                        lambda: api.set_episode(item_id, here_season, here_episode, watched=True, rating=value),
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_rated,
                    )

                open_rating_dialog(
                    page,
                    _("Rate {name}").format(name=ep["name"]),
                    clamp_rating((state["watch"] or {}).get("rating")),
                    save,
                )

            def do_rewatch(e):
                def on_rewatched():
                    w = state["watched_all"].get(here)
                    w = w or {"season": here_season, "episode": here_episode, "rating": None}
                    set_watch(here, {**w, "rewatch_count": (w.get("rewatch_count") or 0) + 1})
                    repaint()

                saving.run(lambda: api.rewatch(item_id, here_season, here_episode), on_rewatched)

            def _refresh_watch_after_history_change():
                # _ratings_summary (the dict rate_watch_event/delete_rewatch_event
                # return) is title-scoped, not per-episode — refetch this
                # episode's own row so rate_btn/check_btn badge pick up whichever
                # watch-through is now latest, same as title_view.py's analog.
                try:
                    episodes_data = api.list_episodes(item_id)
                    watched = {(w["season"], w["episode"]): w for w in episodes_data.get("watched", [])}
                    set_watch(here, watched.get(here))
                except Exception:
                    log_api_failure(_log, "could not refresh episode after history change")

            def open_ep_rating_history(e):
                def on_changed(summary: dict):
                    _refresh_watch_after_history_change()
                    refresh_ep_ratings(here)
                    comments.refresh_my_rating((state["watched_all"].get(here) or {}).get("rating"))
                    repaint()

                open_rating_history_dialog(page, api, item_id, ep["name"], here_season, here_episode, on_changed)

            def open_ep_rewatch_history(e):
                def on_changed(summary: dict):
                    _refresh_watch_after_history_change()
                    refresh_ep_ratings(here)
                    repaint()

                open_rewatch_history_dialog(page, api, item_id, ep["name"], here_season, here_episode, on_changed)

            rating = clamp_rating((watch or {}).get("rating"))
            rewatch_count = (watch or {}).get("rewatch_count") or 0
            # Long-pressing the checkmark still logs a rewatch too (muscle
            # memory from before rewatch_btn existed), but rewatch_btn below
            # is now the discoverable entry point, mirroring the season-list
            # rows and the title page's own rewatch button.
            unaired = watch is None and is_future_episode(ep.get("air_date"))
            if unaired:
                check_tooltip = _("Airs on {date}").format(date=format_air_date(ep["air_date"], _))
            elif watch is None:
                check_tooltip = _("Mark watched")
            elif rewatch_count > 0:
                check_tooltip = _("Tap to undo last rewatch · long-press to log another")
            else:
                check_tooltip = _("Tap to unmark · long-press to log a rewatch")
            check_btn = ft.IconButton(
                icon=ft.Icons.CHECK_CIRCLE if watch is not None else ft.Icons.RADIO_BUTTON_UNCHECKED,
                icon_size=28,
                badge=str(rewatch_count) if rewatch_count else None,
                tooltip=check_tooltip,
                disabled=unaired,
                # A flat icon_color renders unchanged in the DISABLED state
                # too (same gotcha branding.py's primary_button documents) —
                # per-state style instead, so an unaired episode's checkmark
                # actually looks disabled instead of pixel-identical to a
                # normal unwatched one.
                style=ft.ButtonStyle(
                    color={
                        ft.ControlState.DISABLED: ft.Colors.with_opacity(0.38, ft.Colors.ON_SURFACE),
                        ft.ControlState.DEFAULT: ft.Colors.PRIMARY
                        if watch is not None
                        else ft.Colors.ON_SURFACE_VARIANT,
                    }
                ),
                on_click=toggle,
                on_long_press=(lambda e: do_rewatch(e)) if watch is not None else None,
            )
            actions_row = [check_btn]
            if watch is not None:
                # Labeled boxes, same as the film/title-level toolbar buttons
                # (grade_btn/rewatch_show_btn in title_view.py) — this is a
                # full page, not a tight list row, so there's no reason to
                # fall back to the row's bare-icon-no-caption style.
                actions_row.append(
                    rating_icon_button(
                        rating,
                        tooltip=_("Your rating: {rating}/100").format(rating=rating) if rating else _("Rate"),
                        on_click=rate,
                        on_long_press=open_ep_rating_history if rewatch_count > 0 else None,
                        label=str(rating) if rating else _("Rate"),
                    )
                )
                actions_row.append(
                    rewatch_icon_button(
                        rewatch_count,
                        tooltip=_("Tap to log a rewatch · long-press to see/remove past rewatches"),
                        on_click=do_rewatch,
                        on_long_press=open_ep_rewatch_history,
                        label=_("{n}×").format(n=rewatch_count) if rewatch_count else _("Rewatch"),
                    )
                )
            controls.append(
                ft.Row(
                    actions_row,
                    alignment=ft.MainAxisAlignment.START,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                )
            )

        if ep.get("overview"):
            controls += [section(_("Overview")), ft.Text(ep["overview"], size=14)]

        if ep.get("guest_stars"):
            if cached["guest_row"] is None:
                cached["guest_row"] = build_people_row(ep["guest_stars"], api)
            controls += [section(_("Guest cast")), cached["guest_row"]]

        if cached["comments"] is None:
            cached["comments"] = build_comments(
                page,
                api,
                notify,
                "tv_show",
                tmdb_id,
                ep["name"],
                season=season,
                episode=episode,
                scroll_container=body,
                # the show's own poster, not `still_url` — a 16:9 still forced
                # into the card's 2:3 poster tile read soft/smeared; every
                # other card (`_hero_card` included) leads with a real poster
                poster_url=show_poster_url,
                kind=f"{_('TV Show')} · {_('Episode')}",
                show_title=show_title,
                episode_label=format_episode_label(state["episode_style"], season, episode, page),
            )
        comments = cached["comments"]
        controls += [section(_("Comments")), comments]

        body.controls = controls
        page.update()

    def refresh_ep_ratings(where: tuple[int, int]):
        # state["ep_ratings"] (this episode's Renar community average) is
        # only ever fetched in load() — grading/clearing this episode's own
        # rating shifts that average, so without this the scores_row badge
        # kept showing the pre-grade number until the next visit even
        # though the personal rating_icon_button updated immediately via
        # build(). Same fix as title_view.py's refresh_ratings(), and just
        # as cheap: episode_ratings is a single indexed AVG/COUNT query, not
        # a per-rating row fetch.
        try:
            ratings = api.episode_ratings(tmdb_id, *where)
        except Exception:
            log_api_failure(_log, "could not refresh episode ratings for %d×%02d", *where)
            return
        if where == (season, episode):
            state["ep_ratings"] = ratings

    def load():
        # comments/guest cast are cached per-episode below; a fresh load()
        # (initial or after prev/next) always means a different episode
        cached["comments"] = None
        cached["guest_row"] = None

        # the season, the user's watch history, their (premium-gated)
        # episode label style, and the episode's Renar community rating are
        # all independent — fetch together so the spinner shows for one
        # round-trip, not four. The style is re-derived from a fresh
        # /auth/me on every load() rather than trusted from a cache, so a
        # lapsed subscription can't keep a premium format showing
        # indefinitely for the life of the app process (same reasoning as
        # home_view.py's equivalent fetch).
        with ThreadPoolExecutor(max_workers=4) as pool:
            eps_future = pool.submit(api.tmdb_season, tmdb_id, season, get_lang(page))
            watched_future = pool.submit(api.list_episodes, item_id) if item_id else None
            me_future = pool.submit(api.me)
            ratings_future = pool.submit(api.episode_ratings, tmdb_id, season, episode)
            try:
                eps = eps_future.result()
            except Exception as err:
                log_api_failure(_log, "could not load episode %d×%02d for tmdb_id=%r", season, episode, tmdb_id)
                state["busy"] = False
                if isinstance(err, ApiError) and handle_401(page, api, err):
                    return
                body.controls = [ft.Text(_("Could not load this episode"), color=ft.Colors.ERROR)]
                page.update()
                return
            state["eps"] = eps
            state["ep"] = next((e for e in eps if e["episode"] == episode), None)

            state["custom_still_url"] = None
            state["custom_still_source_url"] = None
            state["history_failed"] = False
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
                    log_api_failure(_log, "could not load watch history for item_id=%r", item_id)
                    state["watch"] = None
                    state["watched_all"] = {}
                    state["history_failed"] = True

            try:
                user = me_future.result()
                state["episode_style"] = (
                    user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE)
                    if user.get("is_premium")
                    else DEFAULT_EPISODE_LABEL_STYLE
                )
            except Exception:
                log_api_failure(_log, "could not refresh episode label style — using free default")
                state["episode_style"] = DEFAULT_EPISODE_LABEL_STYLE

            try:
                state["ep_ratings"] = ratings_future.result()
            except Exception:
                log_api_failure(_log, "could not load Renar episode ratings for %d×%02d", season, episode)
                state["ep_ratings"] = {"average": None, "count": 0}

        build()
        state["busy"] = False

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
            # nav_click already swapped `body` for the loading spinner before
            # dispatching go_to() — bailing out here without repainting left
            # the screen stuck on it forever (state["ep"] is still the
            # episode that was showing, so build() just redraws that).
            build()
            state["busy"] = False
            return
        try:
            adj_eps = api.tmdb_season(tmdb_id, target_season, language=get_lang(page))
        except Exception as err:
            log_api_failure(_log, "could not load adjacent season %d for tmdb_id=%r", target_season, tmdb_id)
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            if isinstance(err, ApiError) and err.status_code == 404:
                notify(_("No more episodes"))  # the show has no such season
            else:
                notify(_("Could not load episodes"), error=True)
            build()  # see the target_season < 1 branch above
            state["busy"] = False
            return
        if not adj_eps:
            notify(_("No more episodes"))
            build()
            state["busy"] = False
            return
        season = target_season
        episode = adj_eps[0]["episode"] if direction > 0 else adj_eps[-1]["episode"]
        load()

    def reload(e=None):
        if state["busy"]:
            return
        state["busy"] = True
        body.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def nav_click(direction: int):
        def handler(e):
            # A drag gesture can fire its end callback more than once (or a
            # second swipe can land while the first is still in flight,
            # since load() is a multi-request round trip on a background
            # thread). Without this guard the two go_to() calls race: they
            # both read/mutate the nonlocal season/episode before either
            # finishes, so the episode visibly jumps and then snaps back to
            # whichever response lands last. Dropped once busy, cleared by
            # load() (or go_to()'s own early-outs) when the trip settles.
            if state["busy"]:
                return
            state["busy"] = True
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
            actions=[share_button],
        ),
        controls=[swipe_area],
        padding=16,
    )
    body.controls = [loading_row(page)]
    state["busy"] = True
    page.run_thread(load)
    return view
