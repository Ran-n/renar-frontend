#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.369515
Revised: 2026/07/08 18:07:37.004383

Unified title page: identical for every film/show, whether tracked or not.

Only the action area changes: an Add button when the title is not in your
library, your tracking controls (status, grade, episodes, favorite) when it is.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import flet as ft

from api_client import ApiClient, ApiError
from i18n import tr
from media_labels import status_options
from views.comments_widget import build_comments
from views.people_row import build_people_row
from views.rating_dialog import open_rating_dialog
from views.ui import loading_row, make_notifier, poster_image

_log = logging.getLogger(__name__)


def title_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    ctx: dict = page.session.get("title_ctx") or {}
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

    def display_title() -> str:
        return (state["item"] or state["catalog"]).get("title", "?")

    def tmdb_id():
        return (state["item"] or {}).get("tmdb_id") or state["catalog"].get("tmdb_id")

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

    def patch_item(payload: dict):
        try:
            state["item"] = api.update_media(state["item"]["id"], payload)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        refresh_summary()
        build()

    def rewatch_show(e):
        try:
            apply_summary(api.rewatch(state["item"]["id"]))
        except ApiError as err:
            notify(err.detail, error=True)
            return
        notify(_('Marked "{title}" as rewatched').format(title=display_title()))
        page.update()

    # ---------- episodes (TV shows — browsable even when not tracked) ----------

    def open_episode(ep: dict):
        page.session.set(
            "episode_ctx",
            {
                "tmdb_id": tmdb_id(),
                "item_id": (state["item"] or {}).get("id"),
                "season": ep["season"],
                "episode": ep["episode"],
                "back": "/title",
            },
        )
        page.go("/episode")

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

        season_dd = ft.Dropdown(
            label=_("Season"),
            width=230,
            dense=True,
            value=str(seasons[0]["season"]),
            options=[
                ft.dropdown.Option(str(s["season"]), _("{name} · {n} eps").format(name=s["name"], n=s["episode_count"]))
                for s in seasons
            ],
            on_change=lambda e: load_season(int(e.control.value)),
        )
        episode_list = ft.Column(spacing=0)
        mark_all_btn = ft.IconButton()

        def load_season(season_num: int):
            item = state["item"]
            episode_list.controls = [loading_row()]
            page.update()
            try:
                eps = api.tmdb_season(tmdb_id(), season_num)
            except Exception:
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
                    ft.Icons.REPLAY, icon_size=18, tooltip=_("Mark as rewatched"), visible=False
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
                    rate_btn.visible = bool(item) and w is not None
                    rewatch_btn.visible = bool(item) and w is not None
                    rw = (w or {}).get("rewatch_count") or 0
                    rewatch_btn.badge = str(rw) if rw else None

                def toggle(e):
                    now_watched = row_state["w"] is None
                    try:
                        s = api.set_episode(item["id"], ep["season"], ep["episode"], watched=now_watched)
                    except ApiError as err:
                        notify(err.detail, error=True)
                        return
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
                    apply_summary(s)
                    render()
                    page.update()

                def rate(e):
                    def save(value: int):
                        try:
                            s = api.set_episode(item["id"], ep["season"], ep["episode"], watched=True, rating=value)
                        except ApiError as err:
                            notify(err.detail, error=True)
                            return
                        row_state["w"] = {
                            **(row_state["w"] or {}),
                            "season": ep["season"],
                            "episode": ep["episode"],
                            "rating": value,
                        }
                        apply_summary(s)
                        render()
                        page.update()

                    open_rating_dialog(
                        page,
                        _("Rate {name}").format(name=f"E{ep['episode']:02d} · {ep['name']}"),
                        (row_state["w"] or {}).get("rating"),
                        save,
                    )

                def do_rewatch(e):
                    try:
                        s = api.rewatch(item["id"], ep["season"], ep["episode"])
                    except ApiError as err:
                        notify(err.detail, error=True)
                        return
                    w = row_state["w"] or {"season": ep["season"], "episode": ep["episode"], "rating": None}
                    w["rewatch_count"] = (w.get("rewatch_count") or 0) + 1
                    row_state["w"] = w
                    apply_summary(s)
                    render()
                    page.update()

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
                                on_tap=lambda e, ep=ep: open_episode(ep),
                                mouse_cursor=ft.MouseCursor.CLICK,
                            ),
                            ft.Container(expand=True),
                            rewatch_btn,
                            rate_btn,
                        ],
                        spacing=6,
                    ),
                    padding=ft.padding.symmetric(vertical=2),
                )

            def render_mark_all():
                all_watched = bool(eps) and all((ep["season"], ep["episode"]) in watched for ep in eps)
                mark_all_btn.icon = ft.Icons.CHECK_CIRCLE if all_watched else ft.Icons.CHECK_CIRCLE_OUTLINE
                mark_all_btn.tooltip = _("Unmark season as watched") if all_watched else _("Mark season watched")
                mark_all_btn.on_click = lambda e: mark_all(not all_watched)

            def mark_all(watched_value: bool):
                try:
                    apply_summary(
                        api.bulk_episodes(item["id"], season_num, [ep["episode"] for ep in eps], watched=watched_value)
                    )
                except ApiError as err:
                    notify(err.detail, error=True)
                load_season(season_num)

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
        load_season(seasons[0]["season"])

    # ---------- header + actions ----------

    def toggle_favorite(e):
        patch_item({"is_favorite": not state["item"]["is_favorite"]})

    def open_poster_zoom(e):
        src = (state["item"] or state["catalog"]).get("poster_url") or state["details"].get("poster_url")
        if not src:
            return
        big = api.poster_b64(src, size="w780") or api.poster_b64(src)
        if not big:
            return
        dialog = ft.AlertDialog(
            content=ft.Image(src_base64=big, width=430, border_radius=12, fit=ft.ImageFit.CONTAIN),
            actions=[ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.close(dialog))],
            content_padding=8,
        )
        page.open(dialog)

    def build():
        item, cat, details = state["item"], state["catalog"], state["details"]
        source = item or cat
        title_text.value = display_title()

        fav_button.visible = item is not None
        if item:
            fav_button.icon = ft.Icons.FAVORITE if item["is_favorite"] else ft.Icons.FAVORITE_BORDER
            fav_button.icon_color = ft.Colors.ERROR if item["is_favorite"] else None
            fav_button.on_click = toggle_favorite

        poster_content = poster_image(
            api,
            source.get("poster_url") or details.get("poster_url"),
            ft.Icons.MOVIE,
            width=120,
            height=180,
            size=None,
            border_radius=12,
            icon_size=40,
        )
        poster = ft.GestureDetector(content=poster_content, on_tap=open_poster_zoom, mouse_cursor=ft.MouseCursor.CLICK)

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
        if details.get("total_seasons"):
            facts.append(
                _("{seasons} seasons · {episodes} episodes").format(
                    seasons=details["total_seasons"], episodes=details["total_episodes"]
                )
            )

        genres_str = details.get("genres") or source.get("genres") or ""
        genre_chips = ft.Row(
            [
                ft.Container(
                    content=ft.Text(g.strip(), size=12),
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=14,
                )
                for g in genres_str.split(",")
                if g.strip()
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
                on_change=lambda e: patch_item({"status": e.control.value}),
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
            if item.get("url"):
                action_controls.append(
                    ft.IconButton(
                        ft.Icons.OPEN_IN_NEW,
                        tooltip=_("Open link"),
                        on_click=lambda e, u=item["url"]: page.launch_url(u),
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

            def add(e):
                payload = {
                    "media_type": media_type(),
                    "title": display_title(),
                    "year": cat.get("year") or details.get("year"),
                    "poster_url": cat.get("poster_url") or details.get("poster_url"),
                    "tmdb_id": cat.get("tmdb_id"),
                    "author": cat.get("author"),
                    "page_count": cat.get("pages"),
                    "status": status_dd.value,
                    "runtime_minutes": details.get("runtime_minutes"),
                    "total_episodes": details.get("total_episodes"),
                    "genres": details.get("genres"),
                }
                try:
                    state["item"] = api.create_media(payload)
                except ApiError as err:
                    notify(err.detail, error=True)
                    return
                notify(_('Added "{title}" to your library').format(title=display_title()))
                refresh_summary()
                build_episodes()
                build()

            action_area = ft.Row(
                [
                    status_dd,
                    ft.IconButton(
                        ft.Icons.ADD, tooltip=_("Add to library"), icon_color=ft.Colors.PRIMARY, on_click=add
                    ),
                ],
                alignment=ft.MainAxisAlignment.START,
                spacing=8,
            )

        year = source.get("year") or details.get("year")
        header = ft.Row(
            [
                poster,
                ft.Column(
                    [
                        ft.Text(
                            display_title() + (f" ({year})" if year else ""),
                            size=20,
                            weight=ft.FontWeight.BOLD,
                            max_lines=3,
                        ),
                        scores_row,
                        ft.Text(" · ".join(facts), size=13, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(facts)),
                        genre_chips,
                        spacer,
                        action_area,
                    ],
                    spacing=8,
                    expand=True,
                ),
            ],
            spacing=16,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

        overview = details.get("overview") or cat.get("overview")
        cast = state["credits"].get("cast") or []
        directors = state["credits"].get("directors") or []
        body.controls = [header]
        if overview:
            body.controls += [section(_("Overview")), ft.Text(overview, size=14)]
        if cast or directors:
            cast_controls = [section(_("Cast & crew"))]
            if directors:
                cast_controls.append(
                    ft.Text(
                        f"{_(state['credits'].get('director_role') or 'Directed by')} {', '.join(directors)}",
                        size=13,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                )
            if cast:
                if cached["cast_row"] is None:
                    cached["cast_row"] = build_people_row(cast, api)
                cast_controls.append(cached["cast_row"])
            body.controls += cast_controls
        body.controls += [episodes_section] if episodes_section.controls else []
        if cached["comments"] is None:
            cached["comments"] = build_comments(page, api, notify, media_type(), tmdb_id(), display_title())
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
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            body.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            body.controls = [ft.Text(_("Could not load this title"), color=ft.Colors.ERROR)]
            page.update()
            return

        # details, credits and ratings are independent — fetch them at once so
        # the spinner shows for one round-trip, not three
        fetches = {"ratings": lambda: api.title_ratings(media_type(), tmdb_id(), display_title())}
        if tmdb_id():
            fetches["details"] = lambda: api.tmdb_details(media_type(), tmdb_id())
            fetches["credits"] = lambda: api.tmdb_credits(media_type(), tmdb_id())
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
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.go(back_route)),
            title=title_text,
            actions=[fav_button],
        ),
        controls=[body],
        padding=16,
    )
    body.controls = [loading_row()]
    page.run_thread(load)
    return view
