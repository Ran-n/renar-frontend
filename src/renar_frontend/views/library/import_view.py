#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.378626
Revised: 2026/07/21 09:51:27.765643

Import your TV Time GDPR export (zip) into Renar.
"""

import logging
import time
from pathlib import Path

import flet as ft

from api_client import ApiClient
from branding import primary_button
from i18n import tr
from views.ui import UPLOAD_DIR, run_action

_log = logging.getLogger(__name__)


# Server-side stage names (English); compared against api responses, then
# translated for display via the table below.
STAGES = [
    "Matching shows",
    "Importing episode history",
    "Matching movies",
    "Importing comments",
    "Importing rewatches",
]

# One icon per stage, for the progress stepper — kept as a fixed row per
# stage (rather than one shared label that gets overwritten) so a stage that
# finishes quickly still leaves a visible trace instead of never having been
# seen at all.
STAGE_ICONS = {
    "Matching shows": ft.Icons.VIDEO_LIBRARY_OUTLINED,
    "Importing episode history": ft.Icons.HISTORY,
    "Matching movies": ft.Icons.MOVIE_OUTLINED,
    "Importing comments": ft.Icons.CHAT_BUBBLE_OUTLINE,
    "Importing rewatches": ft.Icons.REPLAY,
}

# What routers/imports.py actually reads out of the export, grouped by kind,
# and — for what it leaves out — grouped by *why*, since the reason is what
# actually answers "will my X show up": a roadmap gap reads very differently
# from "can't be done" or "we don't want that in your library". Kept here
# (not fetched from the server) since it describes the importer's fixed
# behavior, not anything account-specific.
IMPORTED_GROUPS = [
    (
        "Library",
        ft.Icons.VIDEO_LIBRARY_OUTLINED,
        [
            "Shows you tracked, and whether each is a favorite",
            "Follow/archived status (mapped to watching / dropped)",
            'Your "watch later" list',
            "Show ratings",
        ],
    ),
    (
        "Watch history",
        ft.Icons.HISTORY,
        [
            "Full per-episode watch history",
            "Movies you watched or want to watch",
            "Rewatch counts, per episode",
        ],
    ),
    (
        "Comments",
        ft.Icons.CHAT_BUBBLE_OUTLINE,
        [
            "Your show and episode comments (including replies to your own comments)",
            "Your movie comments (including replies to your own comments)",
        ],
    ),
]

# (group title, icon, [(item, reason-or-None)]) — a reason is only shown
# when it says something the group title doesn't already cover.
NOT_IMPORTED_GROUPS = [
    (
        "No matching feature in Renar yet",
        ft.Icons.CONSTRUCTION,
        [
            ("Custom poster/fanart picks", None),
            ("Friends and followers", None),
            ("Badges", None),
        ],
    ),
    (
        "Planned for a future release",
        ft.Icons.MAP_OUTLINED,
        [
            ("Your TV Time lists", "Renar doesn't have custom lists yet — this is on the roadmap"),
            (
                "Which streaming service you watched on",
                "Renar doesn't track a watched-on source yet — this is on the roadmap",
            ),
        ],
    ),
    (
        "Can't be reconstructed from your export",
        ft.Icons.LINK_OFF,
        [
            (
                "Replies to other people's comments",
                "The export only contains your own comments, so a reply's original parent usually isn't "
                "available to link to",
            ),
            (
                "Per-episode emotion reactions and star votes",
                "TV Time's export only records that you voted, not what you voted — the same vote shows up "
                "with a different id in different files, and none of them carry the actual star value, so "
                "there's nothing to import",
            ),
        ],
    ),
    (
        "Not imported by design",
        ft.Icons.SHIELD_OUTLINED,
        [
            (
                "Account, device, session and login data",
                "Not watch history, and not something we import from someone else's export",
            ),
            (
                "Comment likes/dislikes",
                "TV Time only exports likes you gave, not who liked your comments, and Renar's likes are real "
                "per-user reactions — importing a one-sided, unattributed count would misrepresent it",
            ),
        ],
    ),
]


def _recap_row(icon, label: str, value: int) -> ft.Container:
    """One line of the result recap: the same stage a user watched run during
    the import, now showing what it actually produced — so finishing the
    import doesn't erase the sense of "here's what each step did" the way a
    bare stat grid would.
    """
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=10),
        content=ft.Row(
            [
                ft.Container(
                    content=ft.Icon(icon, size=17, color=ft.Colors.PRIMARY),
                    width=32,
                    height=32,
                    border_radius=16,
                    bgcolor=ft.Colors.with_opacity(0.15, ft.Colors.PRIMARY),
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(label, size=13, expand=True),
                ft.Text(f"{value:,}", size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def import_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    upload_status_text = ft.Text("", size=14)
    overall_label = ft.Text(_("Overall progress"), size=12, color=ft.Colors.ON_SURFACE_VARIANT, visible=False)
    overall_bar = ft.ProgressBar(value=0, visible=False)
    result_column = ft.Column(spacing=12)
    pick_btn = primary_button(ft.Icons.UPLOAD_FILE, _("Choose TV Time zip"))

    # One persistent row per stage (icon + label + its own mini progress bar)
    # instead of a single label/bar pair that gets overwritten — a stage that
    # finishes in a couple of seconds (e.g. matching movies, once the TMDB
    # calls are cache-warm) still leaves a visible completed row rather than
    # never having been seen at all.
    stage_rows: list[dict] = []
    stage_list = ft.Column(spacing=2, visible=False)
    for stage_name in STAGES:
        icon_ctrl = ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=18, color=ft.Colors.ON_SURFACE_VARIANT)
        label_ctrl = ft.Text(_(stage_name), size=13, color=ft.Colors.ON_SURFACE_VARIANT)
        bar_ctrl = ft.ProgressBar(value=0, visible=False, height=3)
        detail_ctrl = ft.Text("", size=11, color=ft.Colors.ON_SURFACE_VARIANT)
        stage_rows.append({
            "name": stage_name,
            "icon": icon_ctrl,
            "label": label_ctrl,
            "bar": bar_ctrl,
            "detail": detail_ctrl,
        })
        stage_list.controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=5, horizontal=8),
                content=ft.Row(
                    [icon_ctrl, ft.Column([label_ctrl, bar_ctrl, detail_ctrl], spacing=2, expand=True)],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
        )

    def reset_stages():
        for s in stage_rows:
            s["icon"].name = ft.Icons.RADIO_BUTTON_UNCHECKED
            s["icon"].color = ft.Colors.ON_SURFACE_VARIANT
            s["label"].color = ft.Colors.ON_SURFACE_VARIANT
            s["label"].weight = None
            s["bar"].visible = False
            s["detail"].value = ""

    def set_stage(msg: str, error: bool = False):
        upload_status_text.value = msg
        upload_status_text.color = ft.Colors.ERROR if error else None
        page.update()

    def build_result(s: dict, width: float) -> list:
        # result_column's other children (recap_card, error/unmatched boxes)
        # are plain Containers with no explicit width, so the column stretches
        # them to fill its own width automatically — but a Column made only of
        # this header's two short children shrinks to fit them instead, then
        # sits at the column's left edge. Wrapping it in a center-aligned Row
        # (which does stretch to the full column width) centers it as a block
        # instead of just centering its own undersized bounding box.
        header = ft.Row(
            [
                ft.Column(
                    [
                        ft.Container(
                            content=ft.Icon(ft.Icons.CHECK, size=26, color=ft.Colors.ON_PRIMARY),
                            width=44,
                            height=44,
                            border_radius=22,
                            bgcolor=ft.Colors.PRIMARY,
                            alignment=ft.Alignment.CENTER,
                        ),
                        ft.Text(_("Import complete"), size=20, weight=ft.FontWeight.BOLD),
                    ],
                    spacing=10,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        )

        recap_rows = [
            (ft.Icons.VIDEO_LIBRARY_OUTLINED, _("Shows matched"), s.get("shows", 0)),
            (ft.Icons.PLAY_CIRCLE_OUTLINE, _("Episodes recorded"), s.get("episodes", 0)),
            (ft.Icons.MOVIE_OUTLINED, _("Movies matched"), s.get("movies", 0)),
            (ft.Icons.CHAT_BUBBLE_OUTLINE, _("Comments imported"), s.get("comments", 0)),
            (ft.Icons.REPLAY, _("Rewatches recorded"), s.get("rewatches", 0)),
        ]
        recap_children: list = []
        for i, (icon, label, value) in enumerate(recap_rows):
            if i:
                recap_children.append(ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT))
            recap_children.append(_recap_row(icon, label, value))

        recap_card = ft.Container(
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=ft.Padding.symmetric(horizontal=14, vertical=2),
            content=ft.Column(recap_children, spacing=0),
        )

        controls = [header, ft.Container(height=20), recap_card]

        extra_bits = [
            _("{n} updated with new data").format(n=s["updated"]) if s.get("updated") else None,
            _("{n} already in your library").format(n=s["skipped"]) if s.get("skipped") else None,
        ]
        extra_bits = [b for b in extra_bits if b]
        if extra_bits:
            controls.append(
                ft.Text(
                    " · ".join(extra_bits),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                )
            )

        if s.get("errors"):
            controls.append(
                ft.Container(
                    bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.ERROR),
                    border_radius=8,
                    padding=10,
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.ERROR_OUTLINE, size=16, color=ft.Colors.ERROR),
                            ft.Text(
                                _("{n} failed due to a server error — try re-running the import").format(n=s["errors"]),
                                size=12,
                                color=ft.Colors.ERROR,
                                expand=True,
                            ),
                        ],
                        spacing=8,
                    ),
                )
            )

        if s.get("unmatched"):
            controls.append(
                ft.Container(
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=8,
                    padding=10,
                    content=ft.Column(
                        [
                            ft.Text(
                                _("Couldn't match ({n})").format(n=len(s["unmatched"])),
                                size=13,
                                weight=ft.FontWeight.W_600,
                            ),
                            ft.Text(
                                _(
                                    "These may not be on TMDB yet, or the title didn't match closely enough. "
                                    "Try re-running the import later."
                                ),
                                size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                            ft.Row(
                                [ft.Chip(label=ft.Text(t, size=11)) for t in s["unmatched"]],
                                wrap=True,
                                spacing=4,
                                run_spacing=4,
                            ),
                        ],
                        spacing=6,
                    ),
                )
            )

        controls.append(ft.Container(height=24))
        controls.append(
            primary_button(
                ft.Icons.VIDEO_LIBRARY, _("Go to library"), on_click=lambda e: page.navigate("/library"), width=width
            )
        )
        return controls

    def poll_status():
        def safe_update() -> bool:
            # `view in page.views` is checked once per loop iteration, but
            # api.import_tvtime_status() below it can block for a while — if
            # the window/tab closes (or the user navigates away) mid-call,
            # the session is torn down before this thread gets back to
            # page.update(), which then raises instead of silently no-oping.
            # Nothing is left to render to at that point, so treat it as
            # "stop polling" rather than an unhandled background-thread error.
            try:
                page.update()
                return True
            except RuntimeError:
                _log.info("import status poll stopped: session closed mid-update")
                return False

        upload_status_text.value = ""
        overall_label.visible = True
        overall_bar.visible = True
        stage_list.visible = True
        if not safe_update():
            return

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
            idx_current = STAGES.index(stage) if stage in STAGES else -1

            for i, s in enumerate(stage_rows):
                if finished or i < idx_current:
                    s["icon"].name = ft.Icons.CHECK_CIRCLE
                    s["icon"].color = ft.Colors.PRIMARY
                    s["label"].color = ft.Colors.ON_SURFACE
                    s["label"].weight = None
                    s["bar"].visible = False
                    s["detail"].value = ""
                elif i == idx_current:
                    s["icon"].name = STAGE_ICONS[s["name"]]
                    s["icon"].color = ft.Colors.PRIMARY
                    s["label"].color = ft.Colors.ON_SURFACE
                    s["label"].weight = ft.FontWeight.BOLD
                    s["bar"].visible = True
                    s["bar"].value = (done / total) if total else None
                    s["detail"].value = f"{done}/{total}" if total else ""
                else:
                    s["icon"].name = ft.Icons.RADIO_BUTTON_UNCHECKED
                    s["icon"].color = ft.Colors.ON_SURFACE_VARIANT
                    s["label"].color = ft.Colors.ON_SURFACE_VARIANT
                    s["label"].weight = None
                    s["bar"].visible = False
                    s["detail"].value = ""

            if idx_current >= 0:
                fraction = (done / total) if total else 0
                overall_bar.value = (idx_current + fraction) / len(STAGES)
            elif finished and not st.get("error"):
                overall_bar.value = 1
            else:
                overall_bar.value = 0

            if not safe_update():
                return
            if finished:
                overall_label.visible = False
                overall_bar.visible = False
                stage_list.visible = False
                if st.get("error"):
                    set_stage(_("Import failed: {error}").format(error=st["error"]), error=True)
                    result_column.controls = []
                    pick_btn.disabled = False
                else:
                    # Fill the actual device width (minus the view's own 16px
                    # padding on each side) instead of a fixed 360 — on any
                    # phone wider than ~390 logical px that constant left a
                    # dead gap on the right and made the whole screen read as
                    # off-center. Capped so it doesn't stretch unreasonably
                    # wide on a tablet/desktop window. Passed into build_result
                    # too, so the "Go to library" button matches the same
                    # width as the recap/unmatched panels above it instead of
                    # defaulting to its own fixed 320px.
                    content_width = max(320, min(560, (page.width or 392) - 32))
                    result_column.controls = build_result(st.get("summary") or {}, content_width)
                    body.controls = [ft.Container(width=content_width, content=result_column)]
                safe_update()
                return
            time.sleep(2)

    def start_import(raw: bytes, name: str):
        pick_btn.disabled = True
        result_column.controls = []
        reset_stages()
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

    def show_coverage_dialog(e):
        n_imported = sum(len(items) for _title, _icon, items in IMPORTED_GROUPS)
        n_not_imported = sum(len(items) for _title, _icon, items in NOT_IMPORTED_GROUPS)

        def group_header(title: str, icon: str, color: str) -> ft.Row:
            return ft.Row(
                [
                    ft.Icon(icon, size=16, color=color),
                    ft.Text(_(title), size=12, weight=ft.FontWeight.BOLD, color=color),
                ],
                spacing=6,
            )

        imported_col = ft.Column(spacing=14, scroll=ft.ScrollMode.AUTO)
        for title, icon, items in IMPORTED_GROUPS:
            imported_col.controls.append(
                ft.Column(
                    [
                        group_header(title, icon, ft.Colors.ON_SURFACE_VARIANT),
                        *[
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.CHECK_CIRCLE, size=15, color=ft.Colors.PRIMARY),
                                    ft.Text(_(item), size=13, expand=True),
                                ],
                                spacing=8,
                                vertical_alignment=ft.CrossAxisAlignment.START,
                            )
                            for item in items
                        ],
                    ],
                    spacing=6,
                )
            )

        not_imported_col = ft.Column(spacing=16, scroll=ft.ScrollMode.AUTO)
        for title, icon, items in NOT_IMPORTED_GROUPS:
            item_rows = []
            for label, reason in items:
                texts = [ft.Text(_(label), size=13)]
                if reason:
                    texts.append(ft.Text(_(reason), size=11, color=ft.Colors.ON_SURFACE_VARIANT))
                item_rows.append(
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.REMOVE, size=15, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Column(texts, spacing=0, expand=True),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                    )
                )
            not_imported_col.controls.append(
                ft.Column([group_header(title, icon, ft.Colors.TERTIARY), *item_rows], spacing=6)
            )

        tab_body = ft.Container(content=imported_col, expand=True, padding=ft.Padding.only(top=12))

        def on_tab_change(e: ft.ControlEvent):
            tab_body.content = imported_col if e.control.selected_index == 0 else not_imported_col
            page.update()

        tabs = ft.Tabs(
            length=2,
            selected_index=0,
            on_change=on_tab_change,
            content=ft.TabBar(
                tabs=[
                    ft.Tab(label=_("Imported ({n})").format(n=n_imported)),
                    ft.Tab(label=_("Not imported ({n})").format(n=n_not_imported)),
                ]
            ),
        )

        dialog = ft.AlertDialog(
            title=ft.Text(_("What gets imported?")),
            content=ft.Column([tabs, tab_body], tight=True, width=420, height=440),
            actions=[ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.pop_dialog())],
        )
        page.show_dialog(dialog)

    upload_controls = [
        ft.Container(height=8),
        ft.Icon(ft.Icons.MOVE_TO_INBOX, size=56, color=ft.Colors.PRIMARY),
        ft.Text(_("Migrate from TV Time"), size=22, weight=ft.FontWeight.BOLD),
        ft.Text(
            _(
                "Upload the GDPR export zip you downloaded from TV Time.\n"
                "Your shows, full episode history, movies, favorites,\n"
                "ratings, comments and rewatches will be matched and\n"
                "added to your library. Already-saved titles are skipped, so re-running is safe."
            ),
            text_align=ft.TextAlign.CENTER,
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
        ft.TextButton(
            _("What gets imported?"),
            icon=ft.Icons.INFO_OUTLINE,
            on_click=show_coverage_dialog,
        ),
        ft.Container(height=8),
        pick_btn,
        upload_status_text,
        ft.Container(height=8),
        ft.Container(
            width=360,
            content=ft.Column(
                [
                    overall_label,
                    overall_bar,
                    ft.Container(height=10),
                    stage_list,
                ],
                spacing=4,
            ),
        ),
    ]

    body = ft.Column(
        list(upload_controls),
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
