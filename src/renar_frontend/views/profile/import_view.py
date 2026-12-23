#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/27 00:00:00.000000
Revised: 2026/12/23 13:25:47.389568

One upload button for every import origin Renar understands (a Renar
export, a TV Time GDPR export, and whatever gets added later) — the backend
auto-detects which one a file is by its contents (routers/imports.py) and
reports back which `kind` it ran, which is all this view needs to pick the
right stage list/icons/result recap below. Adding a new origin here is one
entry in KIND_STAGES/KIND_ICONS/KIND_RECAP (and, for its own visual mark,
KIND_MARK — an unrecognized kind still gets a generic icon, so the picker
never breaks for a source added only on the backend so far), not a new view.

Before the file dialog, the user first taps which source they're importing
from (GET /import/sources) — the tap travels back as `claimed_kind` on the
upload, and the backend cross-checks it against what the file's contents
actually detect as. This puts the responsibility of "which one is this" on
the user (clearer errors than a silent guess) while the existing detection
system still has final say: a mismatch is rejected, never silently trusted
or silently overridden.

assets/tvtime_logo.png: TV Time's own app icon mark, rasterized from
https://commons.wikimedia.org/wiki/File:Logo_TV_Time.svg (CC BY-SA 4.0,
uploader "Vegetapple"). Used here under nominative fair use — identifying a
compatible import source, the same way apps show a "Sign in with Google"
mark — not to imply endorsement by TV Time. Kept local to this view rather
than in the shared branding/ package, which is Renar's own identity only.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B37, lands.

import base64
import logging
import time
from collections.abc import Callable
from functools import cache
from pathlib import Path

import flet as ft
import httpx

from api_client import ApiClient, ApiError, log_api_failure
from branding import logo, primary_button
from branding.text_colors import text_error
from branding.themes import themed_view
from i18n import get_lang, tr
from i18n.server_text import server_text
from views.file_intake import FileIntake
from views.ui import (
    POLL_FAILURE_LIMIT,
    POLL_RETRY_S,
    UPLOAD_DIR,
    api_error_message,
    back_button,
    handle_401,
    loading_row,
    run_action,
    tag_pill,
)

_log = logging.getLogger(__name__)


def _failed_text(error: str | None, _) -> str:
    """The failed-import line. The server's reason is shown in the user's language when the app has words for it,
    else the generic reason; the server's own text goes to the debug log."""
    _log.debug("import failed, server text: %s", error)
    shown = server_text(error, _) if error else None
    return _("Import failed: {error}").format(error=shown or _("Something went wrong"))


def wrapping_up(status: dict) -> bool:
    """An import that has ended but still reads `finished: false`: GET /import/status says so until the
    server frees the account's import slot, a moment later. Its screen keeps what it shows and polls on;
    redrawing it would drop every stage back to not started. "Done" and "Failed" are the stages
    renar-backend's importers end on (not labels: neither is in KIND_STAGES, neither is shown)."""
    return not status.get("finished") and status.get("stage") in {"Done", "Failed"}


_ASSETS = Path(__file__).resolve().parent.parent.parent / "assets"


@cache  # read once: the views are built on the UI loop
def _tvtime_logo_b64() -> str | None:
    try:
        return base64.b64encode((_ASSETS / "tvtime_logo.png").read_bytes()).decode()
    except OSError:
        _log.warning("tvtime_logo.png missing from assets", exc_info=True)
        return None


_TVTIME_LOGO_B64 = _tvtime_logo_b64()

KIND_STAGES = {
    "renar": [
        "Restoring profile settings",
        "Importing library",
        "Importing lists",
        "Importing reviews",
        "Importing comments",
        "Restoring follows",
        "Restoring pictures",
    ],
    "tvtime": [
        "Matching shows",
        "Importing episode history",
        "Matching movies",
        "Importing comments",
        "Importing rewatches",
    ],
}

KIND_ICONS = {
    "renar": {
        "Restoring profile settings": ft.Icons.TUNE,
        "Importing library": ft.Icons.VIDEO_LIBRARY_OUTLINED,
        "Importing lists": ft.Icons.FORMAT_LIST_BULLETED,
        "Importing reviews": ft.Icons.RATE_REVIEW_OUTLINED,
        "Importing comments": ft.Icons.CHAT_BUBBLE_OUTLINE,
        "Restoring follows": ft.Icons.PEOPLE_OUTLINE,
        "Restoring pictures": ft.Icons.IMAGE_OUTLINED,
    },
    "tvtime": {
        "Matching shows": ft.Icons.VIDEO_LIBRARY_OUTLINED,
        "Importing episode history": ft.Icons.HISTORY,
        "Matching movies": ft.Icons.MOVIE_OUTLINED,
        "Importing comments": ft.Icons.CHAT_BUBBLE_OUTLINE,
        "Importing rewatches": ft.Icons.REPLAY,
    },
}

# (icon, recap label, summary field) per kind — data-driven so a new origin
# only needs an entry here, not a new recap-building function.
KIND_RECAP = {
    "renar": [
        (ft.Icons.VIDEO_LIBRARY_OUTLINED, "Library entries added", "library_entries"),
        (ft.Icons.PLAY_CIRCLE_OUTLINE, "Episodes recorded", "episodes"),
        (ft.Icons.FORMAT_LIST_BULLETED, "Lists restored", "lists"),
        (ft.Icons.RATE_REVIEW_OUTLINED, "Reviews restored", "reviews"),
        (ft.Icons.CHAT_BUBBLE_OUTLINE, "Comments imported", "comments"),
        (ft.Icons.PEOPLE_OUTLINE, "Follows restored", "follows"),
        (ft.Icons.PERSON_OFF_OUTLINED, "Blocks restored", "blocks"),
        (ft.Icons.IMAGE_OUTLINED, "Pictures restored", "pictures"),
    ],
    "tvtime": [
        (ft.Icons.VIDEO_LIBRARY_OUTLINED, "Shows matched", "shows"),
        (ft.Icons.PLAY_CIRCLE_OUTLINE, "Episodes recorded", "episodes"),
        (ft.Icons.MOVIE_OUTLINED, "Movies matched", "movies"),
        (ft.Icons.CHAT_BUBBLE_OUTLINE, "Comments imported", "comments"),
        (ft.Icons.REPLAY, "Rewatches recorded", "rewatches"),
    ],
}

# (translated-format extra-bits label, summary field) shown as a small line
# under the recap card, per kind.
KIND_EXTRA_BITS = {
    "renar": [
        ("{n} entries already in your library", "1 entry already in your library", "library_updated"),
        ("{n} follows already in place", "1 follow already in place", "follows_skipped"),
        ("{n} comments couldn't be reattached", "1 comment couldn't be reattached", "comments_skipped"),
        ("{n} reviews couldn't be restored", "1 review couldn't be restored", "reviews_skipped"),
        ("{n} pictures couldn't be restored", "1 picture couldn't be restored", "pictures_skipped"),
    ],
    "tvtime": [
        ("{n} updated with new data", "1 updated with new data", "updated"),
        ("{n} already in your library", None, "skipped"),
    ],
}


def _extra_bit_text(row: tuple[str, str | None, str], summary: dict, translate) -> str:
    """The translated extra-bit line of a KIND_EXTRA_BITS row: the singular wording at exactly one, when it has one."""
    plural, singular, field = row
    n = summary[field]
    if n == 1 and singular is not None:
        return translate(singular)
    return translate(plural).format(n=n)


# Every source's mark sits in the same _MARK_SLOT-sized box so the cards
# line up, but real brand artwork renders bigger than the slot and bleeds
# outward from it (see _source_card) — the generic icon badge (no real
# asset to show off) stays at the plain slot size.
_MARK_SLOT = 56
_RENAR_MARK_SIZE = 84
_TVTIME_MARK_SIZE = 68
_KIND_MARK_SIZE = {"renar": _RENAR_MARK_SIZE, "tvtime": _TVTIME_MARK_SIZE}


def _icon_mark(icon: str) -> ft.Container:
    """A Material icon inside a tinted circular badge, matching the visual
    weight of Renar's real logo image below — a bare icon floating next to
    a full-color PNG logo reads as an afterthought; this makes every
    non-Renar source (which has no real brand asset available to embed —
    see _source_mark) look like a deliberate, equally finished mark."""
    return ft.Container(
        width=_MARK_SLOT,
        height=_MARK_SLOT,
        border_radius=_MARK_SLOT // 2,
        bgcolor=ft.Colors.with_opacity(0.15, ft.Colors.PRIMARY),
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(icon, size=_MARK_SLOT * 0.55, color=ft.Colors.PRIMARY),
    )


def _source_mark(kind: str, page: ft.Page) -> ft.Control:
    """Renar and TV Time both get their real app icon mark; anything else
    gets a tinted Material-icon badge instead of a fabricated brand logo
    Renar has no asset for — a plain icon + the name (from GET
    /import/sources) is enough for the picker to do its job. An unrecognized
    kind (a backend-only-so-far addition) still renders something sensible
    instead of erroring the whole picker.
    """
    if kind == "renar":
        mark = logo(_RENAR_MARK_SIZE, page)
        if isinstance(mark, ft.Image):
            mark.fit = ft.BoxFit.CONTAIN
        return mark
    if kind == "tvtime" and _TVTIME_LOGO_B64:
        return ft.Image(
            src=_TVTIME_LOGO_B64,
            width=_TVTIME_MARK_SIZE,
            height=_TVTIME_MARK_SIZE,
            fit=ft.BoxFit.COVER,
            border_radius=12,
        )
    if kind == "tvtime":
        return _icon_mark(ft.Icons.LIVE_TV)
    return _icon_mark(ft.Icons.UPLOAD_FILE)


# Size reason: over the limits until BACKLOG B37 splits it.
def _source_card(mark: ft.Control, label: str, selected: bool, on_click, mark_size: int = _MARK_SLOT) -> ft.Container:
    bleed = (mark_size - _MARK_SLOT) / 2
    mark_slot = ft.Stack(
        [
            ft.Container(
                content=mark,
                top=-bleed,
                left=-bleed,
                right=-bleed,
                bottom=-bleed,
            )
        ],
        width=_MARK_SLOT,
        height=_MARK_SLOT,
        clip_behavior=ft.ClipBehavior.NONE,
    )
    return ft.Container(
        width=104,
        padding=ft.Padding(left=12, right=12, top=20, bottom=18),
        border_radius=24,
        bgcolor=ft.Colors.PRIMARY_CONTAINER if selected else ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border=ft.Border.all(2, ft.Colors.PRIMARY) if selected else None,
        ink=True,
        on_click=on_click,
        content=ft.Column(
            [
                mark_slot,
                ft.Text(
                    label,
                    size=12,
                    text_align=ft.TextAlign.CENTER,
                    weight=ft.FontWeight.BOLD if selected else None,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=16,
        ),
    )


# between every three digits, as each language writes it (a no-break space
# in Esperanto, so the number never wraps)
_THOUSANDS = {"en": ",", "gl": ".", "pt": ".", "es": ".", "eo": "\u00a0"}


def _grouped(value: int, lang: str) -> str:
    return f"{value:,}".replace(",", _THOUSANDS.get(lang, ","))


def _recap_row(icon, label: str, value: str) -> ft.Container:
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
                ft.Text(value, size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


# A 413 (the upload is over the limit: the server's own check, or a proxy's, which sends no detail) and a 503 with
# no detail (a proxy's page) are the import's refusals: they are shown in the import's own words.
_UPLOAD_REFUSALS = {
    413: "That file is too large to import.",
    503: "The import could not be started. Please try again shortly.",
}


def _in_import_words(send: Callable[[], dict]) -> dict:
    """What `send` answers, with the refusals of _UPLOAD_REFUSALS said in the import's words."""
    try:
        return send()
    except ApiError as err:
        if err.status_code == 413 or (err.status_code == 503 and not err.detail):
            raise ApiError(err.status_code, _UPLOAD_REFUSALS[err.status_code]) from err
        raise


# Size reason: over the limits until BACKLOG B37 splits it.
def import_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    upload_status_text = ft.Text("", size=14)
    overall_label = ft.Text(_("Overall progress"), size=12, color=ft.Colors.ON_SURFACE_VARIANT, visible=False)
    overall_bar = ft.ProgressBar(value=0, visible=False)
    result_column = ft.Column(spacing=12)
    _PICK_TOOLTIP_IDLE = _("Choose a source above first")
    _PICK_TOOLTIP_READY = _("Choose export file")
    pick_btn = primary_button(ft.Icons.UPLOAD_FILE, _PICK_TOOLTIP_IDLE)
    pick_btn.disabled = True
    stage_list = ft.Column(spacing=2, visible=False)

    # The source picker: one card per GET /import/sources entry, tap to pick.
    # `chosen` is mutable so nested closures (select_source, start_import)
    # can read/write the current pick without a `nonlocal` per function.
    chosen: dict[str, str | None] = {"kind": None}
    # Starts holding the shared loading placeholder so the fieldset doesn't
    # render as an empty bordered box while `load()`'s `import_sources()`
    # call is in flight — `rebuild_source_cards()` replaces it with the
    # actual source cards once that resolves.
    sources_row = ft.Row([loading_row(page)], spacing=10, wrap=True, alignment=ft.MainAxisAlignment.CENTER)
    # A bordered "fieldset" card with the label as a pill overlapping its top
    # edge, instead of a plain caption floating above the logo row — a bare
    # line of text sitting on its own above unrelated-looking cards read as
    # disconnected filler rather than a label for what's below it.
    sources_field = ft.Container(
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        border_radius=16,
        padding=ft.Padding(left=14, right=14, top=22, bottom=14),
        content=sources_row,
    )
    sources_label_pill = ft.Container(
        bgcolor=ft.Colors.SURFACE,
        padding=ft.Padding.symmetric(horizontal=10, vertical=2),
        content=ft.Text(_("Source"), size=12, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT),
    )
    sources_section = ft.Stack(
        [
            sources_field,
            ft.Container(content=sources_label_pill, top=-11, left=0, right=0, alignment=ft.Alignment.TOP_CENTER),
        ],
        clip_behavior=ft.ClipBehavior.NONE,  # Stack clips to its bounds by default, which cropped the
        # pill label sitting at top=-11 half outside sources_field's own top edge.
    )

    # Populated once the kind is known (from the POST /import response, or
    # from an in-progress/finished status found on load) — a stage's row
    # list depends on which importer matched, so it can't be built upfront.
    stage_rows: list[dict] = []

    def build_stages(kind: str) -> None:
        stage_rows.clear()
        stage_list.controls.clear()
        icons = KIND_ICONS.get(kind, {})
        for stage_name in KIND_STAGES.get(kind, []):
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
        for s in stage_rows:
            s["_icon_name"] = icons.get(s["name"], ft.Icons.SYNC)

    def set_stage(msg: str, error: bool = False):
        upload_status_text.value = msg
        upload_status_text.color = text_error() if error else None
        page.update()

    # Size reason: over the limits until BACKLOG B37 splits it.
    def build_result(kind: str, s: dict, width: float) -> list:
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

        recap_children: list = []
        for i, (icon, label, field) in enumerate(KIND_RECAP.get(kind, [])):
            if i:
                recap_children.append(ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT))
            recap_children.append(_recap_row(icon, _(label), _grouped(s.get(field, 0), get_lang(page))))

        recap_card = ft.Container(
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=ft.Padding.symmetric(horizontal=14, vertical=2),
            content=ft.Column(recap_children, spacing=0),
        )

        controls = [header, ft.Container(height=20), recap_card]

        extra_bits = [_extra_bit_text(row, s, _) for row in KIND_EXTRA_BITS.get(kind, []) if s.get(row[2])]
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
                                _("{n} failed due to a server error, try re-running the import").format(n=s["errors"]),
                                size=12,
                                color=text_error(),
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
                                    "These may not be in the catalog yet, or the title didn't match closely enough. "
                                    "Try re-running the import later."
                                ),
                                text_align=ft.TextAlign.JUSTIFY,
                                size=11,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                            ft.Row(
                                [tag_pill(t, size=11) for t in s["unmatched"]],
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

    def give_up_polling(message: str) -> None:
        """Status polling gave up: say why and let the user pick a file again."""
        set_stage(message, error=True)
        pick_btn.disabled = chosen["kind"] is None
        sources_section.visible = True
        page.update()

    # Size reason: over the limits until BACKLOG B37 splits it.
    def poll_status():  # noqa: C901, PLR0911, PLR0912, PLR0914, PLR0915 until BACKLOG B37 splits it
        def safe_update() -> bool:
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

        kind_seen: str | None = None
        failures = 0
        while view in page.views:
            try:
                st = api.import_status()
            except ApiError as err:
                if handle_401(page, api, err):
                    return
                give_up_polling(api_error_message(err, _))  # the server answered: retrying won't change it
                return
            except httpx.TransportError as err:
                failures += 1
                if failures > POLL_FAILURE_LIMIT:
                    give_up_polling(api_error_message(err, _))
                    return
                log_api_failure(_log, "import status poll failed (%d of %d)", failures, POLL_FAILURE_LIMIT)
                set_stage(_("Connection lost, retrying…"))
                time.sleep(POLL_RETRY_S)
                continue
            except Exception as err:
                give_up_polling(api_error_message(err, _))  # a bug: logged with its traceback there
                return
            failures = 0

            kind = st.get("kind")
            if kind and kind != kind_seen:
                kind_seen = kind
                build_stages(kind)
                if not safe_update():
                    return
            if wrapping_up(st):
                _log.debug("import ended, waiting for the server to release it")
                time.sleep(1)
                continue

            stages = KIND_STAGES.get(kind_seen, [])
            stage = st.get("stage") or ""
            total = st.get("total") or 0
            done = st.get("done") or 0
            finished = st.get("finished")
            idx_current = stages.index(stage) if stage in stages else -1

            for i, s in enumerate(stage_rows):
                if finished or i < idx_current:
                    s["icon"].icon = ft.Icons.CHECK_CIRCLE
                    s["icon"].color = ft.Colors.PRIMARY
                    s["label"].color = ft.Colors.ON_SURFACE
                    s["label"].weight = None
                    s["bar"].visible = False
                    s["detail"].value = ""
                elif i == idx_current:
                    s["icon"].icon = s["_icon_name"]
                    s["icon"].color = ft.Colors.PRIMARY
                    s["label"].color = ft.Colors.ON_SURFACE
                    s["label"].weight = ft.FontWeight.BOLD
                    s["bar"].visible = True
                    s["bar"].value = (done / total) if total else None
                    s["detail"].value = f"{done}/{total}" if total else ""
                else:
                    s["icon"].icon = ft.Icons.RADIO_BUTTON_UNCHECKED
                    s["icon"].color = ft.Colors.ON_SURFACE_VARIANT
                    s["label"].color = ft.Colors.ON_SURFACE_VARIANT
                    s["label"].weight = None
                    s["bar"].visible = False
                    s["detail"].value = ""

            if idx_current >= 0 and stages:
                fraction = (done / total) if total else 0
                overall_bar.value = (idx_current + fraction) / len(stages)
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
                    set_stage(_failed_text(st.get("error"), _), error=True)
                    result_column.controls = []
                    pick_btn.disabled = chosen["kind"] is None
                    sources_section.visible = True
                else:
                    content_width = max(320, min(560, (page.width or 392) - 32))
                    result_column.controls = build_result(kind_seen, st.get("summary") or {}, content_width)
                    body.controls = [ft.Container(width=content_width, content=result_column)]
                safe_update()
                return
            time.sleep(1)

    loaded_sources: list[dict] = []

    def rebuild_source_cards():
        sources_row.controls.clear()
        for s in loaded_sources:
            kind, label = s["kind"], s["label"]
            sources_row.controls.append(
                _source_card(
                    _source_mark(kind, page),
                    label,
                    chosen["kind"] == kind,
                    on_click=lambda e, k=kind: select_source(k),
                    mark_size=_KIND_MARK_SIZE.get(kind, _MARK_SLOT),
                )
            )

    def select_source(kind: str):
        chosen["kind"] = kind
        rebuild_source_cards()
        pick_btn.disabled = False
        pick_btn.tooltip = _PICK_TOOLTIP_READY
        page.update()

    def start_import(raw: bytes, name: str):
        pick_btn.disabled = True
        sources_section.visible = False
        result_column.controls = []
        set_stage(_("Uploading…"))

        def on_upload_error(msg: str):
            set_stage(msg, error=True)
            pick_btn.disabled = chosen["kind"] is None
            sources_section.visible = True
            page.update()

        run_action(
            page,
            api,
            lambda: _in_import_words(lambda: api.import_data(raw, name, chosen["kind"])),
            on_error=on_upload_error,
            unreachable_msg=_("Cannot reach server"),
            on_success=poll_status,
        )

    intake = FileIntake(page, UPLOAD_DIR, start_import, set_stage)

    async def pick_file(e):
        await intake.pick(["7z", "zip"])

    pick_btn.on_click = pick_file

    def show_load_failed(message: str):
        """Where the sources would be: without them there is nothing to pick."""
        sources_row.controls = [
            ft.Text(message, color=text_error()),
            ft.OutlinedButton(_("Try again"), icon=ft.Icons.REFRESH, on_click=reload),
        ]
        page.update()

    def reload(e):
        sources_row.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def load():
        try:
            loaded_sources[:] = api.import_sources()
            st = api.import_status()
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            show_load_failed(api_error_message(err, _))
            return
        rebuild_source_cards()
        if st.get("kind") and not st.get("finished", True):
            pick_btn.disabled = True
            sources_section.visible = False
            build_stages(st["kind"])
            page.update()
            poll_status()
        else:
            page.update()

    body = ft.Column(
        [
            ft.Container(height=12),
            ft.Container(
                width=72,
                height=72,
                border_radius=36,
                bgcolor=ft.Colors.with_opacity(0.15, ft.Colors.PRIMARY),
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(ft.Icons.MOVE_TO_INBOX, size=36, color=ft.Colors.PRIMARY),
            ),
            ft.Text(_("Import"), size=22, weight=ft.FontWeight.BOLD),
            ft.Container(
                width=340,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=20,
                padding=ft.Padding.symmetric(horizontal=18, vertical=12),
                content=ft.Text(
                    _(
                        "Pick where your export is from below, then upload the file. Renar checks "
                        "it matches before importing anything, so a wrong guess never overwrites "
                        "your library."
                    ),
                    text_align=ft.TextAlign.JUSTIFY,
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            ),
            ft.Container(height=16),
            sources_section,
            ft.Container(height=16),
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
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=8,
    )

    view = themed_view(
        page,
        route="/import",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Import")),
        ),
        controls=[body],
        padding=16,
    )
    page.run_thread(load)
    return view
