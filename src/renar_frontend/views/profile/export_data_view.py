#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 00:00:00.000000
Revised: 2026/12/14 18:10:58.225100

Export your personal data (GDPR Art. 20 — the right to data portability).
Available to every account regardless of premium status: premium only
affects how quickly a queued job is picked up (see the backend's
users/export_queue.py), never whether the export exists at all.
"""

import asyncio
import logging
import time
from pathlib import Path

import flet as ft
import httpx

from api_client import ApiClient, ApiError, log_api_failure
from branding import primary_button
from branding.text_colors import text_error
from branding.themes import themed_view
from i18n import tr
from i18n.server_text import server_text
from views.ui import (
    POLL_FAILURE_LIMIT,
    POLL_RETRY_S,
    api_error_message,
    back_button,
    handle_401,
    loading_row,
    make_notifier,
    run_action,
)

_log = logging.getLogger(__name__)


def _update_page(page: ft.Page) -> bool:
    """page.update() from a worker thread: False (and a log line) when the session closed first."""
    try:
        page.update()
        return True
    except RuntimeError:
        _log.info("export status poll stopped: session closed mid-update")
        return False


_CONTENT_WIDTH = 340

# What a Renar export actually contains — the same four categories/icons
# import_view.py's KIND_ICONS["renar"] uses for the mirror-image restore
# flow, so the two screens read as one vocabulary instead of each inventing
# its own icon per data type.
_CATEGORIES = [
    (ft.Icons.TUNE, "Profile settings"),
    (ft.Icons.VIDEO_LIBRARY_OUTLINED, "Library"),
    (ft.Icons.CHAT_BUBBLE_OUTLINE, "Comments"),
    (ft.Icons.PEOPLE_OUTLINE, "Followers"),
]

# Per-state (icon, accent color) for the status banner.
_STATE_STYLE = {
    "queued": (ft.Icons.SCHEDULE, ft.Colors.PRIMARY),
    "processing": (ft.Icons.SYNC, ft.Colors.PRIMARY),
    "ready": (ft.Icons.CHECK_CIRCLE, ft.Colors.PRIMARY),
    "failed": (ft.Icons.ERROR_OUTLINE, ft.Colors.ERROR),
}


def _failed_text(error: str | None, _) -> str:
    """The failed-export line. The server's reason is shown in the user's language when the app has words for it,
    else the generic reason; the server's own text goes to the debug log."""
    _log.debug("export failed, server text: %s", error)
    shown = server_text(error, _) if error else None
    return _("Export failed: {error}").format(error=shown or _("Something went wrong"))


def _category_chip(icon, label: str) -> ft.Container:
    """An outlined pill, not a filled block — the chips sit on bare page
    background so they read as a light manifest of what's included, not a
    second slab of the same tonal gray the status banner already uses."""
    return ft.Container(
        padding=ft.Padding(left=10, right=14, top=7, bottom=7),
        border_radius=20,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        content=ft.Row(
            [
                ft.Icon(icon, size=15, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(label, size=12, weight=ft.FontWeight.W_500),
            ],
            spacing=6,
            tight=True,
        ),
    )


# Size reason: over the limits until BACKLOG B37 splits it.
def export_data_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    notify = make_notifier(page)

    status_icon = ft.Icon(ft.Icons.SCHEDULE, size=18, color=ft.Colors.PRIMARY)
    status_text = ft.Text("", size=13, weight=ft.FontWeight.W_600)
    status_bar = ft.ProgressBar(value=None, visible=False, height=3, border_radius=2)
    # The row shown once we actually know the export's state — kept as a
    # standalone control so the initial loading placeholder below can swap
    # it back in once `load()`'s first `export_status()` call resolves.
    status_row = ft.Row(
        [
            status_icon,
            ft.Column([status_text, status_bar], spacing=6, expand=True),
        ],
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    # A left accent stripe (not a same-shape twin of the outlined chips above)
    # so this reads as a live status banner, not another static info card.
    # Visible from the start with the shared loading placeholder so the page
    # doesn't sit blank while the initial `export_status()` round trip is in
    # flight — `load()` swaps `content` back to `status_row` once it resolves.
    status_card = ft.Container(
        width=_CONTENT_WIDTH,
        visible=True,
        bgcolor=ft.Colors.with_opacity(0.08, ft.Colors.OUTLINE),
        border=ft.Border.only(left=ft.BorderSide(3, ft.Colors.OUTLINE)),
        border_radius=ft.BorderRadius(top_left=0, bottom_left=0, top_right=10, bottom_right=10),
        padding=ft.Padding(left=12, right=14, top=10, bottom=10),
        content=loading_row(page),
    )

    # One primary CTA that swaps icon/tooltip/action with the export's state,
    # instead of stacking a second same-colored icon-only button next to it —
    # every other screen in the app (login, save-profile, import…) only ever
    # shows one primary_button at a time, and two of them side by side is
    # what actually made this page read wrong: identical amber blocks with
    # no way to tell them apart. Requesting a fresh export once one is
    # already ready is still possible, just demoted to the small text link
    # below (retry_link) rather than a second slab the same size/color as
    # the main action.
    action_btn = primary_button(ft.Icons.DOWNLOAD_OUTLINED, _("Request export"))
    retry_link = ft.TextButton(_("Request a new export"), visible=False)
    # A Service control, not a visual one — it self-registers with the page
    # at construction time (see Service.init()); adding it to page.overlay
    # would make the client try to render it as a widget and fail with
    # "Unknown control: FilePicker".
    picker = ft.FilePicker()

    def set_status(msg: str, state: str = "processing") -> bool:
        """Shows the status; False when the page is gone, so the poll loop stops."""
        icon, color = _STATE_STYLE.get(state, (ft.Icons.SCHEDULE, ft.Colors.PRIMARY))
        status_icon.icon = icon
        status_icon.color = color
        status_card.bgcolor = ft.Colors.with_opacity(0.08, color)
        status_card.border = ft.Border.only(left=ft.BorderSide(3, color))
        status_card.content = status_row
        status_text.value = msg
        status_text.color = text_error() if state == "failed" else ft.Colors.ON_SURFACE
        status_bar.visible = state in ("queued", "processing")
        status_card.visible = True
        return _update_page(page)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def _set_action(icon, tooltip: str, on_click, disabled: bool = False) -> None:
        action_btn.icon = icon
        action_btn.tooltip = tooltip
        action_btn.on_click = on_click
        action_btn.disabled = disabled

    def give_up(err: Exception) -> None:
        """Status polling stopped for good: show why, and let the user ask again."""
        set_status(api_error_message(err, _), state="failed")
        _reset_buttons()

    # Size reason: over the limits until BACKLOG B37 splits it.
    def poll_status():  # noqa: C901, PLR0911, PLR0912, PLR0915 until BACKLOG B37 splits it
        # Only hidden once a fresh build is actually confirmed under way —
        # not pre-emptively in request_export(), which would hide it even
        # when the request itself gets rejected (e.g. the cooldown 429 below)
        # and the old ready export is still there, retry link and all.
        retry_link.visible = False
        failures = 0
        while view in page.views:
            try:
                st = api.export_status()
            except ApiError as err:
                if handle_401(page, api, err):
                    return
                give_up(err)
                return
            except httpx.TransportError as err:
                failures += 1
                if failures > POLL_FAILURE_LIMIT:
                    give_up(err)
                    return
                log_api_failure(_log, "export status poll failed (%d of %d)", failures, POLL_FAILURE_LIMIT)
                set_status(_("Connection lost, retrying…"), state="processing")
                time.sleep(POLL_RETRY_S)
                continue
            except Exception as err:
                give_up(err)  # a bug: logged with its traceback by api_error_message
                return
            failures = 0

            state = st.get("state")
            if state == "queued":
                shown = set_status(_("Queued…"), state="queued")
            elif state == "processing":
                shown = set_status(_("Preparing your export…"), state="processing")
            elif state == "ready":
                _set_action(ft.Icons.SAVE_ALT, _("Download"), download_export)
                retry_link.visible = True
                retry_link.disabled = False
                set_status(_("Your export is ready."), state="ready")
                return
            elif state == "failed":
                _set_action(ft.Icons.DOWNLOAD_OUTLINED, _("Retry export"), request_export)
                set_status(_failed_text(st.get("error"), _), state="failed")
                return
            else:  # never_requested
                _set_action(ft.Icons.DOWNLOAD_OUTLINED, _("Request export"), request_export)
                status_card.visible = False
                _update_page(page)
                return
            if not shown:
                return
            time.sleep(2)

    def _reset_buttons() -> None:
        action_btn.disabled = False
        retry_link.disabled = False
        page.update()

    # True from a tap on either request button until the server has answered it: a second tap in that window is
    # ignored, not sent as a second request.
    requesting = {"on": False}

    def _send_request() -> None:
        try:
            api.request_export()
        except BaseException:
            requesting["on"] = False  # a 401 gives no callback: release here
            raise

    def _request_failed(msg: str) -> None:
        requesting["on"] = False
        set_status(msg, state="failed")
        _reset_buttons()

    def _request_accepted() -> None:
        requesting["on"] = False
        poll_status()

    def request_export(e):
        if requesting["on"]:
            return
        requesting["on"] = True
        action_btn.disabled = True
        retry_link.disabled = True
        set_status(_("Requesting…"), state="queued")
        run_action(
            page,
            api,
            _send_request,
            # Retry link's visibility is left untouched here on purpose — a
            # rejection (e.g. the cooldown 429) means the old ready export,
            # and the link to request a new one, are both still exactly
            # where they were; only poll_status's success path hides it,
            # once a fresh build is actually confirmed under way.
            on_error=_request_failed,
            unreachable_msg=_("Cannot reach server"),
            on_success=_request_accepted,
        )

    action_btn.on_click = request_export
    retry_link.on_click = request_export

    # True from a tap on Download until its file is saved or the download failed: a second tap in that window would
    # start a second download and a second save dialog.
    downloading = {"on": False}

    def _finish_download() -> None:
        downloading["on"] = False
        action_btn.disabled = False
        page.update()

    async def _save_to_disk(filename: str, content: bytes) -> None:
        # the Download button is re-enabled in `finally`: a picker or disk
        # failure must not leave it stuck disabled
        try:
            path = await picker.save_file(file_name=filename, src_bytes=content)
            if path and not (page.web or page.platform.is_mobile()):
                await asyncio.to_thread(Path(path).write_bytes, content)
        except OSError:
            _log.warning("could not write the export to %s", filename, exc_info=True)
            notify(_("Could not save the file"), error=True)
        except Exception as err:
            notify(api_error_message(err, _), error=True)
        finally:
            _finish_download()

    def download_export(e):
        if downloading["on"]:
            return
        downloading["on"] = True
        action_btn.disabled = True
        page.update()

        def work():
            try:
                filename, content = api.download_export()
            except ApiError as err:
                if not handle_401(page, api, err):  # a 401 has sent the reader to log in
                    notify(api_error_message(err, _), error=True)
                _finish_download()
                return
            except Exception as err:
                notify(api_error_message(err, _), error=True)
                _finish_download()
                return
            page.run_task(_save_to_disk, filename, content)

        page.run_thread(work)

    def load():
        try:
            st = api.export_status()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            set_status(api_error_message(err, _), state="failed")
            return
        except Exception as err:
            set_status(api_error_message(err, _), state="failed")
            return

        state = st.get("state")
        if state in ("queued", "processing"):
            action_btn.disabled = True
            if not set_status(_("Queued…") if state == "queued" else _("Preparing your export…"), state=state):
                return  # the page is gone: nothing to poll for
            poll_status()
        elif state == "ready":
            _set_action(ft.Icons.SAVE_ALT, _("Download"), download_export)
            retry_link.visible = True
            retry_link.disabled = False
            set_status(_("Your export is ready."), state="ready")
        elif state == "failed":
            _set_action(ft.Icons.DOWNLOAD_OUTLINED, _("Retry export"), request_export)
            set_status(_failed_text(st.get("error"), _), state="failed")
        else:  # never_requested: nothing to report
            status_card.visible = False
        _update_page(page)

    body = ft.Column(
        [
            ft.Container(height=12),
            ft.Container(
                width=72,
                height=72,
                border_radius=36,
                bgcolor=ft.Colors.with_opacity(0.15, ft.Colors.PRIMARY),
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(ft.Icons.DOWNLOAD_OUTLINED, size=36, color=ft.Colors.PRIMARY),
            ),
            ft.Text(_("Export your data"), size=22, weight=ft.FontWeight.BOLD),
            ft.Container(
                width=_CONTENT_WIDTH,
                content=ft.Text(
                    _("A full copy of everything Renar knows about your account, ready to download."),
                    text_align=ft.TextAlign.CENTER,
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            ),
            ft.Container(height=10),
            ft.Row(
                [_category_chip(icon, _(label)) for icon, label in _CATEGORIES],
                wrap=True,
                spacing=8,
                run_spacing=8,
                alignment=ft.MainAxisAlignment.CENTER,
                width=_CONTENT_WIDTH,
            ),
            ft.Container(height=4),
            ft.Text(
                _(
                    "Available to every account. A fresh export can be requested every 7 days "
                    "(1 day for premium). Premium never changes whether you can export, only how "
                    "often and how quickly."
                ),
                text_align=ft.TextAlign.CENTER,
                size=11,
                color=ft.Colors.ON_SURFACE_VARIANT,
                italic=True,
                width=_CONTENT_WIDTH,
            ),
            ft.Container(height=18),
            action_btn,
            retry_link,
            ft.Container(height=4),
            status_card,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=10,
    )

    view = themed_view(
        page,
        route="/export-data",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Export your data")),
        ),
        controls=[body],
        padding=16,
    )
    page.run_thread(load)
    return view
