#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.941965
Revised: 2026/07/08 18:07:35.113976

Shared comment thread, used by both the title page and the episode page.

A thread is scoped by (media_type, tmdb_id-or-title) and optionally by
(season, episode) for per-episode comments.
"""

import flet as ft

from api_client import ApiClient, ApiError
from branding import avatar
from i18n import tr


def build_comments(
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    tmdb_id: int | None,
    title: str,
    season: int | None = None,
    episode: int | None = None,
) -> ft.Column:
    _ = tr(page)
    comments_column = ft.Column(spacing=6)
    comment_input = ft.TextField(hint_text=_("Write a comment…"), expand=True, border_radius=12, dense=True)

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
            ft.IconButton(
                icon=ft.Icons.FAVORITE if cm["liked_by_me"] else ft.Icons.FAVORITE_BORDER,
                icon_color=ft.Colors.ERROR if cm["liked_by_me"] else None,
                icon_size=18,
                badge=str(cm["likes"]) if cm["likes"] else None,
                tooltip=_("Unlike") if cm["liked_by_me"] else _("Like"),
                on_click=toggle_like,
            ),
        ]
        if cm["mine"]:
            actions.append(ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_size=18, on_click=delete))
        return ft.Container(
            content=ft.Row(
                [
                    avatar(cm, 16, api),
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(cm["username"], weight=ft.FontWeight.W_600, size=13),
                                    ft.Text(cm["created_at"][:10], size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                                ],
                                spacing=8,
                            ),
                            ft.Text(cm["text"], size=14),
                            ft.Row(actions, spacing=0),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=10,
            padding=10,
        )

    def load_comments():
        try:
            cms = api.comments(media_type, tmdb_id, title, season, episode)
        except Exception:
            comments_column.controls = [ft.Text(_("Could not load comments"))]
            page.update()
            return
        comments_column.controls = (
            [comment_tile(cm) for cm in cms]
            if cms
            else [ft.Text(_("No comments yet — be the first!"), color=ft.Colors.ON_SURFACE_VARIANT)]
        )
        page.update()

    def send_comment():
        text = (comment_input.value or "").strip()
        if not text:
            return
        try:
            api.post_comment(media_type, tmdb_id, title, text, season, episode)
        except ApiError as err:
            notify(err.detail, error=True)
            return
        comment_input.value = ""
        load_comments()

    comment_input.on_submit = lambda e: send_comment()

    section = ft.Column(
        [
            ft.Row([comment_input, ft.IconButton(ft.Icons.SEND, on_click=lambda e: send_comment())]),
            comments_column,
        ],
        spacing=6,
    )
    load_comments()
    return section
