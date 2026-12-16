#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/09/17 10:04:59.517635
Revised: 2026/12/14 19:14:23.144156

Stats detail: full ranking / leaderboard standing.

Backed by /stats/ranking?metric=..., generalized on the backend to support
more than total watch time — /stats/ranking/metrics tells us which
leaderboards exist, and the tab strip below only appears once there's more
than one to switch between.
"""

import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding import locked_premium_icon
from branding.themes import accents, themed_view
from i18n import tr
from views.load_failure import failure_with_retry
from views.stats.stats_shared import format_watch_time, shown_rank, standing_phrase, stats_content_column
from views.ui import back_button, handle_401, loading_row

_log = logging.getLogger(__name__)

# the metric tab last picked, kept per account across runs (like Library's filters)
_METRIC_KEY = "renar.ranking.metric"


def _metric_key(user_id: int | None) -> str:
    return f"{_METRIC_KEY}.{user_id}" if user_id is not None else _METRIC_KEY


async def save_ranking_metric(api: ApiClient, metric: str) -> None:
    try:
        await ft.SharedPreferences().set(_metric_key(api.user_id), metric)
    except Exception:
        # the tab still works this session; it just won't be remembered
        _log.warning("could not save the ranking metric", exc_info=True)


async def load_ranking_metric(api: ApiClient) -> str | None:
    try:
        return await ft.SharedPreferences().get(_metric_key(api.user_id)) or None
    except Exception:
        _log.warning("could not read the saved ranking metric — using the default", exc_info=True)
        return None


def _metric_tabs(metrics: list[dict], selected: str, on_pick: Callable[[str], None], *, _) -> ft.Tabs:
    """The strip of metric tabs; `on_pick` gets the key of the tab tapped."""
    keys = [m["key"] for m in metrics]
    return ft.Tabs(
        length=len(keys),
        selected_index=keys.index(selected),
        on_change=lambda e: on_pick(keys[e.control.selected_index]),
        content=ft.TabBar(tabs=[ft.Tab(label=_(m["label"])) for m in metrics]),
    )


def _format_value(value: int, unit: str, _) -> str:
    if unit == "minutes":
        return format_watch_time(value, _)
    return str(value)


# Size reason: over the limits until BACKLOG B60 splits it.
def ranking_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B60 splits it
    _ = tr(page)
    content = stats_content_column()

    def render_locked():
        content.controls.clear()
        content.controls.append(
            ft.Container(
                content=ft.Row(
                    [
                        locked_premium_icon(size=28),
                        ft.Column(
                            [
                                ft.Text(_("Rankings are a premium feature"), weight=ft.FontWeight.W_500),
                                ft.Text(
                                    _("Tap to see what premium unlocks"), size=12, color=ft.Colors.ON_SURFACE_VARIANT
                                ),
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
                padding=16,
                ink=True,
                on_click=lambda e: page.navigate("/premium"),
            )
        )
        page.update()

    def render_ranking(metrics: list[dict], metric: str, r: dict):
        known.update(metrics=metrics, metric=metric)  # what a failed load after this keeps on screen
        content.controls.clear()
        acc = accents(page)

        if len(metrics) > 1:
            content.controls.append(_metric_tabs(metrics, metric, select_metric, _=_))

        standing = standing_phrase(r["rank"], r["total_users"], _)
        content.controls.append(
            ft.Container(
                content=ft.Column(
                    [
                        *([ft.Text(_(r["label"]), size=13, weight=ft.FontWeight.W_600)] if len(metrics) <= 1 else []),
                        ft.Text(f"#{shown_rank(r['rank'], r['total_users'])}", size=48, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            _("of {total} · {standing}").format(total=r["total_users"], standing=standing)
                            if standing
                            else _("of {total}").format(total=r["total_users"]),
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Container(height=8),
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.EMOJI_EVENTS, size=16, color=acc["yellow"]),
                                ft.Text(_format_value(r["value"], r["unit"], _), size=18, weight=ft.FontWeight.W_600),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=6,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                ),
                bgcolor=ft.Colors.PRIMARY_CONTAINER,
                border_radius=16,
                padding=24,
                alignment=ft.Alignment.CENTER,
            )
        )
        page.update()

    latest = {"token": None}  # latest tab wins
    known: dict = {}  # the metrics and the metric of the last answer that painted

    def select_metric(metric: str) -> None:
        page.run_task(save_ranking_metric, api, metric)
        page.run_thread(load, metric)

    def show_failure(metric: str | None, message: str) -> None:
        """The error line with a retry of `metric`; the metric tabs stay (from the last answer that painted) so the
        user can pick another metric."""
        content.controls.clear()
        metrics = known.get("metrics") or []
        if len(metrics) > 1:
            keys = [m["key"] for m in metrics]
            selected = metric if metric in keys else known["metric"]
            content.controls.append(_metric_tabs(metrics, selected, select_metric, _=_))
        content.controls.append(failure_with_retry(page, message, lambda: page.run_thread(load, metric)))
        page.update()

    async def load_saved_metric() -> None:
        page.run_thread(load, await load_ranking_metric(api))

    def load(metric: str | None = None):  # noqa: PLR0911 until BACKLOG B60 splits it
        token = latest["token"] = object()
        content.controls.clear()
        content.controls.append(loading_row(page))
        page.update()
        try:
            r = api.stats_ranking(metric)  # bundles the metrics list too - one request covers both
        except ApiError as err:
            if err.status_code == 403:
                if latest["token"] is token:  # a superseded tab must not paint over the newer one
                    render_locked()
                return
            if handle_401(page, api, err):
                return
            log_api_failure(_log, "could not load ranking data for metric %r", metric)
            if latest["token"] is not token:
                return
            show_failure(metric, _("Could not load ranking"))
            return
        except Exception:
            log_api_failure(_log, "could not load ranking data for metric %r", metric)
            if latest["token"] is not token:
                return
            show_failure(metric, _("Could not load ranking"))
            return

        if latest["token"] is not token:
            return  # a newer tab superseded this one
        render_ranking(r["metrics"], r["metric"], r)

    view = themed_view(
        page,
        route="/stats/ranking",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/stats"),
            title=ft.Text(_("Ranking")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_task(load_saved_metric)
    return view
