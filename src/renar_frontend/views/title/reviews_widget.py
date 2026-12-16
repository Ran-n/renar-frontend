#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.025136
Revised: 2026/12/14 01:22:57.943170

Reviews section for the title page: longer, considered write-ups distinct
from the casual Comments thread. The composer is only shown to whitelisted
reviewers (see api.me()'s can_review flag) — everyone else still sees the
list read-only, no explanatory message for the missing composer (silent
hiding, matching how other gated features in this app behave). Someone
else's review can be reported for moderation, or its author blocked.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from api_params import ThreadRef
from branding import avatar, username_controls
from branding.text_colors import text_primary
from i18n import tr
from media_labels import format_moment_day
from share import share_comment_card
from share_comment_layout import CommentCard
from views.confirm_dialog import Confirmation, open_confirm_dialog
from views.load_failure import failure_with_retry
from views.single_action import SingleAction
from views.social.block_action import block_menu_item, confirm_block
from views.social.report_action import ReportCalls, report_menu_item, toggle_report
from views.title.rating_widget import build_rating_gauge, rating_from_text
from views.title.reactions import ReactionCalls, action_button, build_reaction_pills
from views.ui import close_dialog, handle_401, loading_row, open_user_profile

_log = logging.getLogger(__name__)


# Size reason: over the limits until BACKLOG B36 splits it.
def _open_composer(
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    title_id: int | None,
    title: str,
    on_saved,
    existing: dict | None = None,
) -> None:
    _ = tr(page)
    single = SingleAction(page, api, lambda msg: notify(msg, error=True))
    state = {"rating": (existing or {}).get("rating") or 70}
    rating_fields: list[ft.TextField] = []
    gauge = build_rating_gauge(
        page, state["rating"], lambda v: state.__setitem__("rating", v), field_sink=rating_fields.append
    )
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
        if not text or not _take_typed_rating(
            rating_fields, state, lambda: notify(_("Enter a rating from 1 to 100"), error=True)
        ):
            return

        def action():
            if existing is not None:
                return api.update_review(existing["id"], text, state["rating"])
            return api.create_review(ThreadRef(media_type, title_id, title), text, state["rating"])

        single.run(action, lambda: (close_dialog(page, dialog), on_saved()), busy_control=save_btn)

    save_btn.on_click = save
    dialog = ft.AlertDialog(
        title=ft.Row(
            [
                ft.Text(_("Edit review") if existing else _("Write a review")),
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: close_dialog(page, dialog)),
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
    page.show_dialog(dialog)


# Size reason: over the limits until BACKLOG B36 splits it.
def build_reviews(  # noqa: C901, PLR0915 until BACKLOG B36 splits it
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    title_id: int | None,
    title: str,
    can_review: bool = False,
    poster_url: str | None = None,
    kind: str | None = None,
) -> ft.Column:
    """`poster_url` and `kind` (e.g. "Film") only feed the share card."""
    _ = tr(page)
    reactions = ReactionCalls(api.like_review, api.unlike_review, api.dislike_review, api.undislike_review)
    report_calls = ReportCalls(api.report_review, api.unreport_review, _("Review reported"))
    single = SingleAction(page, api, lambda msg: notify(msg, error=True))
    reviews_column = ft.Column(spacing=0)
    latest_reviews: list = []
    composer_row = ft.Row(visible=False)

    # Size reason: over the limits until BACKLOG B36 splits it.
    def review_tile(rv: dict) -> ft.Container:
        def open_author(e, rv=rv):
            open_user_profile(page, rv["user_id"])

        def do_delete(e, rv=rv):
            words = Confirmation(_("Delete your review?"), _("This can't be undone."), _("Delete"))
            open_confirm_dialog(page, words, lambda: single.run(lambda: api.delete_review(rv["id"]), load_reviews))

        def do_edit(e, rv=rv):
            _open_composer(page, api, notify, media_type, title_id, title, load_reviews, existing=rv)

        def report(e, rv=rv):
            toggle_report(page, api, notify, _, report_calls, rv, on_changed=rerender_reviews)

        def block_author(e, rv=rv):
            # reload, not repaint: the server drops their reviews
            confirm_block(page, api, rv["user_id"], rv.get("username") or "?", on_done=load_reviews)

        def share(e, rv=rv):
            # the comment card with the review as its quote: same author
            # block, and the review's own grade in the personal-grade pill
            share_comment_card(
                page,
                api,
                CommentCard(
                    title=title,
                    poster_url=poster_url,
                    comment_text=rv["text"],
                    author_name=rv.get("username") or "?",
                    author_avatar=rv.get("avatar"),
                    author_ring_color=rv.get("ring_color"),
                    author_name_color=rv.get("name_color"),
                    author_badge=rv.get("badge"),
                    author_rating=rv.get("rating"),
                    created_at=format_moment_day(rv["created_at"], _),
                    likes=rv.get("likes") or 0,
                    dislikes=rv.get("dislikes") or 0,
                    kind=f"{kind} · {_('Review')}" if kind else _("Review"),
                ),
            )

        like_pill, dislike_pill = build_reaction_pills(page, api, notify, _, rv, reactions, rerender_reviews)
        actions = ft.Row(
            [
                like_pill,
                dislike_pill,
                ft.Container(expand=True),
                action_button(icon=ft.Icons.SHARE_OUTLINED, tooltip=_("Share"), on_click=share),
            ],
            spacing=2,
        )

        if rv["mine"]:
            menu = ft.Row(
                [
                    action_button(icon=ft.Icons.EDIT_OUTLINED, tooltip=_("Edit"), on_click=do_edit),
                    action_button(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_color=ft.Colors.ERROR,
                        tooltip=_("Delete"),
                        on_click=do_delete,
                    ),
                ],
                spacing=0,
            )
        else:
            reported = rv.get("reported_by_me", False)
            menu = ft.PopupMenuButton(
                icon=ft.Icons.MORE_VERT,
                icon_color=ft.Colors.ERROR if reported else ft.Colors.ON_SURFACE_VARIANT,
                icon_size=18,
                tooltip=_("More options"),
                items=[report_menu_item(_, rv, report), block_menu_item(_("Block author"), block_author)],
            )

        body = [
            ft.Row(
                [
                    ft.Container(
                        content=ft.Row(username_controls(rv, page=page, size=13, _=_), spacing=4, tight=True),
                        on_click=open_author,
                    ),
                    ft.Container(
                        content=ft.Text(str(rv["rating"]), size=13, weight=ft.FontWeight.BOLD, color=text_primary()),
                        bgcolor=ft.Colors.with_opacity(0.14, ft.Colors.PRIMARY),
                        border_radius=999,
                        padding=ft.Padding.symmetric(vertical=2, horizontal=8),
                    ),
                    ft.Container(expand=True),
                    ft.Text(format_moment_day(rv["created_at"], _), size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                    menu,
                ],
                spacing=8,
            ),
            ft.Text(rv["text"], size=14, color=ft.Colors.ON_SURFACE),
            actions,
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

    def retry_reviews():
        reviews_column.controls = [loading_row(page)]
        page.update()
        page.run_thread(load_reviews)

    def load_reviews():
        try:
            rvs = api.reviews(media_type, title_id, title)
        except Exception as err:
            log_api_failure(_log, "could not load reviews for title_id=%r", title_id)
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            if latest_reviews:
                notify(_("Could not load reviews"), error=True)  # the list on screen stays
                return
            reviews_column.controls = [failure_with_retry(page, _("Could not load reviews"), retry_reviews)]
            page.update()
            return
        latest_reviews[:] = rvs
        mine = next((rv for rv in rvs if rv["mine"]), None)
        composer_row.visible = can_review and mine is None
        rerender_reviews()

    def open_new(e):
        _open_composer(page, api, notify, media_type, title_id, title, load_reviews)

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


def _take_typed_rating(fields: list[ft.TextField], state: dict, refuse) -> bool:
    """Put the rating the gauge's field shows into `state` (clamped into 1-100, the field rewritten to match), so a
    review saves what the field reads. A field with no number calls `refuse` and gives False."""
    if not fields:
        return True
    value = rating_from_text(fields[0].value)
    if value is None:
        refuse()
        return False
    fields[0].value = str(value)
    state["rating"] = value
    return True
