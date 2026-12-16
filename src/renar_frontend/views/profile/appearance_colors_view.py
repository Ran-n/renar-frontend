#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/05 13:21:18.423341
Revised: 2026/12/14 18:49:46.568796

Appearance colors: Library's per-status accent colors and the Upcoming
screen's countdown pill color, switched between via an in-page tab bar.
Home's progress style (+ its own season/series colors) is a separate
destination (home_progress_style_view.py) — it's a style *choice*, not just
a color, so it doesn't belong lumped in with these two color-only pickers.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B37, lands.

import logging

import flet as ft

from api_client import ApiClient, ApiError
from api_params import PremiumStyle
from branding import needs_halo, premium_icon
from branding.text_colors import text_primary
from branding.themes import accents, themed_view
from i18n import tr
from media_labels import STATUS_VALUES, status_label
from views.home.upcoming_view import _countdown
from views.library.library_view import STATUS_ACCENTS
from views.load_failure import failure_with_retry
from views.single_action import SingleAction
from views.ui import (
    api_error_message,
    back_button,
    color_picker_with_hex,
    countdown_pill,
    handle_401,
    loading_row,
    make_notifier,
    sync_own_settings,
    synced_color_swatch_row,
)

_log = logging.getLogger(__name__)

# (tier key, days_until, translated label) — one example per countdown tier,
# real `_countdown()` output so this preview can't drift from what Upcoming
# actually renders. All four tiers are independently color-customizable.
_PILL_EXAMPLES = (
    ("urgent", 0, "Today"),
    ("soon", 3, "This week"),
    ("later", 14, "Weeks out"),
    ("past", -2, "A few days ago"),
)


def _remember(saved: dict, key: str, color: str | None) -> None:
    """Record `color` as the confirmed value of `key`; None means the colour was cleared."""
    if color is None:
        saved.pop(key, None)
    else:
        saved[key] = color


# the Status / Pill colors tab last open, kept per account across runs
_TAB_KEY = "renar.appearance.tab"


def _tab_key(user_id: int | None) -> str:
    return f"{_TAB_KEY}.{user_id}" if user_id is not None else _TAB_KEY


async def save_appearance_tab(api: ApiClient, index: int) -> None:
    try:
        await ft.SharedPreferences().set(_tab_key(api.user_id), index)
    except Exception:
        # the tab still switches this session; it just won't be remembered
        _log.warning("could not save the colors tab", exc_info=True)


async def load_appearance_tab(api: ApiClient) -> int | None:
    try:
        return await ft.SharedPreferences().get(_tab_key(api.user_id))
    except Exception:
        _log.warning("could not read the saved colors tab — using the default", exc_info=True)
        return None


# Size reason: over the limits until BACKLOG B37 splits it.
def appearance_colors_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    status_content = ft.Column(
        scroll=ft.ScrollMode.AUTO, expand=True, spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )
    pill_content = ft.Column(
        scroll=ft.ScrollMode.AUTO, expand=True, spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )
    notify = make_notifier(page)
    # one pick saves at a time, for both the status and the countdown colors: a pick while another saves is refused
    saving = SingleAction(page, api, lambda msg: notify(msg, error=True))

    def refuse(set_value, shown: str | None) -> None:
        """A pick while another is saving: the picker goes back to the colour its row shows (the one being saved
        if it is that row's own save, else the saved one), and the user is told why."""
        set_value(shown)
        notify(_("Still saving the last change."), error=True)
        page.update()

    def card(controls: list, title: str) -> ft.Container:
        rows = [ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary())]
        rows.extend(controls)
        return ft.Container(
            content=ft.Column(rows, spacing=10),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=14,
        )

    # ---------- status colors tab ----------

    def mini_card(color: str) -> ft.Container:
        """Small stand-in for a Library poster tile, scaled down — same
        gradient + bottom accent bar as the real card in library_view.py's
        media_tile, so the swatch a user picks here reads exactly like it
        will on the actual grid instead of as an abstract color dot."""
        return ft.Container(
            width=42,
            height=60,
            border_radius=6,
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

    # Size reason: over the limits until BACKLOG B37 splits it.
    def status_row(
        status: str,
        current: str | None,
        default_color: str,
        palette: list[str],
        on_pick,
        locked: bool = False,
    ) -> ft.Container:
        """Built on `synced_color_swatch_row` (see its docstring): a preset
        click never overwrites what's typed into the hex field, and the
        mini-card preview / swatch ring / hex-field active marker all move
        in place on either kind of pick, without needing the caller to
        rebuild this row. Only the mini-card preview is specific to this
        row — everything else is the shared picker."""
        if locked:
            header = [
                mini_card(default_color),
                ft.Text(_(status_label(status)), size=13, weight=ft.FontWeight.W_600, expand=True),
                premium_icon(size=16),
            ]
            return ft.Container(
                content=ft.Column([ft.Row(header, spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)]),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=12,
                padding=14,
                opacity=0.75,
                on_click=lambda e: page.navigate("/premium"),
                ink=True,
            )

        preview = ft.Container(content=mini_card(current or default_color))

        def move_preview(color: str | None):
            preview.content = mini_card(color or default_color)

        swatch_row = synced_color_swatch_row(
            page,
            palette,
            current,
            on_pick,
            size=30,
            default_color=default_color,
            key_prefix=f"status:{status}",
            on_change=move_preview,
        )

        header = [
            preview,
            ft.Text(_(status_label(status)), size=13, weight=ft.FontWeight.W_600, expand=True),
            ft.Container(),
        ]
        row = ft.Container(
            content=ft.Column(
                [ft.Row(header, spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER), swatch_row], spacing=8
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=14,
        )
        row.data = {"set_value": swatch_row.data["set_value"]}
        return row

    # Size reason: over the limits until BACKLOG B37 splits it.
    def fill_status(user: dict, palette: list[str]):  # noqa: PLR0915 until BACKLOG B37 splits it
        premium = bool(user.get("is_premium"))
        stored = dict((user.get("status_colors") or {}) if premium else {})
        saved_status = dict(stored)  # the colours the server has confirmed: a failed pick goes back to these
        theme_accents = accents(page)
        status_rows: dict[str, ft.Container] = {}

        def pick(status: str, color: str | None):
            if saving.busy:
                # stored holds this row's in-flight colour while its own save runs, else the saved one
                refuse(status_rows[status].data["set_value"], stored.get(status))
                return
            # nothing to invalidate: Library re-fetches the user's own
            # status_colors fresh every time the view is (re)built, since
            # colors aren't part of the cached media-list payload. No full
            # reload here either — see color_picker_with_hex/apply_tier in
            # fill_pill for why an optimistic update beats waiting on the
            # PATCH before anything moves.
            if color is None:
                stored.pop(status, None)
            else:
                stored[status] = color
            page.update()
            result = {}

            def do_pick():
                result["user"] = api.update_premium_style(PremiumStyle(status_colors={status: color}))

            def confirm():
                _remember(saved_status, status, color)
                sync_own_settings(page, result["user"])

            saving.run(do_pick, on_success=confirm, on_error=lambda msg: revert(status, msg))

        def revert(status: str, msg: str):
            value = saved_status.get(status)
            if value is None:
                stored.pop(status, None)
            else:
                stored[status] = value
            status_rows[status].data["set_value"](value)
            page.update()
            notify(msg, error=True)

        if premium:
            for s in STATUS_VALUES:
                status_rows[s] = status_row(
                    s,
                    stored.get(s),
                    theme_accents[STATUS_ACCENTS[s]],
                    palette,
                    lambda c, s=s: pick(s, c),
                )
            rows = [status_rows[s] for s in STATUS_VALUES]
            status_content.controls = [
                ft.Text(
                    _("Choose an accent color for each status. It shows up as the badge bar on Library cards."),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                *rows,
            ]
        else:
            status_content.controls = [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCK_OUTLINE, size=16, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            _("Custom status colors are a Premium feature."),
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
                *[status_row(s, None, theme_accents[STATUS_ACCENTS[s]], [], None, locked=True) for s in STATUS_VALUES],
            ]

    # ---------- pill colors tab ----------

    # tier key -> label (translated at use time) for the per-tier pickers below
    _TIER_LABELS = {
        "urgent": _("Today / tomorrow"),
        "soon": _("This week"),
        "later": _("Later"),
        "past": _("Past"),
    }
    # matches _countdown()'s own fallback per tier, so the "no override"
    # swatch shows exactly the color a tier renders with when unset.
    _TIER_DEFAULT_COLOR = {
        "urgent": ft.Colors.PRIMARY,
        "soon": ft.Colors.SECONDARY,
        "later": ft.Colors.ON_SURFACE_VARIANT,
        "past": ft.Colors.ON_SURFACE_VARIANT,
    }

    def pill_examples(colors: dict[str, str] | None) -> ft.Row:
        """One example pill per countdown tier, real `_countdown()` output so
        this preview can't drift from what Upcoming actually renders — shows
        all four tiers' current colors side by side."""
        cols = []
        for _tier, days, caption in _PILL_EXAMPLES:
            label, color = _countdown(days, _, colors)
            cols.append(
                ft.Column(
                    [countdown_pill(label, color), ft.Text(_(caption), size=10, color=ft.Colors.ON_SURFACE_VARIANT)],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return ft.Row(cols, spacing=10, wrap=True, run_spacing=10)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def fill_pill(user: dict, palette: list[str]):  # noqa: C901, PLR0915 until BACKLOG B37 splits it
        premium = bool(user.get("is_premium"))
        countdown_colors = dict((user.get("countdown_colors") or {}) if premium else {})
        saved_tiers = dict(countdown_colors)  # the colours the server has confirmed: a failed pick goes back to these

        # Holds just `pill_examples()` — built once and never reconstructed,
        # same as `examples_holder`'s sibling pickers below. `apply_tier`
        # only ever reassigns `.content` here and calls `page.update()`,
        # never touching `pill_card`'s own `ft.Container` (see its comment
        # below for why: rebuilding that wrapper on every pick was the
        # actual cause of a confirmed hex-field rendering bug, tracked in
        # TODO.md, on the visually identical home_progress_style_
        # view.py picker — not any Python write to the field).
        examples_holder = ft.Container()

        def update_examples():
            examples_holder.content = pill_examples(countdown_colors)

        def apply_tier(tier: str, color: str | None):
            if saving.busy:
                # countdown_colors holds this tier's in-flight colour while its own save runs, else the saved one
                refuse(pickers[tier].data["set_value"], countdown_colors.get(tier))
                return
            """Moves the pill preview and the picker's own swatch/hex-field
            state instantly, and fires the PATCH in the background — a
            color pick doesn't need anything back from the server, so
            waiting on a round-trip (and re-running load(), which would
            recreate every color_picker_with_hex from scratch) before
            anything visibly moves would only make picking a color feel
            slower than it has to, on top of throwing away which
            swatch/hex-field each picker currently has marked active."""
            if color is None:
                countdown_colors.pop(tier, None)
            else:
                countdown_colors[tier] = color
            update_examples()
            page.update()
            result = {}

            def do_pick():
                result["user"] = api.update_premium_style(PremiumStyle(countdown_colors={tier: color}))

            def confirm():
                _remember(saved_tiers, tier, color)
                sync_own_settings(page, result["user"])

            saving.run(do_pick, on_success=confirm, on_error=lambda msg: revert_tier(tier, msg))

        def revert_tier(tier: str, msg: str):
            value = saved_tiers.get(tier)
            if value is None:
                countdown_colors.pop(tier, None)
            else:
                countdown_colors[tier] = value
            pickers[tier].data["set_value"](value)
            update_examples()
            page.update()
            notify(msg, error=True)

        if premium:
            pickers = {
                tier: color_picker_with_hex(
                    page,
                    _TIER_LABELS[tier],
                    palette,
                    countdown_colors.get(tier),
                    lambda c, tier=tier: apply_tier(tier, c),
                    default_color=_TIER_DEFAULT_COLOR[tier],
                    key_prefix=f"pill:{tier}",
                )
                for tier, _days, _caption in _PILL_EXAMPLES
            }
        else:
            pickers = None

        update_examples()
        if premium:
            pill_controls = [examples_holder] + list(pickers.values())
        else:
            pill_controls = [
                examples_holder,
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

        # Built once, same reasoning as `examples_holder` above — never
        # reconstructed by `apply_tier`/`revert_tier` on a color pick.
        pill_card = card(pill_controls, title=_("Countdown pill"))

        def render_pill():
            pill_hint = _(
                "Choose a color for each countdown tier on Upcoming — today/tomorrow, this week, later, and past."
            )
            pill_content.controls = [
                ft.Text(pill_hint, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                pill_card,
            ]
            page.update()

        render_pill()

    # ---------- shared load ----------

    def retry() -> None:
        status_content.controls = [loading_row(page)]
        pill_content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def show_load_failure(message: str) -> None:
        # one error line per tab, each with its own "Try again"; only the visible tab is on screen
        status_content.controls = [failure_with_retry(page, message, retry)]
        pill_content.controls = [failure_with_retry(page, message, retry)]
        page.update()

    def load():
        try:
            user = api.me()
            palette = api.premium_palette() if user.get("is_premium") else []
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            show_load_failure(api_error_message(err, _))
            return
        fill_status(user, palette)
        fill_pill(user, palette)
        page.update()

    tab_body = ft.Container(content=status_content, expand=True)

    def on_tab_change(e: ft.ControlEvent):
        page.run_task(save_appearance_tab, api, e.control.selected_index)
        tab_body.content = status_content if e.control.selected_index == 0 else pill_content
        page.update()

    async def restore_tab():
        if await load_appearance_tab(api) == 1:
            tabs.selected_index = 1
            tab_body.content = pill_content
            page.update()

    tabs = ft.Tabs(
        length=2,
        selected_index=0,
        on_change=on_tab_change,
        content=ft.TabBar(
            tabs=[
                ft.Tab(label=_("Status colors"), icon=ft.Icons.COLOR_LENS_OUTLINED),
                ft.Tab(label=_("Pill colors"), icon=ft.Icons.LABEL_OUTLINED),
            ]
        ),
    )

    view = themed_view(
        page,
        route="/appearance-colors",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Colors & styles")),
        ),
        controls=[tabs, ft.Container(content=tab_body, expand=True, padding=16)],
    )
    status_content.controls = [loading_row(page)]
    page.run_thread(load)
    page.run_task(restore_tab)
    return view
