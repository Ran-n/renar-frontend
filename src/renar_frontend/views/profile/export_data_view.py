#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/21 00:00:00.000000
Revised: 2026/07/21 09:51:29.434680

Export your personal data (GDPR Art. 20 — the right to data portability).
Available to every account regardless of premium status: premium only
affects how quickly a queued job is picked up (see the backend's
users/export_queue.py), never whether the export exists at all.
"""

import logging
import time
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError
from branding import primary_button
from i18n import tr
from views.ui import handle_401, make_notifier, run_action

_log = logging.getLogger(__name__)


def export_data_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    notify = make_notifier(page)

    status_text = ft.Text("", size=14, text_align=ft.TextAlign.CENTER)
    progress = ft.ProgressRing(width=20, height=20, visible=False)
    request_btn = primary_button(ft.Icons.DOWNLOAD_OUTLINED, _("Request export"))
    download_btn = primary_button(ft.Icons.SAVE_ALT, _("Download"))
    download_btn.visible = False
    # A Service control, not a visual one — it self-registers with the page
    # at construction time (see Service.init()); adding it to page.overlay
    # would make the client try to render it as a widget and fail with
    # "Unknown control: FilePicker".
    picker = ft.FilePicker()

    def set_status(msg: str, error: bool = False) -> None:
        status_text.value = msg
        status_text.color = ft.Colors.ERROR if error else ft.Colors.ON_SURFACE_VARIANT
        page.update()

    def poll_status():
        while view in page.views:
            try:
                st = api.export_status()
            except ApiError as err:
                if handle_401(page, api, err):
                    return
                set_status(err.detail, error=True)
                _reset_buttons()
                return
            except Exception:
                _log.warning("export status poll failed — retrying", exc_info=True)
                time.sleep(3)
                continue

            state = st.get("state")
            if state == "queued":
                set_status(_("Queued…"))
            elif state == "processing":
                set_status(_("Preparing your export…"))
            elif state == "ready":
                progress.visible = False
                request_btn.disabled = False
                download_btn.visible = True
                set_status(_("Your export is ready."))
                return
            elif state == "failed":
                progress.visible = False
                request_btn.disabled = False
                set_status(_("Export failed: {error}").format(error=st.get("error") or ""), error=True)
                return
            else:  # never_requested
                progress.visible = False
                request_btn.disabled = False
                page.update()
                return
            page.update()
            time.sleep(2)

    def _reset_buttons() -> None:
        progress.visible = False
        request_btn.disabled = False
        page.update()

    def request_export(e):
        request_btn.disabled = True
        download_btn.visible = False
        progress.visible = True
        set_status(_("Requesting…"))
        run_action(
            page,
            api,
            api.request_export,
            on_error=lambda msg: (set_status(msg, error=True), _reset_buttons()),
            unreachable_msg=_("Cannot reach server"),
            on_success=poll_status,
        )

    request_btn.on_click = request_export

    def _finish_download() -> None:
        download_btn.disabled = False
        page.update()

    async def _save_to_disk(filename: str, content: bytes) -> None:
        path = await picker.save_file(file_name=filename, src_bytes=content)
        if not (page.web or page.platform.is_mobile()) and path:
            try:
                Path(path).write_bytes(content)
            except OSError:
                notify(_("Could not save the file"), error=True)
        _finish_download()

    def download_export(e):
        download_btn.disabled = True
        page.update()

        def work():
            try:
                filename, content = api.download_export()
            except ApiError as err:
                if handle_401(page, api, err):
                    return
                notify(err.detail, error=True)
                _finish_download()
                return
            except Exception:
                _log.warning("export download failed", exc_info=True)
                notify(_("Cannot reach server"), error=True)
                _finish_download()
                return
            page.run_task(_save_to_disk, filename, content)

        page.run_thread(work)

    download_btn.on_click = download_export

    def load():
        try:
            st = api.export_status()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            set_status(err.detail, error=True)
            return
        except Exception:
            _log.warning("export status load failed", exc_info=True)
            set_status(_("Cannot reach server"), error=True)
            return

        state = st.get("state")
        if state in ("queued", "processing"):
            request_btn.disabled = True
            progress.visible = True
            page.update()
            poll_status()
        elif state == "ready":
            download_btn.visible = True
            set_status(_("Your export is ready."))
        elif state == "failed":
            set_status(_("Export failed: {error}").format(error=st.get("error") or ""), error=True)
        page.update()

    body = ft.Column(
        [
            ft.Container(height=8),
            ft.Icon(ft.Icons.DOWNLOAD_OUTLINED, size=56, color=ft.Colors.PRIMARY),
            ft.Text(_("Export your data"), size=22, weight=ft.FontWeight.BOLD),
            ft.Text(
                _(
                    "Download everything Renar stores about your account: profile\n"
                    "settings, your library (ratings, notes, favorites, watch\n"
                    "history), comments, and your followers/following. Available to\n"
                    "every account — premium only affects how quickly a request is\n"
                    "picked up, never whether you can export at all."
                ),
                text_align=ft.TextAlign.CENTER,
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            ft.Container(height=8),
            request_btn,
            download_btn,
            progress,
            status_text,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=10,
    )

    view = ft.View(
        route="/export-data",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/profile")),
            title=ft.Text(_("Export your data")),
        ),
        controls=[body],
        padding=16,
    )
    page.run_thread(load)
    return view
