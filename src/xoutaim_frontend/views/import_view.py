"""Import your TV Time GDPR export (zip) into Xoutaim."""
import time
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def import_view(page: ft.Page, api: ApiClient) -> ft.View:
    stage_text = ft.Text("", size=14)
    progress_bar = ft.ProgressBar(value=0, visible=False)
    detail_text = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    result_column = ft.Column(spacing=6)
    pick_btn = ft.FilledButton("Choose TV Time zip…", icon=ft.Icons.UPLOAD_FILE)

    def set_stage(msg: str, error: bool = False):
        stage_text.value = msg
        stage_text.color = ft.Colors.RED_400 if error else None
        page.update()

    def poll_status():
        while True:
            try:
                st = api.import_tvtime_status()
            except Exception:
                time.sleep(3)
                continue
            stage_text.value = st.get("stage") or ""
            total = st.get("total") or 0
            done = st.get("done") or 0
            progress_bar.visible = total > 0 and not st.get("finished")
            progress_bar.value = (done / total) if total else None
            detail_text.value = f"{done}/{total}" if total else ""
            page.update()
            if st.get("finished"):
                progress_bar.visible = False
                if st.get("error"):
                    set_stage(f"Import failed: {st['error']}", error=True)
                else:
                    s = st.get("summary") or {}
                    result_column.controls = [
                        ft.Text("Import complete ✓", size=18,
                                weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY),
                        ft.Text(f"• {s.get('shows', 0)} shows"),
                        ft.Text(f"• {s.get('episodes', 0)} watched episodes"),
                        ft.Text(f"• {s.get('movies', 0)} movies"),
                        ft.Text(f"• {s.get('skipped', 0)} already in your library"),
                    ]
                    if s.get("unmatched"):
                        result_column.controls.append(
                            ft.Text("Could not match: " + ", ".join(s["unmatched"]),
                                    size=12, color=ft.Colors.ON_SURFACE_VARIANT))
                    result_column.controls.append(
                        ft.FilledTonalButton("Go to library",
                                             icon=ft.Icons.VIDEO_LIBRARY,
                                             on_click=lambda e: page.go("/library")))
                    stage_text.value = ""
                pick_btn.disabled = False
                page.update()
                return
            time.sleep(2)

    def start_import(raw: bytes, name: str):
        pick_btn.disabled = True
        result_column.controls = []
        set_stage("Uploading…")
        try:
            api.import_tvtime(raw, name)
        except ApiError as err:
            set_stage(err.detail, error=True)
            pick_btn.disabled = False
            page.update()
            return
        page.run_thread(poll_status)

    def on_upload(e: ft.FilePickerUploadEvent):
        if e.error:
            set_stage(f"Upload failed: {e.error}", error=True)
            return
        if e.progress == 1:
            path = UPLOAD_DIR / e.file_name
            try:
                start_import(path.read_bytes(), e.file_name)
            finally:
                try:
                    path.unlink()
                except OSError:
                    pass

    def on_pick(e: ft.FilePickerResultEvent):
        if not e.files:
            return
        f = e.files[0]
        if f.path:  # desktop
            try:
                start_import(Path(f.path).read_bytes(), f.name)
            except OSError:
                set_stage("Could not read that file", error=True)
        else:  # web upload
            set_stage("Uploading…")
            try:
                picker.upload([ft.FilePickerUploadFile(
                    f.name, upload_url=page.get_upload_url(f.name, 600))])
            except Exception as exc:
                set_stage(f"Upload error: {exc}", error=True)

    picker = ft.FilePicker(on_result=on_pick, on_upload=on_upload)
    page.overlay.append(picker)
    pick_btn.on_click = lambda e: picker.pick_files(
        allow_multiple=False, allowed_extensions=["zip"])

    body = ft.Column(
        [
            ft.Container(height=8),
            ft.Icon(ft.Icons.MOVE_TO_INBOX, size=56, color=ft.Colors.PRIMARY),
            ft.Text("Migrate from TV Time", size=22, weight=ft.FontWeight.BOLD),
            ft.Text(
                "Upload the GDPR export zip you downloaded from TV Time.\n"
                "Your shows, full episode history, movies, favorites and\n"
                "ratings will be matched and added to your library.\n"
                "Already-saved titles are skipped, so re-running is safe.",
                text_align=ft.TextAlign.CENTER, size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            ft.Container(height=8),
            pick_btn,
            ft.Container(height=8),
            stage_text,
            progress_bar,
            detail_text,
            result_column,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    return ft.View(
        route="/import-tvtime",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK,
                                  on_click=lambda e: page.go("/profile")),
            title=ft.Text("Import"),
        ),
        controls=[body],
        padding=16,
    )
