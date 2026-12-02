#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.784892
Revised: 2026/11/30 03:36:30.493460

Like/dislike controls shared by everything a user can react to on a title
page (comments and reviews): the tinted pill, the local state update a tap
implies, and the wiring of both pills to their API calls.
"""
# File-size reason: functions over the clean-code limits (`reaction_pill` (bool flag `active`),
# `build_reaction_pills` (7 params)) until the split planned in BACKLOG.md B36 lands.

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from api_client import ApiClient
from views.ui import run_action

LIKE = "like"
DISLIKE = "dislike"


@dataclass(frozen=True)
class ReactionCalls:
    """The four API calls behind one kind of reactable thing, each taking
    the thing's id (e.g. `api.like_comment`, `api.unlike_comment`, ...)."""

    like: Callable[[int], None]
    unlike: Callable[[int], None]
    dislike: Callable[[int], None]
    undislike: Callable[[int], None]


def action_button(**kwargs) -> ft.IconButton:
    """Dense IconButton for action rows: Material's default 48px touch
    target dwarfs the 18px icons and doubles each tile's height."""
    return ft.IconButton(icon_size=18, width=32, height=32, padding=4, **kwargs)


def reaction_pill(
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


def apply_reaction(item: dict, kind: str) -> None:
    """Update `item`'s counts and flags for a tap on its `kind` pill.

    Like and dislike are mutually exclusive server-side (one reaction row
    per user), so the new state is fully predictable from the tap: tapping
    the active pill removes the reaction, tapping the other one moves it.
    No refetch needed just to learn what the tap itself already determined.
    """
    other = DISLIKE if kind == LIKE else LIKE
    mine, count = f"{kind}d_by_me", f"{kind}s"
    other_mine, other_count = f"{other}d_by_me", f"{other}s"
    if item[mine]:
        item[count] -= 1
        item[mine] = False
        return
    item[count] += 1
    item[mine] = True
    if item.get(other_mine):
        item[other_count] -= 1
        item[other_mine] = False


def build_reaction_pills(
    page: ft.Page,
    api: ApiClient,
    notify,
    _,
    item: dict,
    calls: ReactionCalls,
    on_changed: Callable[[], None],
) -> tuple[ft.Container, ft.Container]:
    """The (like, dislike) pills for `item`, wired to `calls`.

    A successful tap updates `item` in place (see apply_reaction) and calls
    `on_changed` so the owner repaints from its local data. Each pill
    disables itself for the duration of its own request (run_action's
    busy_control), so a rapid double-tap can't fire a second call before the
    first one's callback has applied its update — the second tap used to
    race ahead and flip the local state back, desyncing it from the server.
    """
    pills: dict[str, ft.Container] = {}

    def toggle(kind: str):
        def on_click(e):
            if kind == LIKE:
                call = calls.unlike if item["liked_by_me"] else calls.like
            else:
                call = calls.undislike if item["disliked_by_me"] else calls.dislike

            def on_success():
                apply_reaction(item, kind)
                on_changed()

            run_action(
                page,
                api,
                lambda: call(item["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_success,
                busy_control=pills.get(kind),
            )

        return on_click

    pills[LIKE] = reaction_pill(
        active_icon=ft.Icons.THUMB_UP,
        inactive_icon=ft.Icons.THUMB_UP_OUTLINED,
        active=item["liked_by_me"],
        count=item["likes"],
        color=ft.Colors.PRIMARY,
        tooltip=_("Unlike") if item["liked_by_me"] else _("Like"),
        on_click=toggle(LIKE),
    )
    pills[DISLIKE] = reaction_pill(
        active_icon=ft.Icons.THUMB_DOWN,
        inactive_icon=ft.Icons.THUMB_DOWN_OUTLINED,
        active=item["disliked_by_me"],
        count=item["dislikes"],
        color=ft.Colors.ERROR,
        tooltip=_("Remove dislike") if item["disliked_by_me"] else _("Dislike"),
        on_click=toggle(DISLIKE),
    )
    return pills[LIKE], pills[DISLIKE]
