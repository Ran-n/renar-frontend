#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.941965
Revised: 2026/08/18 10:36:53.971628

Shared comment thread, used by both the title page and the episode page.

A thread is scoped by (media_type, tmdb_id-or-title) and optionally by
(season, episode) for per-episode comments. Comments nest: any comment can
be replied to (the server returns replies nested under their parent), and
any other user's comment can be reported for moderation (the flag is a
toggle: tapping it again retracts the report).
"""

import asyncio
import logging

import flet as ft

from api_client import ApiClient, log_api_failure
from branding import avatar, username_controls
from i18n import tr
from share import share_comment_card
from views.ui import loading_row, open_user_profile, run_action

_log = logging.getLogger(__name__)


def _action_button(**kwargs) -> ft.IconButton:
    """Dense IconButton for comment action rows: Material's default 48px
    touch target dwarfs the 18px icons and doubles each tile's height."""
    return ft.IconButton(icon_size=18, width=32, height=32, padding=4, **kwargs)


def _reaction_pill(
    *, active_icon, inactive_icon, active: bool, count: int, color: str, tooltip: str, on_click
) -> ft.Container:
    """Like/dislike as a tinted pill (icon + count), not a bare icon with
    Flet's default notification-style badge — a solid circle stamped on the
    icon's corner reads as an unread alert, not a tally."""
    fg = color if active else ft.Colors.ON_SURFACE_VARIANT
    row = [ft.Icon(active_icon if active else inactive_icon, size=15, color=fg)]
    if count:
        row.append(
            ft.Text(str(count), size=12, color=fg, weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_400)
        )
    return ft.Container(
        content=ft.Row(row, spacing=4, tight=True),
        bgcolor=ft.Colors.with_opacity(0.14, color) if active else None,
        border_radius=999,
        padding=ft.Padding.symmetric(vertical=5, horizontal=9),
        on_click=on_click,
        tooltip=tooltip,
        ink=True,
        animate=150,
    )


def build_comments(
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    tmdb_id: int | None,
    title: str,
    season: int | None = None,
    episode: int | None = None,
    scroll_container: ft.Column | None = None,
    poster_url: str | None = None,
    kind: str | None = None,
    show_title: str | None = None,
    episode_label: str | None = None,
) -> ft.Column:
    _ = tr(page)
    comments_column = ft.Column(spacing=0)
    comment_input = ft.TextField(hint_text=_("Write a comment…"), expand=True, border_radius=12, dense=True)
    # the last fetched thread, kept around so a like/dislike/report toggle can
    # repaint from it directly (see rerender_comments) instead of re-issuing
    # `GET /comments` and rebuilding the whole tree just to flip one flag
    latest_cms: list = []

    def comment_tile(cm: dict, depth: int = 0) -> ft.Container:
        # Reaction pills disable themselves for the duration of their own
        # request (via run_action's busy_control) so a rapid double-tap can't
        # fire a second like/dislike call before the first one's callback has
        # applied its local count/flag update — the second tap used to race
        # ahead and flip the locally-tracked state back before the first
        # response landed, desyncing the display from the server.
        reaction_pills: dict[str, ft.Container] = {}

        def open_author(e, cm=cm):
            open_user_profile(page, cm["user_id"])

        def toggle_like(e, cm=cm):
            # like/dislike are mutually exclusive server-side (one reaction
            # row per user — see comments.py's _set_reaction) so the new
            # state is fully predictable here; no need to refetch the thread
            # just to learn what the tap itself already determined
            def on_liked():
                if cm["liked_by_me"]:
                    cm["likes"] -= 1
                    cm["liked_by_me"] = False
                else:
                    cm["likes"] += 1
                    cm["liked_by_me"] = True
                    if cm.get("disliked_by_me"):
                        cm["dislikes"] -= 1
                        cm["disliked_by_me"] = False
                rerender_comments()

            run_action(
                page,
                api,
                lambda: (api.unlike_comment if cm["liked_by_me"] else api.like_comment)(cm["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_liked,
                busy_control=reaction_pills.get("like"),
            )

        def toggle_dislike(e, cm=cm):
            def on_disliked():
                if cm["disliked_by_me"]:
                    cm["dislikes"] -= 1
                    cm["disliked_by_me"] = False
                else:
                    cm["dislikes"] += 1
                    cm["disliked_by_me"] = True
                    if cm.get("liked_by_me"):
                        cm["likes"] -= 1
                        cm["liked_by_me"] = False
                rerender_comments()

            run_action(
                page,
                api,
                lambda: (api.undislike_comment if cm["disliked_by_me"] else api.dislike_comment)(cm["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_disliked,
                busy_control=reaction_pills.get("dislike"),
            )

        def delete(e, cm=cm):
            run_action(
                page,
                api,
                lambda: api.delete_comment(cm["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load_comments,
            )

        def toggle_report(e, cm=cm):
            reported = cm.get("reported_by_me", False)

            def on_done():
                notify(_("Report removed") if reported else _("Comment reported"))
                cm["reported_by_me"] = not reported
                rerender_comments()

            run_action(
                page,
                api,
                lambda: (api.unreport_comment if reported else api.report_comment)(cm["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_done,
            )

        def share(e, cm=cm):
            share_comment_card(
                page,
                api,
                title=title,
                poster_url=poster_url,
                comment_text=cm["text"],
                author_name=cm.get("username") or "?",
                author_avatar=cm.get("avatar"),
                author_ring_color=cm.get("ring_color"),
                author_name_color=cm.get("name_color"),
                author_badge=cm.get("badge"),
                author_seen=cm.get("seen_by_author") or False,
                author_rating=cm.get("author_rating"),
                created_at=cm["created_at"][:10],
                likes=cm.get("likes") or 0,
                dislikes=cm.get("dislikes") or 0,
                kind=kind,
                show_title=show_title,
                episode_label=episode_label,
            )

        reply_holder = ft.Column(spacing=6)

        def send_reply(field: ft.TextField, cm=cm):
            text = (field.value or "").strip()
            if not text:
                return
            run_action(
                page,
                api,
                lambda: api.post_comment(media_type, tmdb_id, title, text, season, episode, parent_id=cm["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load_comments,
            )

        def toggle_reply(e):
            if reply_holder.controls:
                reply_holder.controls.clear()
            else:
                field = ft.TextField(
                    hint_text=_("Write a reply…"), expand=True, border_radius=12, dense=True, autofocus=True
                )
                field.on_submit = lambda e, f=field: send_reply(f)
                reply_holder.controls.append(
                    ft.Row([
                        field,
                        _action_button(icon=ft.Icons.SEND, on_click=lambda e, f=field: send_reply(f)),
                    ])
                )
            page.update()

        if cm["mine"]:
            more_menu = ft.PopupMenuButton(
                icon=ft.Icons.MORE_VERT,
                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                icon_size=18,
                items=[
                    ft.PopupMenuItem(
                        content=ft.Text(_("Delete"), color=ft.Colors.ERROR),
                        icon=ft.Icons.DELETE_OUTLINE,
                        on_click=delete,
                    )
                ],
            )
        else:
            reported = cm.get("reported_by_me", False)
            more_menu = ft.PopupMenuButton(
                icon=ft.Icons.MORE_VERT,
                icon_color=ft.Colors.ERROR if reported else ft.Colors.ON_SURFACE_VARIANT,
                icon_size=18,
                items=[
                    ft.PopupMenuItem(
                        content=ft.Text(_("Unreport") if reported else _("Report")),
                        icon=ft.Icons.FLAG if reported else ft.Icons.FLAG_OUTLINED,
                        on_click=toggle_report,
                    )
                ],
            )
        reaction_pills["like"] = _reaction_pill(
            active_icon=ft.Icons.THUMB_UP,
            inactive_icon=ft.Icons.THUMB_UP_OUTLINED,
            active=cm["liked_by_me"],
            count=cm["likes"],
            color=ft.Colors.PRIMARY,
            tooltip=_("Unlike") if cm["liked_by_me"] else _("Like"),
            on_click=toggle_like,
        )
        reaction_pills["dislike"] = _reaction_pill(
            active_icon=ft.Icons.THUMB_DOWN,
            inactive_icon=ft.Icons.THUMB_DOWN_OUTLINED,
            active=cm["disliked_by_me"],
            count=cm["dislikes"],
            color=ft.Colors.ERROR,
            tooltip=_("Remove dislike") if cm["disliked_by_me"] else _("Dislike"),
            on_click=toggle_dislike,
        )
        actions = ft.Row(
            [
                reaction_pills["like"],
                reaction_pills["dislike"],
                ft.TextButton(
                    content=ft.Text(_("Reply"), size=12),
                    icon=ft.Icons.REPLY_OUTLINED,
                    style=ft.ButtonStyle(
                        color=ft.Colors.ON_SURFACE_VARIANT,
                        icon_size=15,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=0),
                    ),
                    on_click=toggle_reply,
                ),
                ft.Container(expand=True),
                _action_button(icon=ft.Icons.SHARE_OUTLINED, tooltip=_("Share"), on_click=share),
                more_menu,
            ],
            spacing=2,
        )
        body = [
            ft.Row(
                [
                    ft.Container(
                        content=ft.Row(username_controls(cm, size=13, _=_), spacing=4, tight=True),
                        on_click=open_author,
                    ),
                    ft.Container(expand=True),
                    ft.Text(cm["created_at"][:10], size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=8,
            ),
            ft.Text(cm["text"], size=14, color=ft.Colors.ON_SURFACE),
            actions,
            reply_holder,
        ]
        replies = cm.get("replies", [])
        if replies:
            replies_key = ft.ScrollKey(f"replies-{cm['id']}")
            replies_col = ft.Column(
                [comment_tile(r, depth + 1) for r in replies], spacing=0, visible=False, key=replies_key
            )
            chevron = ft.Icon(ft.Icons.KEYBOARD_ARROW_RIGHT, size=16, color=ft.Colors.PRIMARY)
            label = ft.Text(
                _("1 reply") if len(replies) == 1 else _("{n} replies").format(n=len(replies)),
                size=12,
                color=ft.Colors.PRIMARY,
                weight=ft.FontWeight.W_600,
            )

            async def toggle_replies(e):
                replies_col.visible = not replies_col.visible
                chevron.icon = ft.Icons.KEYBOARD_ARROW_DOWN if replies_col.visible else ft.Icons.KEYBOARD_ARROW_RIGHT
                label.value = (
                    _("Hide replies")
                    if replies_col.visible
                    else (_("1 reply") if len(replies) == 1 else _("{n} replies").format(n=len(replies)))
                )
                page.update()
                # scroll_to does the Flutter "ensureVisible" minimal-scroll
                # thing: targeting the toggle (already on-screen — the user
                # just tapped it) is a no-op. Target the reply block itself
                # so the newly-revealed content is what gets pulled into view.
                if replies_col.visible and scroll_container is not None:
                    await asyncio.sleep(0.05)
                    await scroll_container.scroll_to(scroll_key=replies_key, duration=250)

            body.append(
                ft.Container(
                    content=ft.Row([chevron, label], spacing=2, tight=True),
                    on_click=toggle_replies,
                    padding=ft.Padding.only(top=2, bottom=2),
                )
            )
            body.append(replies_col)
        row = ft.Row(
            [
                ft.Container(content=avatar(cm, 16, api), on_click=open_author),
                ft.Column(body, spacing=4, expand=True),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
        if depth == 0:
            return ft.Container(content=row, padding=ft.Padding.symmetric(vertical=10))
        # replies hang off a hairline rail instead of nesting another card —
        # depth reads from the connector's indent, not a new box
        return ft.Container(
            content=row,
            padding=ft.Padding.only(left=14, top=8, bottom=2),
            margin=ft.Margin.only(left=13),
            border=ft.Border(left=ft.BorderSide(2, ft.Colors.with_opacity(0.18, ft.Colors.OUTLINE))),
        )

    def rerender_comments():
        """Rebuild the tree from the already-fetched `latest_cms` — no
        network call, just repainting local data a toggle just changed."""
        if not latest_cms:
            comments_column.controls = [
                ft.Text(_("No comments yet — be the first!"), color=ft.Colors.ON_SURFACE_VARIANT)
            ]
        else:
            hairline = ft.Colors.with_opacity(0.08, ft.Colors.OUTLINE)
            controls = []
            for i, cm in enumerate(latest_cms):
                if i:
                    controls.append(ft.Divider(height=1, thickness=1, color=hairline))
                controls.append(comment_tile(cm))
            comments_column.controls = controls
        page.update()

    def load_comments():
        try:
            cms = api.comments(media_type, tmdb_id, title, season, episode)
        except Exception:
            log_api_failure(_log, "could not load comments for tmdb_id=%r", tmdb_id)
            comments_column.controls = [ft.Text(_("Could not load comments"))]
            page.update()
            return
        latest_cms[:] = cms
        rerender_comments()

    def refresh_my_rating(value: int | None):
        """Patch `author_rating` on the viewer's own comment(s) in the
        already-fetched thread. Rating happens through a completely
        separate widget (rating_widget.py) with no server push back to
        this one, so without this the share-card export and the comment
        tile itself would show a stale grade until the thread happens to
        reload (e.g. navigating away and back)."""

        def walk(cms: list) -> bool:
            changed = False
            for cm in cms:
                if cm.get("mine"):
                    cm["author_rating"] = value
                    changed = True
                if cm.get("replies") and walk(cm["replies"]):
                    changed = True
            return changed

        if walk(latest_cms):
            rerender_comments()

    def send_comment():
        text = (comment_input.value or "").strip()
        if not text:
            return

        def on_sent():
            comment_input.value = ""
            load_comments()

        run_action(
            page,
            api,
            lambda: api.post_comment(media_type, tmdb_id, title, text, season, episode),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_sent,
        )

    comment_input.on_submit = lambda e: send_comment()

    send_button = ft.IconButton(
        ft.Icons.SEND_ROUNDED,
        icon_size=18,
        tooltip=_("Post"),
        style=ft.ButtonStyle(bgcolor=ft.Colors.PRIMARY, color=ft.Colors.ON_PRIMARY, shape=ft.CircleBorder()),
        on_click=lambda e: send_comment(),
    )
    section = ft.Column(
        [
            ft.Row([comment_input, send_button], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(
                content=comments_column,
                padding=ft.Padding.only(top=4),
            ),
        ],
        spacing=10,
    )
    # load in the background: the page that embeds this section must not
    # wait a network round-trip for comments before it can paint at all
    comments_column.controls = [loading_row(page)]
    page.run_thread(load_comments)
    section.refresh_my_rating = refresh_my_rating
    return section
