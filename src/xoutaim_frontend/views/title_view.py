"""Unified title page: identical for every film/show, whether tracked or not.

Only the action area changes: an Add button when the title is not in your
library, your tracking controls (status, grade, episodes, favorite) when it is.
"""
import flet as ft

from api_client import ApiClient, ApiError
from media_labels import status_options


def title_view(page: ft.Page, api: ApiClient) -> ft.View:
    ctx: dict = page.session.get("title_ctx") or {}
    back_route: str = ctx.get("back", "/library")

    state: dict = {
        "item": None,                       # library row, when owned
        "catalog": ctx.get("catalog") or {},
        "media_type": ctx.get("media_type"),
        "details": {},
        "credits": {},
    }

    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
    summary_text = ft.Text(size=13, color=ft.Colors.PRIMARY)
    episodes_section = ft.Column(spacing=6)
    comments_column = ft.Column(spacing=6)
    comment_input = ft.TextField(hint_text="Write a comment…", expand=True,
                                 border_radius=12, dense=True,
                                 on_submit=lambda e: send_comment())
    fav_button = ft.IconButton(ft.Icons.FAVORITE_BORDER, tooltip="Favorite",
                               visible=False)
    title_text = ft.Text("Details")

    def notify(msg: str, error: bool = False):
        page.open(ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.RED_400 if error else None))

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

    # ---------- rating dialog (slider, used for show grade and episodes) ----------

    def open_rating_dialog(title: str, current: int | None, on_save):
        value_text = ft.Text(f"{int(current or 7)}", size=42,
                             weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY)

        def on_slide(e):
            value_text.value = str(int(e.control.value))
            page.update()

        slider = ft.Slider(min=1, max=10, divisions=9,
                           value=float(current or 7), label="{value}",
                           on_change=on_slide)

        def save(e):
            page.close(dialog)
            on_save(int(slider.value))

        dialog = ft.AlertDialog(
            title=ft.Text(title),
            content=ft.Column(
                [
                    ft.Row([value_text, ft.Text("/10", size=18,
                                                color=ft.Colors.ON_SURFACE_VARIANT)],
                           alignment=ft.MainAxisAlignment.CENTER,
                           vertical_alignment=ft.CrossAxisAlignment.END, spacing=2),
                    slider,
                ],
                tight=True, width=300,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: page.close(dialog)),
                ft.FilledButton("Save", on_click=save),
            ],
        )
        page.open(dialog)

    # ---------- ratings summary ----------

    def apply_summary(s: dict):
        parts = []
        if s.get("overall_rating"):
            parts.append(f"Your grade {s['overall_rating']}/10")
        if s.get("episode_avg"):
            parts.append(f"Episodes {s['episode_avg']}/10 ({s['rated_episodes']} rated)")
        if s.get("combined_score"):
            parts.append(f"Combined ★ {s['combined_score']}")
        summary_text.value = " · ".join(parts) if parts else ""
        summary_text.visible = bool(parts)

    def refresh_summary():
        if not state["item"]:
            return
        try:
            apply_summary(api.list_episodes(state["item"]["id"]))
        except Exception:
            pass

    def patch_item(payload: dict):
        try:
            state["item"] = api.update_media(state["item"]["id"], payload)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        refresh_summary()
        build()

    # ---------- episodes (owned TV shows) ----------

    def build_episodes():
        episodes_section.controls = []
        item = state["item"]
        if not item or item["media_type"] != "tv_show":
            return
        if not item.get("tmdb_id"):
            episodes_section.controls = [
                section("Episodes"),
                ft.Text("Link this show to the catalog (Edit → search) to track episodes.",
                        color=ft.Colors.ON_SURFACE_VARIANT),
            ]
            return
        seasons = state["details"].get("seasons") or []
        if not seasons:
            return

        season_dd = ft.Dropdown(
            label="Season", width=230, dense=True,
            value=str(seasons[0]["season"]),
            options=[ft.dropdown.Option(str(s["season"]),
                                        f"{s['name']} · {s['episode_count']} eps")
                     for s in seasons],
            on_change=lambda e: load_season(int(e.control.value)),
        )
        episode_list = ft.Column(spacing=0)
        mark_all_btn = ft.TextButton("Mark season watched")

        def load_season(season_num: int):
            episode_list.controls = [ft.ProgressRing()]
            page.update()
            try:
                eps = api.tmdb_season(item["tmdb_id"], season_num)
                watched_data = api.list_episodes(item["id"])
            except Exception:
                episode_list.controls = [ft.Text("Could not load episodes")]
                page.update()
                return
            apply_summary(watched_data)
            watched = {(w["season"], w["episode"]): w for w in watched_data["watched"]}

            def episode_row(ep: dict) -> ft.Container:
                key = (ep["season"], ep["episode"])
                row_state = {"w": watched.get(key)}

                check_btn = ft.IconButton(icon_size=24)
                rate_btn = ft.TextButton()

                def render():
                    w = row_state["w"]
                    check_btn.icon = (ft.Icons.CHECK_CIRCLE if w
                                      else ft.Icons.RADIO_BUTTON_UNCHECKED)
                    check_btn.icon_color = (ft.Colors.PRIMARY if w
                                            else ft.Colors.ON_SURFACE_VARIANT)
                    rating = (w or {}).get("rating")
                    rate_btn.text = f"★ {rating}" if rating else "★"
                    rate_btn.style = ft.ButtonStyle(
                        color=ft.Colors.AMBER_400 if rating
                        else ft.Colors.ON_SURFACE_VARIANT)
                    rate_btn.visible = w is not None

                def toggle(e):
                    now_watched = row_state["w"] is None
                    try:
                        s = api.set_episode(item["id"], ep["season"], ep["episode"],
                                            watched=now_watched)
                    except ApiError as err:
                        notify(err.detail, error=True)
                        return
                    row_state["w"] = (
                        {"season": ep["season"], "episode": ep["episode"],
                         "rating": None}
                        if now_watched else None
                    )
                    apply_summary(s)
                    render()
                    page.update()

                def rate(e):
                    def save(value: int):
                        try:
                            s = api.set_episode(item["id"], ep["season"],
                                                ep["episode"], watched=True,
                                                rating=value)
                        except ApiError as err:
                            notify(err.detail, error=True)
                            return
                        row_state["w"] = {"season": ep["season"],
                                          "episode": ep["episode"],
                                          "rating": value}
                        apply_summary(s)
                        render()
                        page.update()

                    open_rating_dialog(
                        f"Rate E{ep['episode']:02d} · {ep['name']}",
                        (row_state["w"] or {}).get("rating"), save)

                check_btn.on_click = toggle
                rate_btn.on_click = rate
                render()
                return ft.Container(
                    content=ft.Row(
                        [
                            check_btn,
                            ft.Column(
                                [
                                    ft.Text(f"E{ep['episode']:02d} · {ep['name']}",
                                            max_lines=1,
                                            overflow=ft.TextOverflow.ELLIPSIS),
                                    ft.Text(ep.get("air_date") or "", size=11,
                                            color=ft.Colors.ON_SURFACE_VARIANT),
                                ],
                                spacing=0, expand=True,
                            ),
                            rate_btn,
                        ],
                        spacing=6,
                    ),
                    padding=ft.padding.symmetric(vertical=2),
                )

            def mark_all(e):
                try:
                    apply_summary(api.bulk_episodes(
                        item["id"], season_num,
                        [ep["episode"] for ep in eps], watched=True))
                except ApiError as err:
                    notify(err.detail, error=True)
                load_season(season_num)

            mark_all_btn.on_click = mark_all
            episode_list.controls = [episode_row(ep) for ep in eps]
            page.update()

        episodes_section.controls = [
            section("Episodes"),
            ft.Row([season_dd, mark_all_btn]),
            episode_list,
        ]
        load_season(seasons[0]["season"])

    # ---------- comments ----------

    def comment_tile(cm: dict) -> ft.Container:
        def toggle_like(e, cm=cm):
            try:
                (api.unlike_comment if cm["liked_by_me"] else api.like_comment)(cm["id"])
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load_comments()

        def delete(e, cm=cm):
            try:
                api.delete_comment(cm["id"])
            except ApiError as err:
                notify(err.detail, error=True)
                return
            load_comments()

        actions = [
            ft.TextButton(
                text=str(cm["likes"]) if cm["likes"] else "",
                icon=ft.Icons.FAVORITE if cm["liked_by_me"] else ft.Icons.FAVORITE_BORDER,
                on_click=toggle_like,
            ),
        ]
        if cm["mine"]:
            actions.append(ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=18,
                                         on_click=delete))
        return ft.Container(
            content=ft.Column(
                [
                    ft.Row([
                        ft.Text(cm["username"], weight=ft.FontWeight.W_600, size=13),
                        ft.Text(cm["created_at"][:10], size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                    ], spacing=8),
                    ft.Text(cm["text"], size=14),
                    ft.Row(actions, spacing=0),
                ],
                spacing=2,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=10,
            padding=10,
        )

    def load_comments():
        try:
            cms = api.comments(media_type(), tmdb_id(), display_title())
        except Exception:
            comments_column.controls = [ft.Text("Could not load comments")]
            page.update()
            return
        comments_column.controls = (
            [comment_tile(cm) for cm in cms]
            if cms else [ft.Text("No comments yet — be the first!",
                                 color=ft.Colors.ON_SURFACE_VARIANT)]
        )
        page.update()

    def send_comment():
        text = (comment_input.value or "").strip()
        if not text:
            return
        try:
            api.post_comment(media_type(), tmdb_id(), display_title(), text)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        comment_input.value = ""
        load_comments()

    # ---------- cast ----------

    def build_cast_section() -> list:
        credits = state["credits"]
        if not credits.get("cast") and not credits.get("directors"):
            return []
        controls = [section("Cast & crew")]
        if credits.get("directors"):
            controls.append(
                ft.Text(f"{credits.get('director_role', 'Directed by')} "
                        f"{', '.join(credits['directors'])}",
                        size=13, color=ft.Colors.ON_SURFACE_VARIANT)
            )
        if credits.get("cast"):
            api.prefetch_posters([c.get("profile_url") for c in credits["cast"]])
            people = []
            for c in credits["cast"]:
                b64 = api.poster_b64(c.get("profile_url"))
                photo = (
                    ft.Container(
                        content=ft.Image(src_base64=b64, width=64, height=64,
                                         fit=ft.ImageFit.COVER),
                        width=64, height=64, border_radius=32,
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    )
                    if b64
                    else ft.CircleAvatar(content=ft.Text(c["name"][:1]), radius=32)
                )
                people.append(
                    ft.Column(
                        [
                            photo,
                            ft.Text(c["name"], size=11, max_lines=2,
                                    text_align=ft.TextAlign.CENTER),
                            ft.Text(c["character"], size=10, max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                    color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        width=80, spacing=3,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    )
                )
            controls.append(ft.Row(people, spacing=10, scroll=ft.ScrollMode.AUTO))
        return controls

    # ---------- header + actions ----------

    def toggle_favorite(e):
        patch_item({"is_favorite": not state["item"]["is_favorite"]})

    def open_poster_zoom(e):
        src = ((state["item"] or state["catalog"]).get("poster_url")
               or state["details"].get("poster_url"))
        if not src:
            return
        big = api.poster_b64(src.replace("/w342/", "/w780/")) or api.poster_b64(src)
        if not big:
            return
        dialog = ft.AlertDialog(
            content=ft.Image(src_base64=big, width=430, border_radius=12,
                             fit=ft.ImageFit.CONTAIN),
            actions=[ft.TextButton("Close", on_click=lambda e: page.close(dialog))],
            content_padding=8,
        )
        page.open(dialog)

    def build():
        item, cat, details = state["item"], state["catalog"], state["details"]
        source = item or cat
        title_text.value = display_title()

        fav_button.visible = item is not None
        if item:
            fav_button.icon = (ft.Icons.FAVORITE if item["is_favorite"]
                               else ft.Icons.FAVORITE_BORDER)
            fav_button.icon_color = ft.Colors.RED_400 if item["is_favorite"] else None
            fav_button.on_click = toggle_favorite

        poster_b64 = api.poster_b64(
            source.get("poster_url") or details.get("poster_url"))
        poster_content = (
            ft.Image(src_base64=poster_b64, width=120, height=180,
                     fit=ft.ImageFit.COVER, border_radius=12)
            if poster_b64
            else ft.Container(width=120, height=180, border_radius=12,
                              bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                              content=ft.Icon(ft.Icons.MOVIE, size=40),
                              alignment=ft.alignment.center)
        )
        poster = ft.GestureDetector(content=poster_content, on_tap=open_poster_zoom,
                                    mouse_cursor=ft.MouseCursor.CLICK)

        facts = []
        vote = details.get("vote_average") or cat.get("vote_average")
        if vote:
            facts.append(f"★ {vote} community")
        author = source.get("author") or cat.get("author")
        if author:
            facts.append(author)
        pages = source.get("page_count") or cat.get("pages")
        if pages:
            facts.append(f"{pages} pages")
        runtime = details.get("runtime_minutes") or source.get("runtime_minutes")
        if runtime:
            facts.append(f"{runtime} min" if media_type() == "film"
                         else f"~{runtime} min/ep")
        if details.get("total_seasons"):
            facts.append(f"{details['total_seasons']} seasons · "
                         f"{details['total_episodes']} episodes")

        genres_str = details.get("genres") or source.get("genres") or ""
        genre_chips = ft.Row(
            [
                ft.Container(
                    content=ft.Text(g.strip(), size=12),
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=14,
                )
                for g in genres_str.split(",") if g.strip()
            ],
            wrap=True, spacing=6, run_spacing=6,
        )

        # action area — the ONLY part that depends on ownership
        if item:
            status_dd = ft.Dropdown(
                label="Status", value=item["status"], width=170, dense=True,
                options=[ft.dropdown.Option(v, lbl)
                         for v, lbl in status_options(media_type())],
                on_change=lambda e: patch_item({"status": e.control.value}),
            )

            def rate_show(e):
                open_rating_dialog(
                    f"Rate {display_title()}", item.get("rating"),
                    lambda v: patch_item({"rating": v}))

            grade_btn = ft.FilledTonalButton(
                text=f"★ {item['rating']}/10" if item.get("rating") else "Rate",
                icon=ft.Icons.STAR if item.get("rating") else ft.Icons.STAR_BORDER,
                on_click=rate_show,
            )
            action_controls = [ft.Row([status_dd, grade_btn], wrap=True, spacing=8)]

            if (item["media_type"] == "tv_show" and item.get("total_episodes")):
                eps = item.get("episodes_watched") or 0
                total = item["total_episodes"]
                pr = min(1.0, eps / total)
                action_controls.append(
                    ft.Column(
                        [
                            ft.ProgressBar(value=pr, color=ft.Colors.PRIMARY,
                                           bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
                            ft.Text(f"{eps}/{total} episodes · {round(pr * 100)}%",
                                    size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=3,
                    )
                )
            if item.get("url"):
                action_controls.append(
                    ft.TextButton("Open link", icon=ft.Icons.OPEN_IN_NEW,
                                  on_click=lambda e, u=item["url"]: page.launch_url(u))
                )
            action_controls.append(summary_text)
            action_area = ft.Column(action_controls, spacing=8)
        else:
            status_dd = ft.Dropdown(
                value="want_to_watch", width=170, dense=True,
                options=[ft.dropdown.Option(v, lbl)
                         for v, lbl in status_options(media_type(),
                                                      include_dropped=False)],
            )

            def add(e):
                payload = {
                    "media_type": media_type(),
                    "title": display_title(),
                    "year": cat.get("year"),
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
                notify(f'Added "{display_title()}" to your library')
                refresh_summary()
                build_episodes()
                build()

            action_area = ft.Row(
                [status_dd, ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=add)],
                spacing=8,
            )

        year = source.get("year")
        header = ft.Row(
            [
                poster,
                ft.Column(
                    [
                        ft.Text(display_title() + (f" ({year})" if year else ""),
                                size=20, weight=ft.FontWeight.BOLD, max_lines=3),
                        ft.Text(" · ".join(facts), size=13,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                                visible=bool(facts)),
                        genre_chips,
                        action_area,
                    ],
                    spacing=8, expand=True,
                ),
            ],
            spacing=16,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

        overview = details.get("overview") or cat.get("overview")
        body.controls = [header]
        if overview:
            body.controls += [section("Overview"), ft.Text(overview, size=14)]
        body.controls += build_cast_section()
        body.controls += [episodes_section] if episodes_section.controls else []
        body.controls += [
            section("Comments"),
            ft.Row([comment_input,
                    ft.IconButton(ft.Icons.SEND, on_click=lambda e: send_comment())]),
            comments_column,
        ]
        page.update()

    # ---------- load ----------

    def load():
        try:
            if ctx.get("item_id"):
                state["item"] = api.get_media(ctx["item_id"])
            elif state["catalog"].get("tmdb_id"):
                library = api.list_media(media_type=media_type())
                state["item"] = next(
                    (it for it in library
                     if it.get("tmdb_id") == state["catalog"]["tmdb_id"]),
                    None,
                )
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            body.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            body.controls = [ft.Text("Could not load this title", color=ft.Colors.RED_400)]
            page.update()
            return

        if tmdb_id():
            try:
                state["details"] = api.tmdb_details(media_type(), tmdb_id())
            except Exception:
                state["details"] = {}
            try:
                state["credits"] = api.tmdb_credits(media_type(), tmdb_id())
            except Exception:
                state["credits"] = {}

        refresh_summary()
        build_episodes()
        build()
        load_comments()

    view = ft.View(
        route="/title",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go(back_route)),
            title=title_text,
            actions=[fav_button],
        ),
        controls=[body],
        padding=16,
    )
    body.controls = [ft.Row([ft.ProgressRing()],
                            alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
