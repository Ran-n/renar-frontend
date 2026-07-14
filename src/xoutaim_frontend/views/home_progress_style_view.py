#!/usr/bin/env python3
"""
Home progress style: pick how the per-item progress indicator on Home looks
(rings / capsule bar / percent chips), with a live preview of both the hero
card and the compact row for every option. Premium also unlocks custom
colors for the two values (season progress, series progress), picked here
too instead of being split off onto a separate page.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError
from branding import premium_icon
from i18n import tr
from themes import DEFAULT_PROGRESS_STYLE, PROGRESS_STYLES, accents
from views.home_view import progress_control
from views.ui import handle_401, loading_row, make_notifier, run_action

_log = logging.getLogger(__name__)

# Same two numbers throughout, chosen to look plausible on both a season and
# a whole-series axis without either bar reading as ~empty or ~full.
_PREVIEW_SEASON = 0.5
_PREVIEW_SHOW = 0.32


def home_progress_style_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=14)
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

    def swatch(color: str | None, selected: bool, on_pick, enabled: bool) -> ft.Container:
        inner = None if color else ft.Icon(ft.Icons.BLOCK, size=16, color=ft.Colors.ON_SURFACE_VARIANT)
        return ft.Container(
            content=inner,
            width=32,
            height=32,
            border_radius=16,
            bgcolor=color,
            border=ft.Border.all(3, ft.Colors.ON_SURFACE) if selected else ft.Border.all(1, ft.Colors.OUTLINE),
            on_click=(lambda e, c=color: on_pick(c)) if enabled else None,
            opacity=1.0 if enabled else 0.4,
            ink=enabled,
        )

    def color_picker(label: str, palette: list[str], current: str | None, on_pick) -> ft.Column:
        return ft.Column(
            [
                ft.Text(label, size=13, weight=ft.FontWeight.W_500),
                ft.Row(
                    [swatch(None, current is None, on_pick, True)]
                    + [swatch(c, c == current, on_pick, True) for c in palette],
                    wrap=True,
                    spacing=8,
                    run_spacing=8,
                ),
            ],
            spacing=6,
        )

    def hero_preview(style: str, season_color: str, series_color: str) -> ft.Container:
        ctrl = progress_control(style, _PREVIEW_SEASON, _PREVIEW_SHOW, season_color, series_color, context="hero")
        badge = ctrl if style == "rings" else None
        strip = ctrl if style != "rings" else None
        return ft.Container(
            height=96,
            border_radius=12,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Stack(
                [
                    ft.Container(
                        gradient=ft.LinearGradient(
                            begin=ft.Alignment.TOP_LEFT,
                            end=ft.Alignment.BOTTOM_RIGHT,
                            colors=["#3a2f1f", "#7a4630"],
                        ),
                        top=0,
                        left=0,
                        right=0,
                        bottom=0,
                    ),
                    ft.Container(content=badge, top=10, left=10) if badge is not None else ft.Container(),
                    ft.Container(
                        left=12,
                        right=12,
                        bottom=10,
                        content=ft.Column(
                            [
                                ft.Text("Breaking Bad", size=13, weight=ft.FontWeight.W_800, color=ft.Colors.WHITE),
                                ft.Text("3×05 · Say My Name", size=11, color=ft.Colors.WHITE_70),
                                ft.Container(content=strip, padding=ft.Padding(top=4))
                                if strip is not None
                                else ft.Container(),
                            ],
                            spacing=2,
                            tight=True,
                        ),
                    ),
                ],
                expand=True,
            ),
        )

    def row_preview(style: str, season_color: str, series_color: str) -> ft.Container:
        ctrl = progress_control(style, _PREVIEW_SEASON, _PREVIEW_SHOW, season_color, series_color, context="row")
        row_children: list[ft.Control] = [
            ft.Container(width=32, height=42, border_radius=6, bgcolor=ft.Colors.OUTLINE_VARIANT)
        ]
        body: list[ft.Control] = [
            ft.Text("Better Call Saul", size=12, weight=ft.FontWeight.W_600),
            ft.Text("2×03 · Amarillo", size=10, color=ft.Colors.ON_SURFACE_VARIANT),
        ]
        if style == "rings":
            if ctrl is not None:
                row_children.append(ctrl)
        elif ctrl is not None:
            body.append(ft.Container(content=ctrl, padding=ft.Padding(top=4)))
        row_children.append(ft.Column(body, spacing=1, expand=True))
        return ft.Container(
            content=ft.Row(row_children, spacing=8),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            border_radius=8,
            padding=8,
        )

    def fill(user: dict, palette: list[str]):
        premium = bool(user.get("is_premium"))
        current_style = user.get("home_progress_style", DEFAULT_PROGRESS_STYLE) if premium else DEFAULT_PROGRESS_STYLE
        season_color = (user.get("home_season_color") if premium else None) or accents(page)["yellow"]
        series_color = (user.get("home_series_color") if premium else None) or accents(page)["blue"]

        def choose_style(key: str):
            if key == current_style:
                return

            def on_synced():
                api.cache_invalidate("home")
                load()

            run_action(
                page,
                api,
                lambda: api.update_profile(home_progress_style=key),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_synced,
            )

        def style_option(key: str, spec: dict) -> ft.Container:
            selected = key == current_style
            locked = spec.get("premium") and not premium
            # locked previews use the free defaults, not colors the user can't apply
            preview_season = season_color if not locked else accents(page)["yellow"]
            preview_series = series_color if not locked else accents(page)["blue"]
            if locked:
                trailing = premium_icon(size=18)
            elif selected:
                trailing = ft.Icon(ft.Icons.CHECK_CIRCLE, size=20, color=ft.Colors.PRIMARY)
            else:
                trailing = ft.Icon(ft.Icons.RADIO_BUTTON_UNCHECKED, size=20, color=ft.Colors.ON_SURFACE_VARIANT)
            return ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(_(spec["label"]), size=14, weight=ft.FontWeight.W_700, expand=True),
                                trailing,
                            ],
                        ),
                        hero_preview(key, preview_season, preview_series),
                        row_preview(key, preview_season, preview_series),
                    ],
                    spacing=8,
                ),
                bgcolor=(
                    ft.Colors.with_opacity(0.12, ft.Colors.PRIMARY)
                    if selected
                    else ft.Colors.SURFACE_CONTAINER_HIGHEST
                ),
                border=ft.Border.all(2, ft.Colors.PRIMARY) if selected else None,
                border_radius=14,
                padding=12,
                on_click=(lambda e: page.navigate("/premium")) if locked else (lambda e, k=key: choose_style(k)),
                ink=True,
                opacity=1.0 if not locked else 0.75,
                tooltip=_("Requires Premium") if locked else None,
            )

        options = [style_option(k, v) for k, v in PROGRESS_STYLES.items()]

        def pick_season(color):
            def on_synced():
                api.cache_invalidate("home")
                load()

            run_action(
                page,
                api,
                lambda: api.update_premium_style(home_season_color=color),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_synced,
            )

        def pick_series(color):
            def on_synced():
                api.cache_invalidate("home")
                load()

            run_action(
                page,
                api,
                lambda: api.update_premium_style(home_series_color=color),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_synced,
            )

        if premium:
            colors_controls = [
                color_picker(_("Season progress color"), palette, user.get("home_season_color"), pick_season),
                color_picker(_("Series progress color"), palette, user.get("home_series_color"), pick_series),
            ]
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

        content.controls = [
            ft.Text(
                _("Choose how season and series progress show up on Home."),
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            *options,
            card(colors_controls, title=_("Colors")),
        ]
        page.update()

    def load():
        try:
            user = api.me()
            palette = api.premium_palette() if user.get("is_premium") else []
        except ApiError as err:
            if handle_401(page, api, err):
                return
            content.controls = [ft.Text(err.detail, color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            _log.warning("home progress style page load failed", exc_info=True)
            content.controls = [ft.Text(_("Cannot reach server"), color=ft.Colors.ERROR)]
            page.update()
            return
        fill(user, palette)

    view = ft.View(
        route="/home-progress-style",
        appbar=ft.AppBar(
            leading=ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: page.navigate("/profile")),
            title=ft.Text(_("Home progress style")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row()]
    page.run_thread(load)
    return view
