#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.378626
Revised: 2026/07/08 18:07:37.396620

Import your TV Time GDPR export (zip) into Xoutaim.
"""

import logging
import time
from pathlib import Path

import flet as ft

from api_client import ApiClient
from branding import primary_button
from i18n import tr
from views.ui import run_action

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

_log = logging.getLogger(__name__)


# Server-side stage names (English); compared against api responses, then
# translated for display via the table below.
STAGES = ["Matching shows", "Importing episode history", "Matching movies"]


def import_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    stage_text = ft.Text("", size=14)
    overall_label = ft.Text(_("Overall progress"), size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    overall_bar = ft.ProgressBar(value=0, visible=False)
    stage_bar = ft.ProgressBar(value=0, visible=False)
    detail_text = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    result_column = ft.Column(spacing=6)
    pick_btn = primary_button(ft.Icons.UPLOAD_FILE, _("Choose TV Time zip"))

    def set_stage(msg: str, error: bool = False):
        stage_text.value = msg
        stage_text.color = ft.Colors.ERROR if error else None
        page.update()

    def poll_status():
        while view in page.views:
            try:
                st = api.import_tvtime_status()
            except Exception:
                _log.warning("import status poll failed — retrying", exc_info=True)
                time.sleep(3)
                continue
            stage = st.get("stage") or ""
            total = st.get("total") or 0
            done = st.get("done") or 0
            finished = st.get("finished")

            stage_text.value = _(stage) if stage else ""
            overall_label.visible = not finished
            overall_bar.visible = not finished
            stage_bar.visible = not finished
            stage_bar.value = (done / total) if total else 0
            detail_text.value = f"{done}/{total}" if total else ""

            if stage in STAGES:
                idx = STAGES.index(stage)
                fraction = (done / total) if total else 0
                overall_bar.value = (idx + fraction) / len(STAGES)
            elif finished and not st.get("error"):
                overall_bar.value = 1
            else:
                overall_bar.value = 0

            page.update()
            if finished:
                overall_label.visible = False
                overall_bar.visible = False
                stage_bar.visible = False
                if st.get("error"):
                    set_stage(_("Import failed: {error}").format(error=st["error"]), error=True)
                else:
                    s = st.get("summary") or {}
                    result_column.controls = [
                        ft.Text(_("Import complete ✓"), size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY),
                        ft.Text("• " + _("{n} shows").format(n=s.get("shows", 0))),
                        ft.Text("• " + _("{n} watched episodes").format(n=s.get("episodes", 0))),
                        ft.Text("• " + _("{n} movies").format(n=s.get("movies", 0))),
                        ft.Text("• " + _("{n} updated with new data").format(n=s.get("updated", 0))),
                        ft.Text("• " + _("{n} already in your library").format(n=s.get("skipped", 0))),
                    ]
                    if s.get("unmatched"):
                        result_column.controls.append(
                            ft.Text(
                                _("Could not match: {titles}").format(titles=", ".join(s["unmatched"])),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            )
                        )
                    result_column.controls.append(
                        ft.IconButton(
                            ft.Icons.VIDEO_LIBRARY,
                            tooltip=_("Go to library"),
                            on_click=lambda e: page.navigate("/library"),
                        )
                    )
                    stage_text.value = ""
                pick_btn.disabled = False
                page.update()
                return
            time.sleep(2)

    def start_import(raw: bytes, name: str):
        pick_btn.disabled = True
        result_column.controls = []
        set_stage(_("Uploading…"))

        def on_upload_error(msg: str):
            set_stage(msg, error=True)
            pick_btn.disabled = False
            page.update()

        run_action(
            page,
            api,
            lambda: api.import_tvtime(raw, name),
            on_error=on_upload_error,
            unreachable_msg=_("Cannot reach server"),
            on_success=poll_status,
        )

    def on_upload(e: ft.FilePickerUploadEvent):
        if e.error:
            set_stage(_("Upload failed: {error}").format(error=e.error), error=True)
            return
        if e.progress == 1:
            path = UPLOAD_DIR / e.file_name
            try:
                start_import(path.read_bytes(), e.file_name)
            finally:
                try:
                    path.unlink()
                except OSError:
                    _log.warning("could not delete uploaded temp file %s", path, exc_info=True)

    picker = ft.FilePicker(on_upload=on_upload)

    async def pick_zip(e):
        files = await picker.pick_files(allow_multiple=False, allowed_extensions=["zip"])
        if not files:
            return
        f = files[0]
        if f.path:  # desktop
            try:
                start_import(Path(f.path).read_bytes(), f.name)
            except OSError:
                set_stage(_("Could not read that file"), error=True)
        else:  # web upload
            set_stage(_("Uploading…"))
            try:
                await picker.upload([ft.FilePickerUploadFile(upload_url=page.get_upload_url(f.name, 600), name=f.name)])
            except Exception as exc:
                set_stage(_("Upload error: {error}").format(error=exc), error=True)

    pick_btn.on_click = pick_zip

    body = ft.Column(
        [
            ft.Container(height=8),
            ft.Icon(ft.Icons.MOVE_TO_INBOX, size=56, color=ft.Colors.PRIMARY),
            ft.Text(_("Migrate from TV Time"), size=22, weight=ft.FontWeight.BOLD),
            ft.Text(
                _(
                    "Upload the GDPR export zip you downloaded from TV Time.\n"
                    "Your shows, full episode history, movies, favorites and\n"
                    "ratings will be matched and added to your library.\n"
                    "Already-saved titles are skipped, so re-running is safe."
                ),
                text_align=ft.TextAlign.CENTER,
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            ft.Container(height=8),
            pick_btn,
            ft.Container(height=8),
            ft.Container(
                width=360,
                content=ft.Column(
                    [
                        overall_label,
                        overall_bar,
                        ft.Container(height=10),
                        stage_text,
                        stage_bar,
                        detail_text,
                    ],
                    spacing=4,
                ),
            ),
            result_column,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    view = ft.View(
        route="/import-tvtime",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/profile")),
            title=ft.Text(_("Import")),
        ),
        controls=[body],
        padding=16,
    )
    return view
