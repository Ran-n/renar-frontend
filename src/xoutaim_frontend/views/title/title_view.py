#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.369515
Revised: 2026/07/17 14:34:48.680125

Unified title page: identical for every film/show, whether tracked or not.

Only the action area changes: an Add button when the title is not in your
library, your tracking controls (status, grade, episodes, favorite) when it is.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError
from i18n import get_lang, tr
from media_labels import SHOW_ENDED_STATUSES, show_status_label, status_options
from views.title.backdrop_picker import open_backdrop_picker
from views.title.comments_widget import build_comments
from views.title.people_row import build_people_row
from views.title.poster_picker import open_poster_picker
from views.title.rating_dialog import open_rating_dialog
from views.ui import (
    back_button,
    backdrop_banner,
    corner_edit_button,
    handle_401,
    loading_row,
    make_notifier,
    open_url,
    poster_image,
    run_action,
)

_log = logging.getLogger(__name__)


def _format_duration(seconds: int) -> str:
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _format_view_count(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def title_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    ctx: dict = page.session.store.get("title_ctx") or {}
    back_route: str = ctx.get("back", "/library")

    state: dict = {
        "item": None,  # library row, when owned
        "catalog": ctx.get("catalog") or {},
        "media_type": ctx.get("media_type"),
        "details": {},
        "credits": {},
        "ratings": {},
    }

    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
    summary_text = ft.Text(size=13, color=ft.Colors.PRIMARY)
    episodes_section = ft.Column(spacing=6)
    fav_button = ft.IconButton(ft.Icons.FAVORITE_BORDER, tooltip=_("Favorite"), visible=False)
    title_text = ft.Text(_("Details"))

    notify = make_notifier(page)

    def section(label: str) -> ft.Text:
        return ft.Text(label, size=16, weight=ft.FontWeight.W_600)

    # ---------- shared field helpers ----------

    def canonical_title() -> str:
        """Original (untranslated) title — the one stored on add and used to
        match ratings providers; never the localized display copy."""
        return (state["item"] or state["catalog"]).get("title", "?")

    def display_title() -> str:
        # localized title from TMDB (fetched in the user's app language),
        # falling back to the canonical one until details load or for
        # media that has no TMDB details (books, youtube)
        return state["details"].get("title") or canonical_title()

    def tmdb_id():
        return (state["item"] or {}).get("tmdb_id") or state["catalog"].get("tmdb_id")

    def video_url() -> str | None:
        return (state["item"] or {}).get("url") or state["catalog"].get("url")

    def media_type() -> str:
        if state["item"]:
            return state["item"]["media_type"]
        return state["media_type"] or "film"

    # Built once and reused across build() calls: rebuilding the comments
    # widget would refetch the thread and discard a half-typed draft; the
    # cast row never changes after load.
    cached: dict = {"comments": None, "cast_row": None}

    # ---------- ratings summary ----------

    def apply_summary(s: dict):
        parts = []
        if s.get("overall_rating"):
            parts.append(_("Your grade {rating}/10").format(rating=s["overall_rating"]))
        if s.get("episode_avg"):
            parts.append(_("Episodes {avg}/10 ({n} rated)").format(avg=s["episode_avg"], n=s["rated_episodes"]))
        if s.get("combined_score"):
            parts.append(_("Combined ★ {score}").format(score=s["combined_score"]))
        if s.get("rewatch_count"):
            parts.append(_("Rewatched {n}×").format(n=s["rewatch_count"]))
        summary_text.value = " · ".join(parts) if parts else ""
        summary_text.visible = bool(parts)

    def refresh_summary():
        if not state["item"]:
            return
        try:
            apply_summary(api.list_episodes(state["item"]["id"]))
        except Exception:
            # the score line just stays as it was
            _log.warning("could not refresh episode summary", exc_info=True)

    def refresh_item_status():
        # the backend auto-promotes want_to_watch -> watching (and -> completed)
        # as episodes are watched, but episode toggles don't return the item —
        # pull it so the status dropdown/progress bar reflect that without a
        # page revisit.
        if not state["item"]:
            return
        try:
            state["item"] = api.get_media(state["item"]["id"])
        except Exception:
            _log.warning("could not refresh item status", exc_info=True)
        build()

    def patch_item(payload: dict):
        def do_patch():
            state["item"] = api.update_media(state["item"]["id"], payload)

        def on_patched():
            refresh_summary()
            build()

        run_action(
            page,
            api,
            do_patch,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_patched,
        )

    def rewatch_show(e):
        holder: dict = {}

        def on_rewatched():
            apply_summary(holder["s"])
            notify(_('Marked "{title}" as rewatched').format(title=display_title()))
            page.update()

        run_action(
            page,
            api,
            lambda: holder.__setitem__("s", api.rewatch(state["item"]["id"])),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_rewatched,
        )

    # ---------- episodes (TV shows — browsable even when not tracked) ----------

    def open_episode(ep: dict):
        page.session.store.set(
            "episode_ctx",
            {
                "tmdb_id": tmdb_id(),
                "item_id": (state["item"] or {}).get("id"),
                # canonical, not the localized display_title(): this seeds
                # comment threads / new Title rows via post_comment when the
                # show has no tracked Title row yet — must stay language-stable
                "show_title": canonical_title(),
                "season": ep["season"],
                "episode": ep["episode"],
                "back": "/title",
            },
        )
        page.navigate("/episode")

    def build_episodes():
        episodes_section.controls = []
        if media_type() != "tv_show":
            return
        if not tmdb_id():
            episodes_section.controls = [
                section(_("Episodes")),
                ft.Text(
                    _("Link this show to the catalog (Edit → search) to track episodes."),
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            ]
            return
        seasons = state["details"].get("seasons") or []
        if not seasons:
            return

        def pick_default_season() -> int:
            item = state["item"]
            if not item:
                return seasons[0]["season"]
            try:
                watched_data = api.list_episodes(item["id"])
            except Exception:
                _log.warning("could not determine last-watched season", exc_info=True)
                return seasons[0]["season"]
            watched_list = watched_data.get("watched") or []
            if not watched_list:
                return seasons[0]["season"]
            last = max(watched_list, key=lambda w: (w["season"], w["episode"]))
            season_num = last["season"]
            season_info = next((s for s in seasons if s["season"] == season_num), None)
            if season_info and last["episode"] >= season_info.get("episode_count", 0):
                # last-watched episode was the season finale — jump to the next season
                next_season = next((s["season"] for s in seasons if s["season"] > season_num), None)
                if next_season is not None:
                    season_num = next_season
            return season_num if any(s["season"] == season_num for s in seasons) else seasons[0]["season"]

        season_dd = ft.Dropdown(
            label=_("Season"),
            width=230,
            dense=True,
            value=str(seasons[0]["season"]),
            options=[
                ft.dropdown.Option(str(s["season"]), _("{name} · {n} eps").format(name=s["name"], n=s["episode_count"]))
                for s in seasons
            ],
            on_select=lambda e: load_season(int(e.control.value)),
        )
        episode_list = ft.Column(spacing=0)
        mark_all_btn = ft.IconButton()

        def load_season(season_num: int):
            item = state["item"]
            episode_list.controls = [loading_row()]
            page.update()
            page.run_thread(lambda: load_season_work(item, season_num))

        def load_season_work(item, season_num: int):
            try:
                eps = api.tmdb_season(tmdb_id(), season_num, language=get_lang(page))
            except Exception:
                _log.warning("could not load season %d episodes", season_num, exc_info=True)
                episode_list.controls = [ft.Text(_("Could not load episodes"))]
                page.update()
                return
            watched = {}
            if item:
                try:
                    watched_data = api.list_episodes(item["id"])
                    apply_summary(watched_data)
                    watched = {(w["season"], w["episode"]): w for w in watched_data["watched"]}
                except Exception:
                    # checkboxes render unchecked; toggling still works
                    _log.warning("could not load watched episodes", exc_info=True)

            def episode_row(ep: dict) -> ft.Container:
                key = (ep["season"], ep["episode"])
                row_state = {"w": watched.get(key)}

                check_btn = ft.IconButton(icon_size=24, visible=bool(item), tooltip=_("Mark watched"))
                rate_btn = ft.IconButton(icon_size=20, visible=bool(item), tooltip=_("Rate"))
                rewatch_btn = ft.IconButton(
                    ft.Icons.REPLAY, icon_size=18, tooltip=_("Mark as rewatched"), visible=bool(item)
                )

                def render():
                    w = row_state["w"]
                    check_btn.icon = ft.Icons.CHECK_CIRCLE if w else ft.Icons.RADIO_BUTTON_UNCHECKED
                    check_btn.icon_color = ft.Colors.PRIMARY if w else ft.Colors.ON_SURFACE_VARIANT
                    check_btn.tooltip = _("Mark unwatched") if w else _("Mark watched")
                    rating = (w or {}).get("rating")
                    rate_btn.icon = ft.Icons.STAR if rating else ft.Icons.STAR_BORDER
                    rate_btn.icon_color = ft.Colors.PRIMARY if rating else ft.Colors.ON_SURFACE_VARIANT
                    rate_btn.badge = str(rating) if rating else None
                    rate_btn.tooltip = _("Your rating: {rating}/10").format(rating=rating) if rating else _("Rate")
                    rate_btn.disabled = w is None
                    rewatch_btn.disabled = w is None
                    rw = (w or {}).get("rewatch_count") or 0
                    rewatch_btn.badge = str(rw) if rw else None

                def toggle(e):
                    now_watched = row_state["w"] is None
                    holder: dict = {}

                    def on_toggled():
                        row_state["w"] = (
                            {"season": ep["season"], "episode": ep["episode"], "rating": None, "rewatch_count": 0}
                            if now_watched
                            else None
                        )
                        # keep the season-level button in sync with row toggles
                        if row_state["w"] is None:
                            watched.pop(key, None)
                        else:
                            watched[key] = row_state["w"]
                        render_mark_all()
                        apply_summary(holder["s"])
                        render()
                        page.update()
                        refresh_item_status()

                    run_action(
                        page,
                        api,
                        lambda: holder.__setitem__(
                            "s", api.set_episode(item["id"], ep["season"], ep["episode"], watched=now_watched)
                        ),
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_toggled,
                    )

                def rate(e):
                    def save(value: int):
                        holder: dict = {}

                        def on_rated():
                            row_state["w"] = {
                                **(row_state["w"] or {}),
                                "season": ep["season"],
                                "episode": ep["episode"],
                                "rating": value,
                            }
                            apply_summary(holder["s"])
                            render()
                            page.update()
                            refresh_item_status()

                        run_action(
                            page,
                            api,
                            lambda: holder.__setitem__(
                                "s",
                                api.set_episode(item["id"], ep["season"], ep["episode"], watched=True, rating=value),
                            ),
                            on_error=lambda msg: notify(msg, error=True),
                            unreachable_msg=_("Cannot reach server"),
                            on_success=on_rated,
                        )

                    open_rating_dialog(
                        page,
                        _("Rate {name}").format(name=f"E{ep['episode']:02d} · {ep['name']}"),
                        (row_state["w"] or {}).get("rating"),
                        save,
                    )

                def do_rewatch(e):
                    holder: dict = {}

                    def on_rewatched():
                        w = row_state["w"] or {"season": ep["season"], "episode": ep["episode"], "rating": None}
                        w["rewatch_count"] = (w.get("rewatch_count") or 0) + 1
                        row_state["w"] = w
                        apply_summary(holder["s"])
                        render()
                        page.update()
                        refresh_item_status()

                    run_action(
                        page,
                        api,
                        lambda: holder.__setitem__("s", api.rewatch(item["id"], ep["season"], ep["episode"])),
                        on_error=lambda msg: notify(msg, error=True),
                        unreachable_msg=_("Cannot reach server"),
                        on_success=on_rewatched,
                    )

                check_btn.on_click = toggle
                rate_btn.on_click = rate
                rewatch_btn.on_click = do_rewatch
                render()
                return ft.Container(
                    content=ft.Row(
                        [
                            check_btn,
                            ft.GestureDetector(
                                content=ft.Column(
                                    [
                                        ft.Text(
                                            f"E{ep['episode']:02d} · {ep['name']}",
                                            max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS,
                                        ),
                                        ft.Text(ep.get("air_date") or "", size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                                    ],
                                    spacing=0,
                                ),
                                expand=True,
                                on_tap=lambda e, ep=ep: open_episode(ep),
                                mouse_cursor=ft.MouseCursor.CLICK,
                            ),
                            rewatch_btn,
                            rate_btn,
                        ],
                        spacing=6,
                    ),
                    padding=ft.Padding(top=2, bottom=2),
                )

            def render_mark_all():
                all_watched = bool(eps) and all((ep["season"], ep["episode"]) in watched for ep in eps)
                mark_all_btn.icon = ft.Icons.CHECK_CIRCLE if all_watched else ft.Icons.CHECK_CIRCLE_OUTLINE
                mark_all_btn.tooltip = _("Unmark season as watched") if all_watched else _("Mark season watched")
                mark_all_btn.on_click = lambda e: mark_all(not all_watched)

            def mark_all(watched_value: bool):
                holder: dict = {}

                def on_marked():
                    apply_summary(holder["s"])
                    load_season(season_num)
                    refresh_item_status()

                def on_mark_error(msg: str):
                    notify(msg, error=True)
                    load_season(season_num)

                run_action(
                    page,
                    api,
                    lambda: holder.__setitem__(
                        "s",
                        api.bulk_episodes(item["id"], season_num, [ep["episode"] for ep in eps], watched=watched_value),
                    ),
                    on_error=on_mark_error,
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_marked,
                )

            mark_all_btn.visible = bool(item)
            if item:
                render_mark_all()
            episode_list.controls = [episode_row(ep) for ep in eps]
            page.update()

        episodes_section.controls = [
            section(_("Episodes")),
            ft.Row([season_dd, mark_all_btn]),
            episode_list,
        ]

        def start_episodes():
            default_season = pick_default_season()
            season_dd.value = str(default_season)
            load_season(default_season)

        page.run_thread(start_episodes)

    # ---------- header + actions ----------

    def toggle_favorite(e):
        patch_item({"is_favorite": not state["item"]["is_favorite"]})

    def open_poster_zoom(e):
        src = (state["item"] or state["catalog"]).get("poster_url") or state["details"].get("poster_url")
        if not src:
            return

        def work():
            big = api.poster_b64(src, size="w780") or api.poster_b64(src)
            if not big:
                return
            dialog = ft.AlertDialog(
                content=ft.Image(src=big, width=430, border_radius=12, fit=ft.BoxFit.CONTAIN),
                content_padding=8,
            )
            page.show_dialog(dialog)

        page.run_thread(work)

    def build():
        item, cat, details = state["item"], state["catalog"], state["details"]
        source = item or cat
        title_text.value = display_title()

        fav_button.visible = item is not None
        if item:
            fav_button.icon = ft.Icons.FAVORITE if item["is_favorite"] else ft.Icons.FAVORITE_BORDER
            fav_button.icon_color = ft.Colors.ERROR if item["is_favorite"] else None
            fav_button.on_click = toggle_favorite

        backdrop_url = source.get("backdrop_url") or details.get("backdrop_url")
        # poster shrinks when a backdrop is available: it then sits inside the
        # hero banner (overlapping the art) instead of taking its own row, so
        # the banner's height replaces the old header row rather than adding
        # to it.
        poster_w, poster_h = (92, 138) if backdrop_url else (120, 180)
        poster_content = poster_image(
            api,
            source.get("poster_url") or details.get("poster_url"),
            ft.Icons.MOVIE,
            width=poster_w,
            height=poster_h,
            size=None,
            border_radius=10,
            icon_size=40,
        )
        poster = ft.GestureDetector(content=poster_content, on_tap=open_poster_zoom, mouse_cursor=ft.MouseCursor.CLICK)
        if item:

            def on_poster_changed(updated: dict):
                state["item"] = updated
                build()

            poster = ft.Stack(
                [
                    poster,
                    corner_edit_button(
                        ft.Icons.IMAGE_OUTLINED,
                        _("Change poster"),
                        lambda e: open_poster_picker(page, api, state["item"], on_poster_changed),
                        bottom=4,
                        right=4,
                    ),
                ],
                width=poster_w,
                height=poster_h,
            )

        year = source.get("year") or details.get("year")
        title_line = ft.Text(
            display_title() + (f" ({year})" if year else ""),
            size=20,
            weight=ft.FontWeight.BOLD,
            max_lines=3,
            color=ft.Colors.WHITE if backdrop_url else None,
        )

        # the poster + title reuse the banner's own space instead of sitting
        # in a second row beneath it
        backdrop_overlay = ft.Row(
            [poster, title_line],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )

        backdrop_edit_button = None
        if item:

            def on_backdrop_changed(updated: dict):
                state["item"] = updated
                build()

            backdrop_edit_button = corner_edit_button(
                ft.Icons.IMAGE_OUTLINED,
                _("Change backdrop"),
                lambda e: open_backdrop_picker(page, api, state["item"], on_backdrop_changed),
                top=10,
                right=10,
            )

        backdrop = backdrop_banner(
            page, api, backdrop_url, overlay_content=backdrop_overlay, edit_button=backdrop_edit_button
        )

        # scores — Xoutaim's own aggregate first, TMDB's second, both separate
        # from the personal-facts line and from the user's own grade button.
        vote = details.get("vote_average") or cat.get("vote_average")
        ratings = state["ratings"]
        score_chips = []
        if ratings.get("average"):
            score_chips.append(
                ft.Text(
                    _("★ {avg}/10 Xoutaim · {count} ratings").format(avg=ratings["average"], count=ratings["count"]),
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.PRIMARY,
                )
            )
        if vote:
            score_chips.append(ft.Text(f"TMDB {vote}", size=12, color=ft.Colors.ON_SURFACE_VARIANT))
        scores_row = ft.Row(score_chips, spacing=14, visible=bool(score_chips))

        facts = []
        author = source.get("author") or cat.get("author")
        if author:
            facts.append(author)
        pages = source.get("page_count") or cat.get("pages")
        if pages:
            facts.append(_("{pages} pages").format(pages=pages))
        runtime = details.get("runtime_minutes") or source.get("runtime_minutes")
        if runtime:
            facts.append(f"{runtime} min" if media_type() == "film" else f"~{runtime} min/ep")
        if media_type() == "youtube":
            duration = details.get("duration_seconds")
            if duration:
                facts.append(_format_duration(duration))
            view_count = details.get("view_count")
            if view_count is not None:
                facts.append(_("{views} views").format(views=_format_view_count(view_count)))
        if details.get("total_seasons"):
            facts.append(
                _("{seasons} seasons · {episodes} episodes").format(
                    seasons=details["total_seasons"], episodes=details["total_episodes"]
                )
            )
        # users want to know a show is over — finished shows carry the year
        show_status = details.get("show_status") or source.get("show_status")
        status_text = show_status_label(show_status)
        if status_text:
            translated = _(status_text)
            if show_status in SHOW_ENDED_STATUSES and details.get("last_air_year"):
                facts.append(f"{translated} ({details['last_air_year']})")
            else:
                facts.append(translated)

        genres = details.get("genres") or source.get("genres") or []
        genre_chips = ft.Row(
            [
                ft.Container(
                    content=ft.Text(g, size=12),
                    padding=ft.Padding(left=10, right=10, top=4, bottom=4),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=14,
                )
                for g in genres
            ],
            wrap=True,
            spacing=6,
            run_spacing=6,
        )
        spacer = ft.Container(height=6, visible=bool(genre_chips.controls))

        # action area — the ONLY part that depends on ownership
        if item:
            status_dd = ft.Dropdown(
                label=_("Status"),
                value=item["status"],
                width=170,
                dense=True,
                options=[ft.dropdown.Option(v, _(lbl)) for v, lbl in status_options(media_type())],
                on_select=lambda e: patch_item({"status": e.control.value}),
            )

            def rate_show(e):
                open_rating_dialog(
                    page,
                    _("Rate {name}").format(name=display_title()),
                    item.get("rating"),
                    lambda v: patch_item({"rating": v}),
                )

            grade_btn = ft.IconButton(
                icon=ft.Icons.STAR if item.get("rating") else ft.Icons.STAR_BORDER,
                icon_color=ft.Colors.PRIMARY if item.get("rating") else None,
                badge=str(item["rating"]) if item.get("rating") else None,
                tooltip=(
                    _("Your rating: {rating}/10").format(rating=item["rating"]) if item.get("rating") else _("Rate")
                ),
                on_click=rate_show,
            )
            rewatch_show_btn = ft.IconButton(ft.Icons.REPLAY, tooltip=_("Mark as rewatched"), on_click=rewatch_show)
            action_controls = [
                ft.Row([status_dd, grade_btn, rewatch_show_btn], alignment=ft.MainAxisAlignment.START, spacing=8)
            ]

            if item["media_type"] == "tv_show" and item.get("total_episodes"):
                eps = item.get("episodes_watched") or 0
                total = item["total_episodes"]
                pr = min(1.0, eps / total)
                action_controls.append(
                    ft.Column(
                        [
                            ft.ProgressBar(
                                value=pr, color=ft.Colors.PRIMARY, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST
                            ),
                            ft.Text(
                                _("{eps}/{total} episodes · {pct}%").format(eps=eps, total=total, pct=round(pr * 100)),
                                size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                        spacing=3,
                    )
                )
            action_controls.append(summary_text)
            action_area = ft.Column(action_controls, spacing=8)
        else:
            status_dd = ft.Dropdown(
                label=_("Status"),
                value="want_to_watch",
                width=170,
                dense=True,
                options=[
                    ft.dropdown.Option(v, _(lbl)) for v, lbl in status_options(media_type(), include_dropped=False)
                ],
            )

            add_btn = ft.IconButton(ft.Icons.ADD, tooltip=_("Add to library"), icon_color=ft.Colors.PRIMARY)

            def add(e):
                payload = {
                    "media_type": media_type(),
                    "title": canonical_title(),
                    "year": cat.get("year") or details.get("year"),
                    "poster_url": cat.get("poster_url") or details.get("poster_url"),
                    "tmdb_id": cat.get("tmdb_id"),
                    "author": cat.get("author"),
                    "page_count": cat.get("pages"),
                    "url": cat.get("url"),
                    "status": status_dd.value,
                    "runtime_minutes": details.get("runtime_minutes"),
                    "total_episodes": details.get("total_episodes"),
                    "genres": details.get("genres"),
                }

                def do_add():
                    state["item"] = api.create_media(payload)

                def on_added():
                    notify(_('Added "{title}" to your library').format(title=display_title()))
                    refresh_summary()
                    build_episodes()
                    build()

                run_action(
                    page,
                    api,
                    do_add,
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=on_added,
                    busy_control=add_btn,
                )

            add_btn.on_click = add
            action_area = ft.Row(
                [
                    status_dd,
                    add_btn,
                ],
                alignment=ft.MainAxisAlignment.START,
                spacing=8,
            )

        if source.get("url"):
            action_area.controls.append(
                ft.IconButton(
                    ft.Icons.OPEN_IN_NEW,
                    tooltip=_("Open link"),
                    on_click=lambda e, u=source["url"]: open_url(page, u),
                )
            )

        info_column = [
            scores_row,
            ft.Text(" · ".join(facts), size=13, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(facts)),
            genre_chips,
            spacer,
            action_area,
        ]
        if backdrop:
            # poster + title already live inside the banner above; this block
            # is just the rest of the facts, so the banner's space isn't
            # duplicated by a second poster/title row underneath it
            header = ft.Column(info_column, spacing=8)
        else:
            header = ft.Row(
                [
                    poster,
                    ft.Column([title_line, *info_column], spacing=8, expand=True),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )

        overview = details.get("overview") or cat.get("overview")
        tagline = details.get("tagline") or source.get("tagline")
        cast = state["credits"].get("cast") or []
        directors = state["credits"].get("directors") or []
        body.controls = ([backdrop] if backdrop else []) + [header]
        if overview:
            body.controls += [section(_("Overview"))]
            if tagline:
                body.controls += [ft.Text(tagline, size=13, italic=True, color=ft.Colors.ON_SURFACE_VARIANT)]
            body.controls += [ft.Text(overview, size=14)]
        if cast or directors:
            cast_controls = [section(_("Cast & crew"))]
            if cached["cast_row"] is None:
                is_creator = state["credits"].get("director_role") == "Created by"
                director_role = _("Creator") if is_creator else _("Director")
                people = [{**d, "character": director_role} for d in directors] + cast
                cached["cast_row"] = build_people_row(people, api)
            cast_controls.append(cached["cast_row"])
            body.controls += cast_controls
        body.controls += [episodes_section] if episodes_section.controls else []
        if cached["comments"] is None:
            cached["comments"] = build_comments(
                page, api, notify, media_type(), tmdb_id(), canonical_title(), scroll_container=body
            )
        body.controls += [section(_("Comments")), cached["comments"]]
        page.update()

    # ---------- load ----------

    def load():
        try:
            if ctx.get("item_id"):
                state["item"] = api.get_media(ctx["item_id"])
            elif state["catalog"].get("tmdb_id"):
                library = api.list_media(media_type=media_type())
                state["item"] = next(
                    (it for it in library if it.get("tmdb_id") == state["catalog"]["tmdb_id"]),
                    None,
                )
        except ApiError as err:
            if handle_401(page, api, err):
                return
            body.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            _log.warning("could not load title source", exc_info=True)
            body.controls = [ft.Text(_("Could not load this title"), color=ft.Colors.ERROR)]
            page.update()
            return

        # details, credits and ratings are independent — fetch them at once so
        # the spinner shows for one round-trip, not three. TMDB only covers
        # films/shows; youtube has its own per-video lookup (description,
        # duration, view count via the Data API); books have neither and
        # fall back to the catalog/item fields already in `source` (see build()).
        fetches = {"ratings": lambda: api.title_ratings(media_type(), tmdb_id(), canonical_title())}
        if media_type() in ("film", "tv_show") and tmdb_id():
            fetches["details"] = lambda: api.tmdb_details(media_type(), tmdb_id(), language=get_lang(page))
            fetches["credits"] = lambda: api.tmdb_credits(media_type(), tmdb_id())
        elif media_type() == "youtube" and video_url():
            fetches["details"] = lambda: api.youtube_video_info(video_url())
        with ThreadPoolExecutor(max_workers=len(fetches)) as pool:
            futures = {key: pool.submit(fn) for key, fn in fetches.items()}
            for key, future in futures.items():
                try:
                    state[key] = future.result()
                except Exception:
                    _log.warning("could not load %s", key, exc_info=True)
                    state[key] = {}

        # for tracked shows with seasons, load_season (via build_episodes)
        # fetches the watched list and applies the summary itself — a separate
        # refresh_summary would fetch the exact same data twice
        will_load_season = bool(
            state["item"] and media_type() == "tv_show" and tmdb_id() and state["details"].get("seasons")
        )
        if not will_load_season:
            refresh_summary()
        build_episodes()
        build()

    view = ft.View(
        route="/title",
        appbar=ft.AppBar(
            leading=back_button(page, back_route),
            title=title_text,
            actions=[fav_button],
        ),
        controls=[body],
        padding=16,
    )
    body.controls = [loading_row()]
    page.run_thread(load)
    return view
