#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/01 20:00:00.000000
Revised: 2026/12/14 03:13:36.402256

List of the user's saved custom themes: apply / share (export) / delete,
plus the import entry point (paste a share code or pick a .json file). One
screen, since the whole feature is a handful of small themes, not a large
enough surface to split into sub-screens. Import lives behind an AppBar
action (opens a dialog) rather than a permanent block at the bottom of the
list, and "New theme" is a FAB — the list itself is the point of this
screen, not a form.

Custom themes are frontend-only (see branding.themes.save_custom_theme):
building/listing/applying/deleting all just read and write a local
SharedPreferences list, no backend round trip, no cross-device sync. Import
is the same local save() fed a decoded payload instead of builder-UI state —
there's no separate validation path for pasted-in content beyond the usual
hex/shape checks the builder screen's own fields enforce.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B37, lands.

import asyncio
import base64
import binascii
import json
import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding.text_colors import text_error
from branding.themes import (
    ACCENT_KEYS,
    THEME_COLOR_KEYS,
    apply_custom_theme,
    delete_custom_theme,
    get_custom_theme,
    list_custom_themes,
    revert_to_last_theme,
    save_custom_theme,
    themed_view,
)
from i18n import tr
from views.load_failure import failure_with_retry
from views.single_action import SingleAction
from views.ui import (
    api_error_message,
    back_button,
    close_dialog,
    handle_401,
    is_valid_hex_color,
    loading_row,
    make_notifier,
)

_log = logging.getLogger(__name__)
_IMPORT_MODES = ("dark", "light")


def _encode_share_code(theme: dict) -> str:
    payload = {k: theme[k] for k in ("label", "mode", "seed_color", "accents")}
    payload["theme_colors"] = theme.get("theme_colors") or {}
    return base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()


def _decode_share_code(code: str) -> dict:
    raw = base64.urlsafe_b64decode(code.strip().encode())
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("not a theme")
    return payload


def _checked_hex_map(value: object, keys: tuple[str, ...], what: str) -> dict[str, str]:
    """An imported colour map (accents or theme colours): only known keys, each one a #rrggbb colour."""
    if not isinstance(value, dict):
        raise ValueError(f"{what}s are not an object")
    for key, colour in value.items():
        if key not in keys:
            raise ValueError(f"unknown {what} {key!r}")
        if not isinstance(colour, str) or not is_valid_hex_color(colour):
            raise ValueError(f"{what} {key!r} is not a #rrggbb colour")
    return dict(value)


def checked_import(payload: object) -> dict:
    """The saved-theme fields of an imported payload, each one checked. ValueError for anything the theme builder could
    not read (#fff, a colour name, #AARRGGBB, an unknown mode or role), so a bad paste is refused before it is saved."""
    if not isinstance(payload, dict):
        raise ValueError("not a theme")
    label, mode = payload.get("label", ""), payload.get("mode", "dark")
    if not isinstance(label, str) or mode not in _IMPORT_MODES:
        raise ValueError("the label or mode is not valid")
    seed = payload.get("seed_color")
    if not isinstance(seed, str) or not is_valid_hex_color(seed):
        raise ValueError("the seed colour is not #rrggbb")
    return {
        "label": label,
        "mode": mode,
        "seed_color": seed,
        "accents": _checked_hex_map(payload.get("accents") or {}, ACCENT_KEYS, "accent"),
        "theme_colors": _checked_hex_map(payload.get("theme_colors") or {}, THEME_COLOR_KEYS, "theme colour"),
    }


def _preview_payload(text: str) -> dict | None:
    """The checked payload of what is in the import field, None while it is not (yet) a whole valid theme code."""
    try:
        return checked_import(_decode_share_code(text))
    except Exception:
        # a half-typed or half-pasted code is expected to fail here; import_from_code's own handler reports it
        _log.debug("no preview for what is in the import field yet", exc_info=True)
        return None


# Size reason: over the limits until BACKLOG B37 splits it.
def custom_themes_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    notify = make_notifier(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)
    import_field = ft.TextField(
        label=_("Paste a theme code"),
        multiline=True,
        min_lines=2,
        max_lines=4,
        text_style=ft.TextStyle(font_family="monospace", size=12),
    )
    import_preview = ft.Container(visible=False)
    import_code_btn = ft.OutlinedButton(
        _("Import code"), icon=ft.Icons.KEYBOARD_RETURN, disabled=True, width=float("inf")
    )
    file_picker = ft.FilePicker()
    # Positioned inside the Stack below (bottom/right-pinned), not via
    # View.floating_action_button — see upcoming_view.py's back_to_today_fab
    # for why: the Scaffold FAB slot doesn't know about extra content spliced
    # onto the bottom of a screen (e.g. the confirm-email nudge), so it can
    # end up floating on top of it. A Stack-anchored FAB just follows along.
    new_theme_fab = ft.FloatingActionButton(
        icon=ft.Icons.ADD,
        tooltip=_("New theme"),
        on_click=lambda e: page.navigate("/custom-theme-builder"),
        visible=False,
        bottom=16,
        right=16,
    )

    def swatch(color: str, size: int = 16) -> ft.Container:
        return ft.Container(width=size, height=size, border_radius=size / 2, bgcolor=color)

    def mini_preview(theme: dict) -> ft.Stack:
        """A small rounded chip in the theme's own seed color, plus a strip
        of its accent overrides — a quick visual fingerprint, not a full
        Material-derived preview (that's what the builder's live preview is
        for). The mode (dark/light) rides as a corner badge, same overlay
        idiom as branding.locked_premium_icon's crown+lock, rather than a
        separate icon+text row alongside it — one glance at the swatch now
        tells you both the theme and whether it's dark or light."""
        chips = [swatch(theme["accents"][k], size=10) for k in ACCENT_KEYS if k in theme["accents"]]
        light = theme.get("mode") == "light"
        badge_size = 18
        swatch_box = ft.Container(
            width=48,
            height=48,
            border_radius=12,
            bgcolor=theme["seed_color"],
            alignment=ft.Alignment.BOTTOM_CENTER,
            padding=ft.Padding(bottom=4),
            content=ft.Row(chips[:4], spacing=2, alignment=ft.MainAxisAlignment.CENTER) if chips else None,
        )
        mode_badge = ft.Container(
            content=ft.Icon(
                ft.Icons.LIGHT_MODE if light else ft.Icons.DARK_MODE,
                size=round(badge_size * 0.6),
                color=ft.Colors.AMBER_400 if light else ft.Colors.INDIGO_100,
            ),
            width=badge_size,
            height=badge_size,
            border_radius=badge_size,
            # a dark scrim + light hairline, not a theme-colored surface —
            # the swatch behind it is an arbitrary user-picked hue (could be
            # near-white, could be near-black), so a fixed SURFACE_CONTAINER_
            # HIGHEST fill blended invisibly into cards using that same
            # bgcolor (this list's own rows) and offered no guaranteed
            # contrast against the seed color either. This reads consistently
            # regardless of what's behind it, same idea as status_mini_card's
            # dark gradient scrim in the theme builder.
            bgcolor=ft.Colors.with_opacity(0.6, ft.Colors.BLACK),
            border=ft.Border.all(1, ft.Colors.with_opacity(0.5, ft.Colors.WHITE)),
            alignment=ft.Alignment.CENTER,
            # inset into the swatch's own corner (not poking outside it),
            # so the badge always sits over the seed color itself rather
            # than partly over whatever's behind the swatch box.
            right=2,
            bottom=2,
        )
        return ft.Stack([swatch_box, mode_badge], width=48, height=48)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def theme_row(theme: dict, active: bool) -> ft.Container:  # noqa: C901, PLR0915 until BACKLOG B37 splits it
        def do_apply(e):
            async def apply_and_refresh():
                # page.run_task swallows exceptions from this coroutine
                # (surfaced only to the console, never to the user) — without
                # this try/except the row would still show unchecked (and the
                # page theme silently never changed) with no indication
                # anything failed, which is exactly the kind of silent
                # failure this app's conventions forbid.
                try:
                    await apply_custom_theme(page, theme)
                    page.update()
                except Exception:
                    log_api_failure(_log, "failed to apply custom theme id=%s", theme["id"])
                    notify(_("Could not apply this theme"), error=True)
                    return
                await load()  # refresh the checkmark now, not only on next visit

            page.run_task(apply_and_refresh)

        def do_share(e):
            open_share_dialog(theme)

        def do_edit(e):
            # one-shot context read by custom_theme_builder_view.py on entry —
            # same pattern as title_ctx/explore_ctx elsewhere in this app
            page.session.store.set("custom_theme_edit_ctx", theme)
            page.navigate("/custom-theme-builder")

        def do_delete(e):
            def confirm(e2):
                close_dialog(page, dialog)

                async def do_delete_and_refresh():
                    try:
                        await delete_custom_theme(theme["id"])
                    except Exception:
                        log_api_failure(_log, "failed to delete custom theme id=%s", theme["id"])
                        notify(_("Could not delete this theme"), error=True)
                        return
                    if active:
                        try:
                            await revert_to_last_theme(page)
                            page.update()
                        except Exception:
                            log_api_failure(_log, "failed to revert to the previous theme after a delete")
                            notify(_("Could not switch back"), error=True)
                    await load()  # always: the deleted theme must leave the list even when the revert failed

                page.run_task(do_delete_and_refresh)

            dialog = ft.AlertDialog(
                title=ft.Text(_("Delete this theme?")),
                content=ft.Text(theme["label"]),
                actions=[
                    ft.TextButton(_("Cancel"), on_click=lambda e2: close_dialog(page, dialog)),
                    ft.TextButton(
                        content=ft.Text(_("Delete"), color=text_error()),
                        on_click=confirm,
                    ),
                ],
            )
            page.show_dialog(dialog)

        return ft.Container(
            content=ft.Row(
                [
                    mini_preview(theme),
                    ft.Text(theme["label"], size=14, weight=ft.FontWeight.W_600, expand=True),
                    ft.Icon(ft.Icons.CHECK_CIRCLE, size=20, color=ft.Colors.PRIMARY)
                    if active
                    else ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=20, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.PopupMenuButton(
                        icon=ft.Icons.MORE_VERT,
                        tooltip=_("More options"),
                        items=[
                            ft.PopupMenuItem(content=ft.Text(_("Edit")), icon=ft.Icons.EDIT_OUTLINED, on_click=do_edit),
                            ft.PopupMenuItem(content=ft.Text(_("Share")), icon=ft.Icons.IOS_SHARE, on_click=do_share),
                            ft.PopupMenuItem(
                                content=ft.Text(_("Delete"), color=text_error()),
                                icon=ft.Icon(ft.Icons.DELETE_OUTLINE, color=ft.Colors.ERROR),
                                on_click=do_delete,
                            ),
                        ],
                    ),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            # the whole card applies the theme (bigger, more discoverable tap
            # target than the old lone icon button) — the active card has
            # nothing to apply, so it stays inert with just the check mark.
            on_click=None if active else do_apply,
            ink=not active,
            tooltip=None if active else _("Apply"),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border=ft.Border.all(2, ft.Colors.PRIMARY) if active else None,
            border_radius=14,
            padding=12,
        )

    # Size reason: over the limits until BACKLOG B37 splits it.
    def open_share_dialog(theme: dict) -> None:
        code = _encode_share_code(theme)
        # styled like a code block (monospace, filled, own border) rather
        # than a generic input — this is data to select/copy, not a field
        # to type into, and it should read as such at a glance.
        code_field = ft.TextField(
            value=code,
            read_only=True,
            multiline=True,
            min_lines=3,
            max_lines=6,
            text_style=ft.TextStyle(font_family="monospace", size=12),
            filled=True,
            fill_color=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_color=ft.Colors.OUTLINE_VARIANT,
            border_radius=10,
        )

        async def copy(e):
            await ft.Clipboard().set(code)
            notify(_("Copied to clipboard"))

        async def download(e):
            export = {k: theme[k] for k in ("label", "mode", "seed_color", "accents")}
            export["theme_colors"] = theme.get("theme_colors") or {}
            content_bytes = json.dumps(export, indent=2).encode()
            filename = f"{theme['label'].strip() or 'theme'}.json"
            await file_picker.save_file(file_name=filename, src_bytes=content_bytes)

        mode_icon = ft.Icon(
            ft.Icons.LIGHT_MODE if theme["mode"] == "light" else ft.Icons.DARK_MODE,
            size=12,
            color=ft.Colors.AMBER_600 if theme["mode"] == "light" else ft.Colors.INDIGO_300,
        )

        dialog = ft.AlertDialog(
            # X top-right to dismiss, not a bottom "Close" button — the
            # consistent dialog-dismiss pattern across this app (see
            # profile_view.py's Theme dialog).
            title=ft.Row(
                [
                    ft.Text(_('Share "{label}"').format(label=theme["label"]), expand=True),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        tooltip=_("Close"),
                        on_click=lambda e: close_dialog(page, dialog),
                        icon_size=18,
                        style=ft.ButtonStyle(padding=0),
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            mini_preview(theme),
                            ft.Column(
                                [
                                    ft.Text(
                                        _("Anyone can import this code to get an identical theme."),
                                        size=12,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                    ft.Row([mode_icon, ft.Text(_(theme["mode"].capitalize()), size=11)], spacing=4),
                                ],
                                spacing=4,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    code_field,
                    # stacked full-width, not side-by-side — "Download
                    # .json" wraps ugly when squeezed into half a 340px
                    # dialog alongside "Copy code".
                    ft.FilledTonalButton(
                        _("Copy code"), icon=ft.Icons.COPY_OUTLINED, on_click=copy, width=float("inf")
                    ),
                    ft.OutlinedButton(
                        _("Download .json"), icon=ft.Icons.DOWNLOAD_OUTLINED, on_click=download, width=float("inf")
                    ),
                ],
                tight=True,
                spacing=14,
                width=340,
            ),
        )
        page.show_dialog(dialog)

    # "saving": the one slot an import takes while its save runs (SingleAction, a holder like "open")
    import_dialog: dict = {"open": None, "saving": SingleAction(page, api, lambda msg: notify(msg, error=True))}

    def do_import(payload: dict) -> None:
        if not import_dialog[
            "saving"
        ].claim():  # an import is already saving: a second tap must not make a second theme
            return

        async def import_and_refresh():
            try:
                await save_custom_theme(payload)  # already checked by checked_import
            except Exception:
                log_api_failure(_log, "failed to import custom theme")
                import_dialog["saving"].release()
                notify(_("Could not import this theme"), error=True)
                return
            import_dialog["saving"].release()
            close_dialog(page, import_dialog["open"])
            notify(_("Theme imported"))
            import_field.value = ""
            await load()

        page.run_task(import_and_refresh)

    def import_from_code(e):
        try:
            payload = checked_import(_decode_share_code(import_field.value or ""))
        except (ValueError, binascii.Error, UnicodeDecodeError, json.JSONDecodeError):
            notify(_("That doesn't look like a valid theme code"), error=True)
            return
        do_import(payload)

    import_code_btn.on_click = import_from_code

    async def _pick_and_import_file():
        files = await file_picker.pick_files(allowed_extensions=["json"], with_data=True)
        if not files:
            return
        try:
            payload = checked_import(json.loads(files[0].bytes.decode()))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            notify(_("That doesn't look like a valid theme file"), error=True)
            return
        do_import(payload)

    def pick_import_file(e):
        page.run_task(_pick_and_import_file)

    def refresh_import_preview():
        # best-effort — a half-typed/half-pasted code is expected to fail to
        # decode most of the time, that's not an error worth surfacing here;
        # import_from_code's try/except is the one that actually matters.
        text = (import_field.value or "").strip()
        payload = _preview_payload(text)
        import_code_btn.disabled = not text
        if payload is not None:
            import_preview.content = ft.Row(
                [
                    mini_preview(payload),
                    ft.Column(
                        [
                            ft.Text(payload["label"] or _("Untitled theme"), size=13, weight=ft.FontWeight.W_600),
                            ft.Text(_("Ready to import"), size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=2,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        import_preview.visible = payload is not None
        page.update()

    import_field.on_change = lambda e: refresh_import_preview()

    async def _paste_import_code():
        text = await ft.Clipboard().get()
        if text:
            import_field.value = text
            refresh_import_preview()

    def paste_import_code(e):
        page.run_task(_paste_import_code)

    import_field.suffix = ft.IconButton(
        ft.Icons.CONTENT_PASTE, tooltip=_("Paste from clipboard"), icon_size=18, on_click=paste_import_code
    )

    # Size reason: over the limits until BACKLOG B37 splits it.
    def open_import_dialog(e):
        import_field.value = ""
        import_preview.visible = False
        import_code_btn.disabled = True
        dialog = import_dialog["open"] = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Text(_("Import a theme"), expand=True),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        tooltip=_("Close"),
                        on_click=lambda e2: close_dialog(page, dialog),
                        icon_size=18,
                        style=ft.ButtonStyle(padding=0),
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.MOVE_TO_INBOX, size=26, color=ft.Colors.PRIMARY),
                            ft.Text(
                                _("Paste a code someone shared with you, or pick an exported .json file."),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    import_field,
                    import_preview,
                    import_code_btn,
                    ft.Row(
                        [
                            ft.Container(ft.Divider(height=1, color=ft.Colors.OUTLINE_VARIANT), expand=True),
                            ft.Text(_("or"), size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Container(ft.Divider(height=1, color=ft.Colors.OUTLINE_VARIANT), expand=True),
                        ],
                        spacing=8,
                    ),
                    ft.OutlinedButton(
                        _("Pick .json file"),
                        icon=ft.Icons.UPLOAD_FILE,
                        on_click=pick_import_file,
                        width=float("inf"),
                    ),
                ],
                tight=True,
                spacing=14,
                width=340,
            ),
        )
        page.show_dialog(dialog)

    def do_unselect_active(e):
        async def unselect_and_refresh():
            try:
                await revert_to_last_theme(page)
                page.update()
            except Exception:
                log_api_failure(_log, "failed to revert to the previous theme")
                notify(_("Could not switch back"), error=True)
                return
            await load()

        page.run_task(unselect_and_refresh)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def fill(user: dict, themes: list[dict]):
        premium = bool(user.get("is_premium"))
        active = get_custom_theme(page)
        active_id = active.get("id") if active else None

        rows = [theme_row(t, t["id"] == active_id) for t in themes]

        sections: list[ft.Control] = []
        # only visible while a custom theme is actually applied — hidden
        # entirely otherwise, since there's nothing to switch back from.
        # A standalone banner rather than a per-row menu item: it's the
        # kind of action that should be found by scanning the screen once,
        # not by opening a specific row's "⋮" menu.
        if active is not None:
            sections.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.CHECK_CIRCLE, size=18, color=ft.Colors.PRIMARY),
                            ft.Text(
                                _('Using "{label}"').format(label=active.get("label", "")),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                                expand=True,
                            ),
                            ft.TextButton(
                                _("Switch back"),
                                icon=ft.Icons.UNDO_OUTLINED,
                                on_click=do_unselect_active,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=ft.Padding(left=12, right=6, top=6, bottom=6),
                )
            )
        if not premium:
            locked_notice = _("Building new custom themes is a Premium feature. Existing ones still apply.")
            sections.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.LOCK_OUTLINE, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                                    ft.Text(
                                        locked_notice,
                                        size=12,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                        expand=True,
                                    ),
                                ],
                                spacing=8,
                            ),
                            ft.OutlinedButton(
                                _("Unlock with Premium"),
                                icon=ft.Icons.WORKSPACE_PREMIUM,
                                on_click=lambda e: page.navigate("/premium"),
                            ),
                        ],
                        spacing=10,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=12,
                )
            )
        if rows:
            sections.extend(rows)
        else:
            sections.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Icon(ft.Icons.PALETTE_OUTLINED, size=32, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(_("No custom themes yet."), size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                            *(
                                [
                                    ft.FilledButton(
                                        _("New theme"),
                                        icon=ft.Icons.ADD,
                                        on_click=lambda e: page.navigate("/custom-theme-builder"),
                                    )
                                ]
                                if premium
                                else []
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    padding=ft.Padding(top=40, bottom=40),
                    alignment=ft.Alignment.CENTER,
                )
            )

        content.controls = sections
        new_theme_fab.visible = premium
        page.update()

    def retry() -> None:
        content.controls = [loading_row(page)]
        page.update()
        page.run_task(load)  # async load: run_task, the coroutine needs the event loop

    async def load():
        # one guard for the whole load: a failure anywhere leaves the error and its retry, never the spinner
        try:
            user = await asyncio.to_thread(api.me)
            themes = await list_custom_themes()
            fill(user, themes)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            content.controls = [failure_with_retry(page, api_error_message(err, _), retry)]
            page.update()

    view = themed_view(
        page,
        route="/custom-themes",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Custom themes")),
            actions=[
                # MOVE_TO_INBOX, matching the "Import" tile icon everywhere
                # else in the app (profile_view.py) — FILE_DOWNLOAD_OUTLINED
                # read as "download this theme" (export), not "bring one in".
                ft.IconButton(ft.Icons.MOVE_TO_INBOX, tooltip=_("Import a theme"), on_click=open_import_dialog)
            ],
        ),
        controls=[ft.Stack([content, new_theme_fab], expand=True, alignment=ft.Alignment.TOP_CENTER)],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_task(load)
    return view
