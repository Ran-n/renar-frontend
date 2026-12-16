#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/05 13:47:01.453992
Revised: 2026/12/14 04:43:09.454256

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
from collections.abc import Callable

import flet as ft

from api_client import ApiClient, ApiError
from api_params import PremiumStyle, ProfileUpdate
from branding import premium_icon
from branding.text_colors import text_primary
from branding.themes import DEFAULT_PROGRESS_STYLE, PROGRESS_STYLES, accents, themed_view
from i18n import tr
from views.home.home_view import render_continuing_row, render_hero_card
from views.home.newest_save import Done, NewestSave
from views.load_failure import failure_with_retry
from views.ui import (
    api_error_message,
    back_button,
    color_picker_with_hex,
    handle_401,
    loading_row,
    make_notifier,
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


def _colour_sender(api: ApiClient, api_field: str):
    """The PATCH of one progress colour: ``api_field`` is "home_season_color" or "home_series_color"."""
    return lambda color: api.update_premium_style(PremiumStyle(**{api_field: color}))


def _take_stored(saves: dict[str, NewestSave], stored: dict[str, object]) -> None:
    """Each setting's stored value (from a fill) becomes its save's confirmed value; a save with a request on its way
    keeps its state, and that request's answer sets it."""
    for key, value in stored.items():
        saves[key].reset_to(value)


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
    # Built with the view, not per fill(): a style answer re-runs fill(), and new saves there would drop the
    # in-flight guard. `screen` holds the revert of the fill on screen, so a late colour answer lands on it.
    saves: dict[str, NewestSave] = {}  # "style", "season", "series"
    screen: dict[str, Callable[[str, str], None]] = {}

    def colour_done(key: str, default_key: str) -> Done:
        def done(user: object, error: str | None, newest: bool) -> None:
            if error is not None:
                notify(error, error=True)
                if newest:
                    screen["revert"](key, default_key)
                return
            if newest:
                api.cache_invalidate("home")
                sync_own_settings(page, user)

        return done

    def card(controls: list, title: str | None = None) -> ft.Container:
        rows = []
        if title:
            rows.append(ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary()))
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
        # "default" is the account default the radio dots show: the stored style, moved only by a
        # save's answer (a failed newest save puts back the one the server holds, see revert_style).
        preview_style = {"key": current_style, "default": current_style}

        def style_settled(user: object, error: str | None, newest: bool) -> None:
            """The newest style choice's answer re-renders straight from the response (`/auth/profile` hands back the
            full updated user), instead of `load()`-ing afterwards: the palette never changes as a side effect."""
            if error is not None:
                notify(error, error=True)
                if newest:
                    revert_style()
            elif newest:
                api.cache_invalidate("home")
                sync_own_settings(page, user)
                fill(user, palette)

        def revert_style() -> None:
            """Shows the style the server holds (its last answer) after a failed save of the newest choice: the preview,
            the chip highlight and the radio dot all go back to it."""
            stored = saves["style"].confirmed
            preview_style["default"] = stored
            preview_style["key"] = stored
            render()

        def select_style(key: str):
            """Browsing only — moves the big preview, never the account."""
            preview_style["key"] = key
            render()

        def mark_default(key: str):
            """The one action that actually writes: the radio dot's, not the
            chip's. A choice already the newest (the default, or the one on its way) is not sent again."""
            preview_style["key"] = key
            saves["style"].choose(key, style_settled)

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
                        ft.Container(content=style_radio(key, key == preview_style["default"], locked), top=3, right=3),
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
        if not saves:  # the first fill only: later fills keep the saves and their in-flight state
            saves["style"] = NewestSave(
                page,
                api,
                lambda key: api.update_profile(ProfileUpdate(home_progress_style=key)),
                initial=current_style,
            )
            saves["season"] = NewestSave(
                page, api, _colour_sender(api, "home_season_color"), initial=raw_colors["season"]
            )
            saves["series"] = NewestSave(
                page, api, _colour_sender(api, "home_series_color"), initial=raw_colors["series"]
            )

        # the reload's stored values are what a failed save goes back to, even when the account changed elsewhere
        _take_stored(saves, {"style": current_style, "season": raw_colors["season"], "series": raw_colors["series"]})

        def apply_color(key: str, default_key: str, color: str | None):
            """Moves the live preview and fires the PATCH in the background,
            instead of waiting for the server like mark_default does — a
            color change doesn't need anything back from the server (the
            palette it picks from never changes), so waiting on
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
            raw_colors[key] = color
            preview_colors[key] = color or accents(page)[default_key]
            recolor_preview()
            saves[key].choose(color, colour_done(key, default_key))

        def revert_color(key: str, default_key: str) -> None:
            """Shows the colour the server holds (its last answer) after a failed save of the newest pick."""
            stored = saves[key].confirmed
            raw_colors[key] = stored
            preview_colors[key] = stored or accents(page)[default_key]
            colors_pickers[key].data["set_value"](stored)
            recolor_preview()

        def pick_season(color):
            apply_color("season", "yellow", color)

        def pick_series(color):
            apply_color("series", "blue", color)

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

        screen["revert"] = revert_color  # the fill on screen: a late colour answer reverts this one's picker
        render()

    def retry() -> None:
        content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def load():
        try:
            user = api.me()
            palette = api.premium_palette() if user.get("is_premium") else []
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            content.controls = [failure_with_retry(page, api_error_message(err, _), retry)]  # logs it once
            page.update()
            return
        fill(user, palette)

    view = themed_view(
        page,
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
