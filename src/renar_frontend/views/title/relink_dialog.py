#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 00:00:00.000000
Revised: 2026/11/30 03:36:30.870759

"Link to catalog" dialog for an entry that came out of an import with no
TMDB match (Title.tmdb_id is None — no poster, no episode tracking).
Lets the user search TMDB and pick the right match by hand.
"""
# File-size reason: functions over the clean-code limits (`open_relink_dialog`, `set_busy` and `set_status`
# (bool flags)) until the split planned in BACKLOG.md B36 lands.

import logging

import flet as ft

from api_client import ApiClient, ApiError
from i18n import get_lang, tr
from views.ui import api_error_message, close_dialog, handle_401, loading_row, make_notifier, poster_image, run_action

_log = logging.getLogger(__name__)


def open_relink_dialog(
    page: ft.Page,
    api: ApiClient,
    *,
    item_id: int,
    media_type: str,
    initial_query: str,
    on_relinked: callable,
) -> None:
    _ = tr(page)
    notify = make_notifier(page)

    query_field = ft.TextField(
        label=_("Search"),
        value=initial_query,
        dense=True,
        autofocus=True,
        expand=True,
    )
    status_text = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    results_col = ft.Column([], spacing=4, scroll=ft.ScrollMode.AUTO, height=340)
    busy_overlay = ft.Container(
        content=loading_row(page),
        alignment=ft.Alignment.CENTER,
        bgcolor=ft.Colors.with_opacity(0.6, ft.Colors.SURFACE),
        visible=False,
    )
    close_button = ft.IconButton(
        ft.Icons.CLOSE,
        tooltip=_("Close"),
        on_click=lambda e: close_dialog(page, dialog),
        icon_size=18,
        style=ft.ButtonStyle(padding=0),
    )
    search_button = ft.IconButton(ft.Icons.SEARCH, tooltip=_("Search"))

    def set_busy(busy: bool):
        busy_overlay.visible = busy
        close_button.disabled = busy
        search_button.disabled = busy
        query_field.disabled = busy
        page.update()

    def set_status(msg: str, error: bool = False):
        status_text.value = msg
        status_text.color = ft.Colors.ERROR if error else ft.Colors.ON_SURFACE_VARIANT
        page.update()

    def pick(result: dict):
        set_busy(True)
        set_status("")

        def do_relink():
            api.update_media(item_id, {"tmdb_id": result["tmdb_id"]})

        def on_error(msg: str):
            set_busy(False)
            set_status(msg, error=True)

        def on_success():
            close_dialog(page, dialog)
            notify(_('Linked to "{title}"').format(title=result["title"]))
            on_relinked()

        run_action(
            page,
            api,
            do_relink,
            on_error=on_error,
            unreachable_msg=_("Cannot reach server"),
            on_success=on_success,
        )

    def render_results(results: list[dict]):
        if not results:
            results_col.controls = [
                ft.Text(_("No matches found"), color=ft.Colors.ON_SURFACE_VARIANT),
            ]
            page.update()
            return
        rows = []
        for r in results:
            year_text = f" ({r['year']})" if r.get("year") else ""
            row = ft.Container(
                content=ft.Row(
                    [
                        poster_image(api, r.get("poster_url"), ft.Icons.MOVIE_OUTLINED, width=40, height=60),
                        ft.Text(f"{r['title']}{year_text}", expand=True),
                    ],
                    spacing=10,
                ),
                padding=6,
                border_radius=8,
                ink=True,
                on_click=lambda e, r=r: pick(r),
            )
            rows.append(row)
        results_col.controls = rows
        page.update()

    latest: dict = {"token": None}

    def do_search(e=None):
        query = (query_field.value or "").strip()
        if not query:
            return
        set_status("")
        results_col.controls = [loading_row(page)]
        page.update()

        token = latest["token"] = object()

        def work():
            try:
                results = api.tmdb_search(query, media_type, get_lang(page))
            except Exception as err:
                if isinstance(err, ApiError) and handle_401(page, api, err):
                    return
                if latest["token"] is token:
                    reason = api_error_message(err, _)
                    results_col.controls = [ft.Text(reason, color=ft.Colors.ERROR)]
                    page.update()
                return
            if latest["token"] is token:  # a newer search's results win
                render_results(results)

        page.run_thread(work)

    query_field.on_submit = do_search
    search_button.on_click = do_search

    dialog = ft.AlertDialog(
        title=ft.Row(
            [ft.Text(_("Link to catalog"), expand=True), close_button],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        content=ft.Stack(
            [
                ft.Column(
                    [ft.Row([query_field, search_button]), status_text, results_col],
                    tight=True,
                    width=420,
                    height=420,
                ),
                busy_overlay,
            ],
            width=420,
            height=420,
        ),
    )
    page.show_dialog(dialog)
    do_search()
