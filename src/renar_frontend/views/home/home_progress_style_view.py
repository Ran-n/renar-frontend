#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/05 13:47:01.453992
Revised: 2026/12/07 17:22:56.012319

Home progress style: pick how the per-item progress indicator on Home looks
(rings / capsule bar / percent chips). A compact 3-way selector applies the
style directly on tap, with a single full-size live preview below it — not
three full hero+row previews stacked one after another, which pushed the
color pickers off screen and made the styles hard to compare side by side.
Premium also unlocks custom colors for the two values (season progress,
series progress), picked here too instead of being split off onto a
separate page.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from api_params import PremiumStyle, ProfileUpdate
from branding import premium_icon
from branding.themes import DEFAULT_PROGRESS_STYLE, PROGRESS_STYLES, accents
from i18n import tr
from views.home.home_view import render_continuing_row, render_hero_card
from views.ui import (
    api_error_message,
    back_button,
    color_picker_with_hex,
    handle_401,
    loading_row,
    make_notifier,
    run_action,
    sync_own_settings,
)

_log = logging.getLogger(__name__)

# Same two numbers throughout, chosen to look plausible on both a season and
# a whole-series axis without either bar reading as ~empty or ~full.
_PREVIEW_SEASON = 0.5
_PREVIEW_SHOW = 0.32

_STYLE_ICONS = {
    "rings": ft.Icons.DONUT_LARGE_OUTLINED,
    "capsule": ft.Icons.STACKED_BAR_CHART_OUTLINED,
    "chips": ft.Icons.PERCENT_OUTLINED,
}


# Size reason: over the limits until BACKLOG B38 splits it.
def home_progress_style_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=14,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    notify = make_notifier(page)

    def card(controls: list, title: str | None = None) -> ft.Container:
        rows = []
        if title:
            rows.append(ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY))
        rows.extend(controls)
        return ft.Container(
            content=ft.Column(rows, spacing=10),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=14,
        )

    def hero_preview(style: str, season_color: str, series_color: str) -> ft.Container:
        # The exact same renderer Home's real featured card uses, just fed
        # example data instead of a live item — a bespoke mockup here could
        # only ever approximate the real layout and silently drift from it
        # every time hero_card changes; this can't.
        return render_hero_card(
            api,
            _,
            title="Breaking Bad",
            meta_bits=["3×05", "Say My Name"],
            backdrop_url=None,
            poster_url=None,
            media_type="tv_show",
            is_favorite=False,
            style=style,
            season_progress=_PREVIEW_SEASON,
            show_progress=_PREVIEW_SHOW,
            season_color=season_color,
            series_color=series_color,
            status_color=accents(page)["yellow"],
            watch_label=_("Mark next episode watched"),
        )

    def row_preview(style: str, season_color: str, series_color: str) -> ft.Container:
        # Same renderer as Home's real "also in progress" row — see hero_preview.
        return render_continuing_row(
            api,
            title="Better Call Saul",
            meta="2×03 · Amarillo",
            poster_url=None,
            media_type="tv_show",
            is_favorite=False,
            style=style,
            season_progress=_PREVIEW_SEASON,
            show_progress=_PREVIEW_SHOW,
            season_color=season_color,
            series_color=series_color,
            watch_tooltip=_("Watched next episode"),
        )

    # Size reason: over the limits until BACKLOG B38 splits it.
    def fill(user: dict, palette: list[str]):  # noqa: C901, PLR0915 until BACKLOG B38 splits it
        premium = bool(user.get("is_premium"))
        current_style = user.get("home_progress_style", DEFAULT_PROGRESS_STYLE) if premium else DEFAULT_PROGRESS_STYLE
        # Live preview colors — always resolved (never None), unlike the raw
        # `home_season_color`/`home_series_color` a color_picker_with_hex is
        # handed below, which stays None until the account actually has an
        # override. Kept mutable (not plain locals) so pick_season/pick_
        # series can move them without a full fill() re-run — see those for
        # why a full re-run isn't used here.
        preview_colors = {
            "season": (user.get("home_season_color") if premium else None) or accents(page)["yellow"],
            "series": (user.get("home_series_color") if premium else None) or accents(page)["blue"],
        }
        # What the big preview shows right now. Starts on whatever's actually
        # the account default, but tapping a chip's body only moves this —
        # instantly, locally, no request — so browsing rings/capsule/chips
        # back and forth to compare them costs nothing. Setting the account
        # default is a separate, deliberate action (the radio dot on each
        # chip, not the chip itself) precisely so it doesn't fire on every
        # click made while just looking around.
        preview_style = {"key": current_style}

        def sync_and_refill(action):
            """Runs a PATCH `action` and re-renders straight from its
            response instead of `load()`-ing afterwards — every PATCH here
            (`/auth/profile`, `/premium/style`) already hands back the full
            updated user, and the palette these edits pick from never
            changes as a side effect of picking from it. A round-trip that
            re-fetches both anyway (GET /auth/me + GET /premium/palette) for
            information already sitting in the response is two requests
            this page doesn't need to make."""
            result = {}

            def do_action():
                result["user"] = action()

            def on_synced():
                api.cache_invalidate("home")
                sync_own_settings(page, result["user"])
                fill(result["user"], palette)

            run_action(
                page,
                api,
                do_action,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_synced,
            )

        def select_style(key: str):
            """Browsing only — moves the big preview, never the account."""
            preview_style["key"] = key
            render()

        def mark_default(key: str):
            """The one action that actually writes: the radio dot's, not the
            chip's. No-op if it's already the default so a stray extra tap
            can't fire a pointless PATCH."""
            if key == current_style:
                return
            preview_style["key"] = key
            sync_and_refill(lambda: api.update_profile(ProfileUpdate(home_progress_style=key)))

        def style_radio(key: str, is_default: bool, locked: bool) -> ft.Container:
            if locked:
                return ft.Container(
                    content=premium_icon(size=15),
                    on_click=lambda e: page.navigate("/premium"),
                    tooltip=_("Requires Premium"),
                )
            return ft.Container(
                content=ft.Icon(
                    ft.Icons.RADIO_BUTTON_CHECKED if is_default else ft.Icons.RADIO_BUTTON_UNCHECKED,
                    size=18,
                    color=ft.Colors.PRIMARY if is_default else ft.Colors.ON_SURFACE_VARIANT,
                ),
                on_click=None if is_default else (lambda e, k=key: mark_default(k)),
                tooltip=None if is_default else _("Set as default"),
            )

        def style_chip(key: str, spec: dict) -> ft.Container:
            previewing = key == preview_style["key"]
            locked = spec.get("premium") and not premium
            icon_color = ft.Colors.PRIMARY if previewing else ft.Colors.ON_SURFACE_VARIANT
            return ft.Container(
                content=ft.Stack(
                    [
                        # Icon+label centered on the whole button — padding
                        # lives on this inner Container (not the outer chip)
                        # so it can't push the radio badge below inward too;
                        # the badge sits flush in the chip's actual corner.
                        ft.Container(
                            content=ft.Column(
                                [
                                    ft.Icon(_STYLE_ICONS[key], size=22, color=icon_color),
                                    ft.Text(_(spec["label"]), size=11, weight=ft.FontWeight.W_600),
                                ],
                                spacing=6,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                tight=True,
                            ),
                            padding=ft.Padding(top=12, bottom=12, left=8, right=8),
                            alignment=ft.Alignment.CENTER,
                            expand=True,
                        ),
                        # The radio dot in the corner is the only thing that
                        # sets the account default — tapping the rest of the
                        # chip (below) only ever changes the preview, even
                        # for a locked style, so comparing all 3 (including
                        # ones you don't own yet) is always free to do.
                        ft.Container(content=style_radio(key, key == current_style, locked), top=3, right=3),
                    ],
                ),
                expand=True,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=12,
                on_click=lambda e, k=key: select_style(k),
                ink=True,
            )

        # Raw (nullable) stored values, mirroring what each picker was
        # handed as `current` — separate from preview_colors, which is
        # always resolved to a real color for the live preview. Only used
        # to roll a picker's own swatch ring / hex-active marker back via
        # its `set_value` if a PATCH fails.
        raw_colors = {
            "season": user.get("home_season_color") if premium else None,
            "series": user.get("home_series_color") if premium else None,
        }
        colors_pickers: dict[str, ft.Column] = {}

        # Size reason: over the limits until BACKLOG B38 splits it.
        def apply_color(key: str, api_field: str, default_key: str, color: str | None):
            """Moves the live preview and fires the PATCH in the background,
            instead of routing through sync_and_refill like mark_default
            does — a color change doesn't need anything back from the
            server (the palette it picks from never changes), so waiting on
            a round-trip before the swatch ring and previews move would
            only make picking a color feel slower than it has to. It would
            also force a full fill() re-run, which recreates every
            color_picker_with_hex from scratch — throwing away the very
            state (which swatch/hex-field is "active") this optimistic
            update exists to preserve across picks.

            Calls `recolor_preview()` rather than `update_preview()`/
            `render()` — both of those rebuild the preview cards (or the
            whole page) from scratch on every pick; see `preview_cards`'s
            comment above for why a color-only change only ever needs to
            move the existing cards' own progress-indicator colors."""
            previous_raw = raw_colors[key]
            previous_preview = preview_colors[key]
            raw_colors[key] = color
            preview_colors[key] = color or accents(page)[default_key]
            recolor_preview()
            result = {}

            def do_action():
                result["user"] = api.update_premium_style(PremiumStyle(**{api_field: color}))

            def on_synced():
                api.cache_invalidate("home")
                sync_own_settings(page, result["user"])

            run_action(
                page,
                api,
                do_action,
                on_error=lambda msg: revert_color(key, previous_raw, previous_preview, msg),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_synced,
            )

        # Size reason: over the limits until BACKLOG B38 splits it.
        def revert_color(key: str, previous_raw: str | None, previous_preview: str, msg: str):
            raw_colors[key] = previous_raw
            preview_colors[key] = previous_preview
            colors_pickers[key].data["set_value"](previous_raw)
            recolor_preview()
            notify(msg, error=True)

        def pick_season(color):
            apply_color("season", "home_season_color", "yellow", color)

        def pick_series(color):
            apply_color("series", "home_series_color", "blue", color)

        if premium:
            colors_pickers["season"] = color_picker_with_hex(
                page,
                _("Season progress color"),
                palette,
                user.get("home_season_color"),
                pick_season,
                default_color=accents(page)["yellow"],
            )
            colors_pickers["series"] = color_picker_with_hex(
                page,
                _("Series progress color"),
                palette,
                user.get("home_series_color"),
                pick_series,
                default_color=accents(page)["blue"],
            )
            colors_controls = [colors_pickers["season"], colors_pickers["series"]]
        else:
            colors_controls = [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCK_OUTLINE, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            _("Custom colors are a Premium feature."),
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
            ]

        # Built once and never reconstructed: on a color-only pick,
        # `apply_color` below only ever reassigns `preview_column.controls`
        # in place and leaves this exact `ft.Container` sitting untouched at
        # `content.controls[3]` for the rest of the page's life. Rebuilding
        # it (a fresh `card(colors_controls, ...)` wrapper every render, as
        # this used to do) reparented the *same* season/series picker
        # objects into a brand-new sibling on every single swatch click —
        # harmless on the Python side, but the live app still showed the
        # hex field's text flip to whatever preset was just clicked
        # (screenshot-confirmed, see TODO.md), a Flutter-side
        # reconciliation artifact triggered by that churn even though no
        # Python code path ever wrote to the field. Never reconstructing
        # this container removes the churn instead of chasing the artifact.
        colors_card = card(colors_controls, title=_("Colors"))
        preview_column = ft.Column(spacing=10)
        # The two cards currently sitting in `preview_column`, kept around so
        # `recolor_preview()` can reach each one's `set_progress_colors()`
        # hook (see `render_hero_card`/`render_continuing_row` in
        # home_view.py) instead of asking `update_preview()` to rebuild the
        # whole card — poster art, gradient, title/meta text and all — for
        # what's only ever a color change. A full rebuild here was the other
        # half of the same problem `colors_card` above already fixed:
        # tearing down and remounting a big chunk of the page on every
        # single swatch/hex-dot click, which both felt like the screen was
        # reloading and was itself plausibly still enough churn to trip the
        # Flutter-side artifact the hex field was showing (TODO.md).
        preview_cards: dict[str, ft.Container] = {}

        def update_preview():
            """Full (re)build — style actually changed, or this is the
            first render, so there's no existing card to just recolor."""
            style = preview_style["key"]
            preview_cards["hero"] = hero_preview(style, preview_colors["season"], preview_colors["series"])
            preview_cards["row"] = row_preview(style, preview_colors["season"], preview_colors["series"])
            preview_column.controls = [preview_cards["hero"], preview_cards["row"]]

        def recolor_preview():
            """Color-only change — same style, same cards, just the
            progress indicator's own colors move in place."""
            for c in preview_cards.values():
                c.data["set_progress_colors"](preview_colors["season"], preview_colors["series"])
            page.update()

        def render():
            update_preview()
            content.controls = [
                ft.Text(
                    _("Choose how season and series progress show up on Home."),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Row(
                    [style_chip(k, v) for k, v in PROGRESS_STYLES.items()],
                    spacing=10,
                ),
                preview_column,
                colors_card,
            ]
            page.update()

        render()

    def load():
        try:
            user = api.me()
            palette = api.premium_palette() if user.get("is_premium") else []
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(api_error_message(err, _), color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception as err:
            content.controls = [ft.Text(api_error_message(err, _), color=ft.Colors.ERROR)]
            page.update()
            return
        fill(user, palette)

    view = ft.View(
        route="/home-progress-style",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Home progress style")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
