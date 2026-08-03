#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/01 20:05:00.000000
Revised: 2026/08/03 00:08:25.084099

Build a custom theme: one seed color (fed to Flet/Material's own scheme
derivation, same as Nord/Dracula/etc. — see branding.themes.
build_theme_from_palette) plus optional accent overrides, with a live
preview rendered through a region-scoped ft.Theme so it matches exactly
what applying the theme would look like.

Base color has three tap-only ways in (no dragging — a hue slider was tried
first, but a continuous drag floods page.update() with a full preview
rebuild on every pixel and freezes the UI): a curated swatch from GET
/premium/palette (same palette/swatch-grid idiom as home_progress_style_
view.py / library_status_colors_view.py), a full-hue rainbow strip sampled
at fixed stops for picking outside the curated set without typing hex, or
typing an exact hex directly — all three stay in sync with each other and
with the live preview. Each of the 8 accent overrides gets the same
palette-swatches-plus-hex-field treatment as the seed color, so every color
in the theme (not just the seed) is fully user-controllable, not limited to
the curated palette — and each is labeled by what it's actually used for
(Library status colors, stats highlights) with a matching icon, instead of
a bare color-name key. Naming the theme moved to the end, after there's
something worth naming.
"""

import asyncio
import colorsys
import logging
import re

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from branding import needs_halo
from branding.themes import (
    ACCENT_KEYS,
    DEFAULT_THEME,
    THEME_COLOR_KEYS,
    THEMES,
    apply_custom_theme,
    build_theme_from_palette,
    get_custom_theme,
    save_custom_theme,
)
from i18n import tr
from views.ui import handle_401, loading_row, make_notifier, navigate_safe

_log = logging.getLogger(__name__)

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_DEFAULT_SEED = "#7fbbb3"

# icon + label (translated at use time) for each accent key, tied to where it
# actually shows up — see library_view.STATUS_ACCENTS for the status mapping
# and stats_view.py/stats_shows_view.py for orange/purple's decorative uses.
_ACCENT_META: dict[str, tuple[str, str]] = {
    "blue": (ft.Icons.BOOKMARK_ADD_OUTLINED, "Planned"),
    "yellow": (ft.Icons.PLAY_CIRCLE_OUTLINE, "In progress"),
    "gray": (ft.Icons.PAUSE_CIRCLE_OUTLINE, "Paused"),
    "green": (ft.Icons.CHECK_CIRCLE_OUTLINE, "Finished"),
    "red": (ft.Icons.CANCEL_OUTLINED, "Dropped"),
    "aqua": (ft.Icons.LIVE_TV_OUTLINED, "Caught up"),
    "orange": (ft.Icons.MILITARY_TECH_OUTLINED, "Medals & stats"),
    "purple": (ft.Icons.INSIGHTS_OUTLINED, "Stats highlight"),
}

# icon + label for each Material color-scheme role a theme may override —
# these are the actual "Primary"/"Secondary" buttons shown in the preview,
# unlike _ACCENT_META's app-specific status/stats badges.
_THEME_COLOR_META: dict[str, tuple[str, str]] = {
    "primary": (ft.Icons.LOOKS_ONE_OUTLINED, "Primary"),
    "secondary": (ft.Icons.LOOKS_TWO_OUTLINED, "Secondary"),
    "tertiary": (ft.Icons.LOOKS_3_OUTLINED, "Tertiary"),
    "error": (ft.Icons.ERROR_OUTLINE, "Error"),
}


def _hue_to_hex(hue: float, saturation: float = 0.6, lightness: float = 0.55) -> str:
    r, g, b = colorsys.hls_to_rgb((hue % 360) / 360, lightness, saturation)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def custom_theme_builder_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    notify = make_notifier(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=16)

    # One-shot, like explore_ctx/title_ctx elsewhere: set by custom_themes_
    # view.py's "Edit" action right before navigating here, consumed once.
    # Absent for the "New theme" entry point.
    edit_theme = page.session.store.get("custom_theme_edit_ctx")
    page.session.store.set("custom_theme_edit_ctx", None)

    state = (
        {
            "mode": edit_theme["mode"],
            "seed_color": edit_theme["seed_color"],
            "accents": dict(edit_theme["accents"]),
            "theme_colors": dict(edit_theme.get("theme_colors") or {}),
        }
        if edit_theme
        else {"mode": "dark", "seed_color": _DEFAULT_SEED, "accents": {}, "theme_colors": {}}
    )

    def swatch(color: str | None, selected: bool, on_pick, size: int = 30) -> ft.Container:
        inner = ft.Icon(ft.Icons.BLOCK, size=14, color=ft.Colors.ON_SURFACE_VARIANT) if color is None else None
        return ft.Container(
            content=inner,
            width=size,
            height=size,
            border_radius=size / 2,
            bgcolor=color,
            border=ft.Border.all(3, ft.Colors.ON_SURFACE) if selected else ft.Border.all(1, ft.Colors.OUTLINE),
            on_click=lambda e: on_pick(color),
            ink=True,
        )

    def build(user: dict, palette: list[str]):
        premium = bool(user.get("is_premium"))
        if not premium:
            content.controls = [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCK_OUTLINE, size=18, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            _("Building custom themes is a Premium feature."),
                            size=13,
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
            ]
            page.update()
            return

        # top of the screen, full width, larger type — this is the theme's
        # identity in the list it'll show up in, so it gets first billing
        # rather than being an afterthought squeezed in before Save.
        label_field = ft.TextField(
            label=_("Name"),
            max_length=40,
            value=edit_theme["label"] if edit_theme else None,
            autofocus=not edit_theme,
            text_style=ft.TextStyle(size=18, weight=ft.FontWeight.W_600),
            # Column children don't stretch to the parent's width on their
            # own (Flet default) — same explicit width=float("inf") save_btn
            # already uses below to span the screen.
            width=float("inf"),
        )
        seed_hex_field = ft.TextField(
            label=_("Or enter a custom hex color"),
            value=state["seed_color"],
            max_length=7,
            counter="",
            dense=True,
        )
        preview_holder = ft.Container()
        save_btn = ft.FilledButton(_("Save theme"), icon=ft.Icons.SAVE_OUTLINED, width=float("inf"))

        accent_swatch_rows: dict[str, ft.Row] = {}

        def current_spec() -> dict:
            return {
                "label": label_field.value or "",
                "mode": state["mode"],
                "seed_color": state["seed_color"],
                "accents": dict(state["accents"]),
                "theme_colors": dict(state["theme_colors"]),
            }

        def status_mini_card(color: str, label: str) -> ft.Column:
            # same gradient + bottom accent bar as the real Library card
            # (library_status_colors_view.py's mini_card) and Library's own
            # media_tile, scaled down further — so "Fine-tune colors" edits
            # show up as something that actually looks like the app instead
            # of an abstract dot.
            poster = ft.Container(
                width=30,
                height=42,
                border_radius=5,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Stack(
                    [
                        ft.Container(bgcolor=ft.Colors.OUTLINE_VARIANT, top=0, left=0, right=0, bottom=0),
                        ft.Container(
                            gradient=ft.LinearGradient(
                                begin=ft.Alignment.TOP_CENTER,
                                end=ft.Alignment.BOTTOM_CENTER,
                                colors=[
                                    ft.Colors.with_opacity(0, ft.Colors.BLACK),
                                    ft.Colors.with_opacity(0.55, ft.Colors.BLACK),
                                ],
                                stops=[0.4, 1.0],
                            ),
                            top=0,
                            left=0,
                            right=0,
                            bottom=0,
                        ),
                        ft.Container(
                            bgcolor=color,
                            height=3,
                            left=0,
                            right=0,
                            bottom=0,
                            border=ft.Border(top=ft.BorderSide(1, ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)))
                            if needs_halo(color)
                            else None,
                        ),
                    ],
                    expand=True,
                ),
            )
            return ft.Column(
                [
                    poster,
                    # no fixed width / no_wrap: sized to its own text so the
                    # label always renders whole on one line, never wrapped
                    # or ellipsized — the poster just centers under whatever
                    # width that ends up being. size=8 (not 9) buys a margin
                    # against the narrower cells that come with 4-per-row.
                    ft.Text(
                        label,
                        size=8,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                        text_align=ft.TextAlign.CENTER,
                        no_wrap=True,
                    ),
                ],
                spacing=3,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )

        def render_preview():
            spec = current_spec()
            theme = build_theme_from_palette(spec)
            theme_mode = ft.ThemeMode.LIGHT if spec["mode"] == "light" else ft.ThemeMode.DARK
            # unset accents fall back to the default theme's, same merge
            # accents(page) does at runtime — so the preview shows exactly
            # what will actually render, not just what was explicitly picked.
            effective_accents = {**THEMES[DEFAULT_THEME]["accents"], **spec["accents"]}
            status_cards = [status_mini_card(effective_accents[key], _(_ACCENT_META[key][1])) for key in ACCENT_KEYS]
            # 4 equal-width (expand=True) columns per row — expand is what
            # actually makes columns line up between rows (every cell gets
            # the same width no matter its label's length); SPACE_EVENLY
            # previously spaced each row by its own content width instead,
            # so row 1 and row 2 didn't align. 4 per row instead of 2 keeps
            # the grid dense rather than leaving half the card's width empty.
            status_grid = ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(content=card, expand=True, alignment=ft.Alignment.CENTER)
                            for card in status_cards[i : i + 4]
                        ],
                        spacing=4,
                    )
                    for i in range(0, len(status_cards), 4)
                ],
                spacing=14,
            )
            preview_holder.content = ft.Container(
                theme=theme,
                # Container.theme_mode (unlike Page.theme_mode) needs a
                # matching dark_theme or it falls back to Flutter's stock
                # Material blue default instead of our seed color when
                # theme_mode is dark — page-level apply_custom_theme doesn't
                # need this since MaterialApp reuses `theme` when darkTheme
                # is unset, but Container's ThemeMode override does not.
                dark_theme=theme,
                theme_mode=theme_mode,
                bgcolor=ft.Colors.SURFACE,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                border_radius=14,
                padding=18,
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Container(width=10, height=10, border_radius=5, bgcolor=ft.Colors.PRIMARY),
                                ft.Text(
                                    spec["label"] or _("Preview"),
                                    size=17,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.Colors.ON_SURFACE,
                                    expand=True,
                                ),
                            ],
                            spacing=8,
                        ),
                        ft.Text(_("Sample text on this theme."), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Row(
                            [
                                ft.Container(
                                    padding=ft.Padding(left=12, right=12, top=6, bottom=6),
                                    border_radius=8,
                                    bgcolor=ft.Colors.PRIMARY,
                                    content=ft.Text(_("Primary"), size=12, color=ft.Colors.ON_PRIMARY),
                                ),
                                ft.Container(
                                    padding=ft.Padding(left=12, right=12, top=6, bottom=6),
                                    border_radius=8,
                                    bgcolor=ft.Colors.SECONDARY,
                                    content=ft.Text(_("Secondary"), size=12, color=ft.Colors.ON_SECONDARY),
                                ),
                            ],
                            spacing=8,
                        ),
                        ft.Divider(height=1, color=ft.Colors.OUTLINE_VARIANT),
                        ft.Text(_("Library status colors"), size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                        status_grid,
                    ],
                    spacing=10,
                ),
            )
            page.update()

        def set_mode(value: str):
            state["mode"] = value
            mode_dark.bgcolor = ft.Colors.with_opacity(0.15, ft.Colors.PRIMARY) if value == "dark" else None
            mode_dark.border = (
                ft.Border.all(2, ft.Colors.PRIMARY) if value == "dark" else ft.Border.all(1, ft.Colors.OUTLINE)
            )
            mode_light.bgcolor = ft.Colors.with_opacity(0.15, ft.Colors.PRIMARY) if value == "light" else None
            mode_light.border = (
                ft.Border.all(2, ft.Colors.PRIMARY) if value == "light" else ft.Border.all(1, ft.Colors.OUTLINE)
            )
            page.update()
            render_preview()

        def mode_card(value: str, icon: str, label: str) -> ft.Container:
            return ft.Container(
                content=ft.Row(
                    [ft.Icon(icon, size=16), ft.Text(label)],
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                padding=ft.Padding(left=16, right=16, top=10, bottom=10),
                border_radius=10,
                expand=True,
                on_click=lambda e: set_mode(value),
                ink=True,
            )

        mode_dark = mode_card("dark", ft.Icons.DARK_MODE, _("Dark"))
        mode_light = mode_card("light", ft.Icons.LIGHT_MODE, _("Light"))

        # big current-color disc: just a readout of the chosen color, paired
        # with the hex field like an avatar next to a name field. Tried a hue
        # slider here first, but a continuous drag floods page.update() with
        # a full preview rebuild on every pixel and freezes the UI — so hue
        # selection is tap-only (the rainbow swatch row below), same
        # discrete-click idiom as the curated palette swatches.
        big_swatch = ft.Container(
            width=44,
            height=44,
            border_radius=22,
            bgcolor=state["seed_color"],
            border=ft.Border.all(1, ft.Colors.OUTLINE),
        )

        def sync_seed_controls(color: str):
            state["seed_color"] = color
            big_swatch.bgcolor = color
            seed_hex_field.value = color
            seed_hex_field.error_text = None
            refresh_seed_swatches()
            refresh_rainbow_swatches()

        set_mode(state["mode"])

        def pick_seed(color: str):
            sync_seed_controls(color)
            page.update()
            render_preview()

        def on_seed_hex_change(e):
            value = seed_hex_field.value or ""
            if _HEX_RE.fullmatch(value):
                sync_seed_controls(value)
                render_preview()
            else:
                seed_hex_field.error_text = _("Must be #rrggbb")
                page.update()

        seed_hex_field.on_change = on_seed_hex_change

        seed_swatch_row = ft.Row(wrap=True, spacing=8, run_spacing=8)

        def refresh_seed_swatches():
            seed_swatch_row.controls = [swatch(c, c == state["seed_color"], pick_seed) for c in palette]

        refresh_seed_swatches()

        # a full hue sweep at fixed saturation/lightness — reuses the same
        # _hue_to_hex conversion the old slider used, just sampled at fixed
        # discrete stops and tapped instead of dragged.
        _rainbow_hues = [_hue_to_hex(i * 360 / 16) for i in range(16)]
        rainbow_swatch_row = ft.Row(wrap=True, spacing=8, run_spacing=8)

        def refresh_rainbow_swatches():
            rainbow_swatch_row.controls = [
                swatch(c, c == state["seed_color"], pick_seed, size=24) for c in _rainbow_hues
            ]

        refresh_rainbow_swatches()

        def accent_swatch_row(key: str) -> ft.Column:
            icon, label_key = _ACCENT_META[key]
            row = ft.Row(wrap=True, spacing=6, run_spacing=6)
            # every accent gets the same hex escape hatch the seed color has —
            # the palette swatches below stay as quick picks, but "full
            # control" means any of the 8 accents can be any hex, not just
            # whatever's in the curated palette.
            hex_field = ft.TextField(
                value=state["accents"].get(key, ""),
                hint_text="#rrggbb",
                dense=True,
                width=110,
                max_length=7,
                counter="",
                text_style=ft.TextStyle(font_family="monospace", size=12),
            )

            def refresh_row():
                row.controls = [swatch(None, key not in state["accents"], pick_accent, size=24)] + [
                    swatch(c, state["accents"].get(key) == c, pick_accent, size=24) for c in palette
                ]

            def pick_accent(color: str | None):
                if color is None:
                    state["accents"].pop(key, None)
                    hex_field.value = ""
                else:
                    state["accents"][key] = color
                    hex_field.value = color
                hex_field.error_text = None
                refresh_row()
                render_preview()

            def on_hex_change(e):
                value = hex_field.value or ""
                if value == "":
                    state["accents"].pop(key, None)
                    hex_field.error_text = None
                    refresh_row()
                    render_preview()
                elif _HEX_RE.fullmatch(value):
                    state["accents"][key] = value
                    hex_field.error_text = None
                    refresh_row()
                    render_preview()
                else:
                    hex_field.error_text = _("Must be #rrggbb")
                    page.update()

            hex_field.on_change = on_hex_change
            refresh_row()
            accent_swatch_rows[key] = row
            return ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(icon, size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(_(label_key), size=12, weight=ft.FontWeight.W_500),
                        ],
                        spacing=6,
                    ),
                    row,
                    hex_field,
                ],
                spacing=6,
            )

        def theme_color_row(role: str) -> ft.Column:
            # same palette-swatches-plus-hex-field shape as accent_swatch_
            # row — the only difference is which dict it reads/writes
            # (state["theme_colors"], validated against THEME_COLOR_KEYS
            # server-side) and that it's a Material role, not a status badge.
            icon, label_key = _THEME_COLOR_META[role]
            row = ft.Row(wrap=True, spacing=6, run_spacing=6)
            hex_field = ft.TextField(
                value=state["theme_colors"].get(role, ""),
                hint_text="#rrggbb",
                dense=True,
                width=110,
                max_length=7,
                counter="",
                text_style=ft.TextStyle(font_family="monospace", size=12),
            )

            def refresh_row():
                row.controls = [swatch(None, role not in state["theme_colors"], pick_color, size=24)] + [
                    swatch(c, state["theme_colors"].get(role) == c, pick_color, size=24) for c in palette
                ]

            def pick_color(color: str | None):
                if color is None:
                    state["theme_colors"].pop(role, None)
                    hex_field.value = ""
                else:
                    state["theme_colors"][role] = color
                    hex_field.value = color
                hex_field.error_text = None
                refresh_row()
                render_preview()

            def on_hex_change(e):
                value = hex_field.value or ""
                if value == "":
                    state["theme_colors"].pop(role, None)
                    hex_field.error_text = None
                    refresh_row()
                    render_preview()
                elif _HEX_RE.fullmatch(value):
                    state["theme_colors"][role] = value
                    hex_field.error_text = None
                    refresh_row()
                    render_preview()
                else:
                    hex_field.error_text = _("Must be #rrggbb")
                    page.update()

            hex_field.on_change = on_hex_change
            refresh_row()
            return ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(icon, size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(_(label_key), size=12, weight=ft.FontWeight.W_500),
                        ],
                        spacing=6,
                    ),
                    row,
                    hex_field,
                ],
                spacing=6,
            )

        def do_save(e):
            spec = current_spec()
            if not spec["label"].strip():
                label_field.error_text = _("Required")
                page.update()
                return
            if not _HEX_RE.fullmatch(spec["seed_color"]):
                notify(_("Fix the seed color first"), error=True)
                return
            save_btn.disabled = True
            page.update()
            label = spec["label"].strip()
            to_save = {**spec, "label": label}
            if edit_theme:
                to_save["id"] = edit_theme["id"]

            async def save_and_continue():
                try:
                    saved = await save_custom_theme(to_save)
                except Exception:
                    log_api_failure(_log, "failed to save custom theme")
                    save_btn.disabled = False
                    notify(_("Could not save this theme"), error=True)
                    page.update()
                    return
                notify(_("Theme saved"))
                # if this theme is the one currently applied, refresh the
                # live app colors instead of leaving the pre-edit ones shown
                # until the next apply/restart
                active = get_custom_theme(page)
                if edit_theme and active is not None and active.get("id") == edit_theme["id"]:
                    try:
                        # save=True: also re-persists the edited colors to
                        # SharedPreferences, or a restart would reload the
                        # pre-edit ones from the stale local cache
                        await apply_custom_theme(page, saved)
                        page.update()
                    except Exception:
                        log_api_failure(_log, "failed to re-apply edited custom theme id=%s", edit_theme["id"])
                        notify(_("Saved, but could not refresh the live theme"), error=True)
                navigate_safe(page, "/custom-themes")

            page.run_task(save_and_continue)

        save_btn.on_click = do_save

        base_color_card = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.PALETTE_OUTLINED, size=16, color=ft.Colors.PRIMARY),
                            ft.Text(_("Base color"), size=13, weight=ft.FontWeight.W_500),
                        ],
                        spacing=6,
                    ),
                    ft.Text(
                        _("Sets the whole look — every other color in the app is derived from this one."),
                        size=11,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    ft.Row([mode_dark, mode_light], spacing=10),
                    ft.Divider(height=1, color=ft.Colors.OUTLINE_VARIANT),
                    ft.Row(
                        [big_swatch, ft.Container(content=seed_hex_field, expand=True)],
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(_("Quick picks"), size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                    seed_swatch_row,
                    ft.Text(_("More colors"), size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                    rainbow_swatch_row,
                ],
                spacing=10,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=14,
        )

        content.controls = [
            label_field,
            preview_holder,
            base_color_card,
            ft.ExpansionTile(
                leading=ft.Icon(ft.Icons.STYLE_OUTLINED, size=16, color=ft.Colors.PRIMARY),
                title=ft.Text(_("Theme colors (optional)"), size=13, weight=ft.FontWeight.W_500),
                subtitle=ft.Text(
                    _("Left unset, these come from the base color automatically."),
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                collapsed_bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                shape=ft.RoundedRectangleBorder(radius=12),
                collapsed_shape=ft.RoundedRectangleBorder(radius=12),
                controls=[
                    ft.Container(
                        content=ft.Column([theme_color_row(r) for r in THEME_COLOR_KEYS], spacing=14),
                        padding=ft.Padding(left=14, right=14, top=4, bottom=14),
                    )
                ],
            ),
            ft.ExpansionTile(
                leading=ft.Icon(ft.Icons.TUNE, size=16, color=ft.Colors.PRIMARY),
                title=ft.Text(_("Fine-tune colors (optional)"), size=13, weight=ft.FontWeight.W_500),
                subtitle=ft.Text(
                    _("Left unset, an accent falls back to the default theme's."),
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                # same card treatment as base_color_card, so the two color-
                # editing sections read as peers instead of one being a
                # styled card and the other a bare list.
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                collapsed_bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                shape=ft.RoundedRectangleBorder(radius=12),
                collapsed_shape=ft.RoundedRectangleBorder(radius=12),
                controls=[
                    ft.Container(
                        content=ft.Column([accent_swatch_row(k) for k in ACCENT_KEYS], spacing=14),
                        padding=ft.Padding(left=14, right=14, top=4, bottom=14),
                    )
                ],
            ),
            ft.Container(height=4),
            save_btn,
        ]
        render_preview()

    async def load():
        try:
            user = await asyncio.to_thread(api.me)
            palette = await asyncio.to_thread(api.premium_palette) if user.get("is_premium") else []
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            log_api_failure(_log, "custom theme builder page load failed")
            content.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        build(user, palette)

    view = ft.View(
        route="/custom-theme-builder",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/custom-themes")),
            title=ft.Text(_("Edit theme") if edit_theme else _("New custom theme")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_task(load)
    return view
