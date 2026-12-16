#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/16 09:21:34.561040
Revised: 2026/12/14 19:14:22.320628

Shared helpers for the stats overview page and its drill-down detail pages.
"""

import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from i18n import tr
from views.load_failure import failure_with_retry
from views.ui import handle_401, loading_row

_log = logging.getLogger(__name__)


def format_watch_time(minutes: int, _=lambda s: s) -> str:
    years, rem = divmod(minutes, 60 * 24 * 365)
    months, rem = divmod(rem, 60 * 24 * 30)
    days, rem = divmod(rem, 60 * 24)
    hours, mins = divmod(rem, 60)
    units = [(years, _("y")), (months, _("mo")), (days, _("d")), (hours, _("h")), (mins, _("m"))]
    parts = [f"{value}{suffix}" for value, suffix in units if value]
    if not parts:
        parts = [f"0{_('m')}"]
    return " ".join(parts[:3])


def shown_rank(rank: int, total_users: int) -> int:
    """The rank to show: the server counts confirmed users only, so an unconfirmed viewer can be one place past
    the last ("#101 of 100"); it is shown as the last place."""
    return min(rank, total_users) if total_users > 0 else rank


def standing_phrase(rank: int, total_users: int, _=lambda s: s) -> str:
    """'top X%' for the upper half, 'bottom X%' for the lower half — 'top 100%'
    (dead last) doesn't read as intuitively bad as 'bottom X%' does. One user (or none) has no ranking to state."""
    if total_users <= 1:
        return ""
    rank = shown_rank(rank, total_users)
    if rank * 2 <= total_users:
        pct = round(rank / total_users * 100, 1)
        return _("top {pct}%").format(pct=pct)
    pct = round((total_users - rank + 1) / total_users * 100, 1)
    return _("bottom {pct}%").format(pct=pct)


def stats_content_column() -> ft.Column:
    """Scrollable root Column used by every stats detail view — extracted so
    the scroll/expand/spacing trio is defined once and not repeated verbatim
    across every caller."""
    return ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)


def stats_failure_row(page: ft.Page, content: ft.Column, load: Callable[[], None]) -> ft.Column:
    """The failed-load line of a detail page: "Try again" shows the loading row and runs `load` on a worker."""

    def retry() -> None:
        content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    return failure_with_retry(page, tr(page)("Could not load stats"), retry)


# Size reason: over the limits until BACKLOG B60 splits it.
def stat_card(value: str, label: str, icon: str, color: str) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            [
                ft.Icon(icon, color=color, size=28),
                ft.Text(value, size=22, weight=ft.FontWeight.BOLD),
                ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=12,
        padding=16,
        expand=True,
    )


# Size reason: over the limits until BACKLOG B60 splits it.
def nav_link_row(
    icon: str,
    title: str,
    subtitle: str,
    color: str,
    on_click: Callable[[ft.ControlEvent], None],
) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(icon, color=color, size=24),
                ft.Column(
                    [
                        ft.Text(title, weight=ft.FontWeight.W_500),
                        ft.Text(subtitle, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=0,
                    expand=True,
                ),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            spacing=12,
        ),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=12,
        padding=14,
        ink=True,
        on_click=on_click,
    )


def _paint(page: ft.Page, content: ft.Column, render_fn: Callable[[dict | None], None], *, s: dict | None) -> None:
    """Clears the column and fills it with `s`. A render that fails is logged once and
    the column shows the failed-load line (``render_fn(None)``) instead of a half page."""
    content.controls.clear()
    try:
        render_fn(s)
    except Exception:
        _log.error("could not show stats", exc_info=True)
        content.controls.clear()
        render_fn(None)
    page.update()


# Size reason: over the limits until BACKLOG B60 splits it.
def load_stats(
    page: ft.Page,
    api: ApiClient,
    content: ft.Column,
    render_fn: Callable[[dict | None], None],
) -> None:
    """Shared cache-then-refresh loader used by the stats overview and detail pages."""
    cached = api.cache_get("stats")
    if cached is not None:
        _paint(page, content, render_fn, s=cached)  # paint the last-known stats instantly, then refresh below
    try:
        s = api.stats(utc_offset=api.client_utc_offset())
    except ApiError as err:
        if handle_401(page, api, err):
            return
        log_api_failure(_log, "could not load stats")
        s = None
    except Exception:
        log_api_failure(_log, "could not load stats")
        s = None
    if s is None and cached is not None:
        return  # keep showing the stale-but-valid stats rather than an error
    if not api.cache_set_changed("stats", s) and cached is not None:
        return  # unchanged data keeps the cards already on screen
    _paint(page, content, render_fn, s=s)
