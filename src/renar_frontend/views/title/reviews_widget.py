#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.025136
Revised: 2026/08/24 12:40:02.025136

Reviews section for the title page: longer, considered write-ups distinct
from the casual Comments thread. The composer is only shown to whitelisted
reviewers (see api.me()'s can_review flag) — everyone else still sees the
list read-only, no explanatory message for the missing composer (silent
hiding, matching how other gated features in this app behave).
"""

import logging

import flet as ft

from api_client import ApiClient, log_api_failure
from branding import avatar, username_controls
from i18n import tr
from views.title.rating_widget import build_rating_gauge
from views.ui import loading_row, open_user_profile, run_action

_log = logging.getLogger(__name__)


def _action_button(**kwargs) -> ft.IconButton:
    return ft.IconButton(icon_size=18, width=32, height=32, padding=4, **kwargs)


def _open_composer(
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    tmdb_id: int | None,
    title: str,
    on_saved,
    existing: dict | None = None,
) -> None:
    _ = tr(page)
    state = {"rating": (existing or {}).get("rating") or 70}
    gauge = build_rating_gauge(page, state["rating"], lambda v: state.__setitem__("rating", v))
    text_field = ft.TextField(
        value=(existing or {}).get("text", ""),
        hint_text=_("Write your review…"),
        multiline=True,
        min_lines=4,
        max_lines=10,
        border_radius=12,
    )
    save_btn = ft.TextButton(_("Save"))

    def save(e):
        text = (text_field.value or "").strip()
        if not text:
            return

        def action():
            if existing is not None:
                return api.update_review(existing["id"], text, state["rating"])
            return api.create_review(media_type, tmdb_id, title, text, state["rating"])

        run_action(
            page,
            api,
            action,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=lambda: (page.pop_dialog(), on_saved()),
            busy_control=save_btn,
        )

    save_btn.on_click = save
    page.show_dialog(
        ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Text(_("Edit review") if existing else _("Write a review")),
                    ft.IconButton(ft.Icons.CLOSE, on_click=lambda e: page.pop_dialog()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            content=ft.Column(
                [gauge, text_field],
                tight=True,
                width=340,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
            ),
            actions=[save_btn],
        )
    )


def build_reviews(
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    tmdb_id: int | None,
    title: str,
    can_review: bool = False,
) -> ft.Column:
    _ = tr(page)
    reviews_column = ft.Column(spacing=0)
    latest_reviews: list = []
    composer_row = ft.Row(visible=False)

    def review_tile(rv: dict) -> ft.Container:
        def open_author(e, rv=rv):
            open_user_profile(page, rv["user_id"])

        def do_delete(e, rv=rv):
            run_action(
                page,
                api,
                lambda: api.delete_review(rv["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load_reviews,
            )

        def do_edit(e, rv=rv):
            _open_composer(page, api, notify, media_type, tmdb_id, title, load_reviews, existing=rv)

        if rv["mine"]:
            menu = ft.Row(
                [
                    _action_button(icon=ft.Icons.EDIT_OUTLINED, tooltip=_("Edit"), on_click=do_edit),
                    _action_button(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_color=ft.Colors.ERROR,
                        tooltip=_("Delete"),
                        on_click=do_delete,
                    ),
                ],
                spacing=0,
            )
        else:
            menu = ft.Container()

        body = [
            ft.Row(
                [
                    ft.Container(
                        content=ft.Row(username_controls(rv, size=13, _=_), spacing=4, tight=True),
                        on_click=open_author,
                    ),
                    ft.Container(
                        content=ft.Text(str(rv["rating"]), size=13, weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY),
                        bgcolor=ft.Colors.with_opacity(0.14, ft.Colors.PRIMARY),
                        border_radius=999,
                        padding=ft.Padding.symmetric(vertical=2, horizontal=8),
                    ),
                    ft.Container(expand=True),
                    ft.Text(rv["created_at"][:10], size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                    menu,
                ],
                spacing=8,
            ),
            ft.Text(rv["text"], size=14, color=ft.Colors.ON_SURFACE),
        ]
        row = ft.Row(
            [
                ft.Container(content=avatar(rv, 16, api), on_click=open_author),
                ft.Column(body, spacing=4, expand=True),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
        return ft.Container(content=row, padding=ft.Padding.symmetric(vertical=10))

    def rerender_reviews():
        if not latest_reviews:
            reviews_column.controls = [ft.Text(_("No reviews yet"), color=ft.Colors.ON_SURFACE_VARIANT)]
        else:
            hairline = ft.Colors.with_opacity(0.08, ft.Colors.OUTLINE)
            controls = []
            for i, rv in enumerate(latest_reviews):
                if i:
                    controls.append(ft.Divider(height=1, thickness=1, color=hairline))
                controls.append(review_tile(rv))
            reviews_column.controls = controls
        page.update()

    def load_reviews():
        try:
            rvs = api.reviews(media_type, tmdb_id, title)
        except Exception:
            log_api_failure(_log, "could not load reviews for tmdb_id=%r", tmdb_id)
            reviews_column.controls = [ft.Text(_("Could not load reviews"))]
            page.update()
            return
        latest_reviews[:] = rvs
        mine = next((rv for rv in rvs if rv["mine"]), None)
        composer_row.visible = can_review and mine is None
        rerender_reviews()

    def open_new(e):
        _open_composer(page, api, notify, media_type, tmdb_id, title, load_reviews)

    composer_row.controls = [
        ft.OutlinedButton(_("Write a review"), icon=ft.Icons.RATE_REVIEW_OUTLINED, on_click=open_new)
    ]
    section = ft.Column(
        [
            composer_row,
            ft.Container(content=reviews_column, padding=ft.Padding.only(top=4)),
        ],
        spacing=10,
    )
    reviews_column.controls = [loading_row(page)]
    page.run_thread(load_reviews)
    return section
