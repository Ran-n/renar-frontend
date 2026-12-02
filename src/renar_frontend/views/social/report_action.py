#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:29:06.116896
Revised: 2026/11/30 03:36:24.400604

Reporting to the moderators, shared by everything reportable (comments,
reviews, profiles): one menu entry and one toggle, so the three behave the
same. The report is a toggle: choosing it again takes the report back.
"""
# File-size reason: functions over the clean-code limits (`toggle_report` (7 params)) until the split planned in
# BACKLOG.md B61 lands.

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from api_client import ApiClient
from views.ui import run_action


@dataclass(frozen=True)
class ReportCalls:
    """What reporting one kind of thing needs: its two API calls and the
    (already translated) snackbar text shown once it is reported."""

    report: Callable[[int], None]
    unreport: Callable[[int], None]
    reported_message: str


def report_menu_item(_: Callable[[str], str], target: dict, on_click: Callable) -> ft.PopupMenuItem:
    """The overflow-menu entry: "Report" with an outlined flag, or
    "Unreport" with a filled one when the viewer already reported `target`."""
    reported = target.get("reported_by_me", False)
    return ft.PopupMenuItem(
        content=ft.Text(_("Unreport") if reported else _("Report")),
        icon=ft.Icons.FLAG if reported else ft.Icons.FLAG_OUTLINED,
        on_click=on_click,
    )


def toggle_report(
    page: ft.Page,
    api: ApiClient,
    notify: Callable[..., None],
    _: Callable[[str], str],
    calls: ReportCalls,
    target: dict,
    on_changed: Callable[[], None],
) -> None:
    """Report `target` (a comment, review or user dict with an `id`), or
    take the report back when it is already reported. On success flips
    `target["reported_by_me"]`, says so and calls `on_changed` (the caller's
    repaint). On failure shows the error and leaves the state alone."""
    reported = target.get("reported_by_me", False)

    def on_done():
        target["reported_by_me"] = not reported
        notify(_("Report removed") if reported else calls.reported_message)
        on_changed()

    run_action(
        page,
        api,
        lambda: (calls.unreport if reported else calls.report)(target["id"]),
        on_error=lambda msg: notify(msg, error=True),
        unreachable_msg=_("Cannot reach server"),
        on_success=on_done,
    )
