#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/10 18:25:42.810938
Revised: 2026/12/14 18:49:46.028588

Premium settings: subscription status, live style preview, the ring/name
color pickers (palette comes from the server) and the verified-badge
request flow.

Free accounts see everything, dimmed and locked — the backend enforces the
gate; this page just mirrors it and explains what premium unlocks.
"""

import base64
import logging

import flet as ft

from api_client import ApiClient, ApiError, submit_all
from api_params import PremiumStyle, ProfileUpdate
from branding import avatar, badge_icon, display_user, premium_icon, username_controls
from branding.text_colors import page_text_shade, text_primary
from branding.themes import themed_view
from i18n import tr
from media_labels import format_moment_day
from views.image_position_dialog import open_position_dialog
from views.load_failure import failure_with_retry
from views.single_action import SingleAction
from views.ui import (
    api_error_message,
    back_button,
    handle_401,
    image_file_picker,
    loading_row,
    make_notifier,
    run_action,
    sync_own_settings,
)

BACKGROUND_ASPECT = 1280 / 480  # matches BACKGROUND_MAX in the backend's auth router

_log = logging.getLogger(__name__)


# Size reason: over the limits until BACKLOG B62 splits it.
def premium_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B62 splits it
    _ = tr(page)
    content = ft.Column(
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=12,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    notify = make_notifier(page)
    saving = SingleAction(page, api, lambda msg: notify(msg, error=True))

    def save_style(style: PremiumStyle) -> None:
        # a refused tap changes nothing on screen (the swatch only moves on the reload after a save), so it is said here
        if saving.busy:
            notify(_("Still saving the last change."), error=True)
            return
        saving.run(lambda: api.update_premium_style(style), load)

    # Background image upload — created at view level so the FilePicker is not
    # re-instantiated on every fill() call (e.g. after a reload triggered by
    # on_success=load).  apply_background references load by name; Python
    # resolves it in the enclosing scope at call-time, after load is defined.
    bg_status = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    def set_bg_status(msg: str, error: bool = False) -> None:
        bg_status.value = msg
        bg_status.color = page_text_shade(page, "error", ft.Colors.ERROR) if error else ft.Colors.ON_SURFACE_VARIANT
        page.update()

    # one background is applied at a time: a second upload while one is applying is refused, not sent on top of it
    background_once = SingleAction(page, api, lambda msg: set_bg_status(msg, error=True))

    def apply_background(raw: bytes, crop: dict | None) -> None:
        if background_once.busy:
            notify(_("An image is still being applied."), error=True)  # the upload in progress keeps the status line
            return
        set_bg_status(_("Applying…"))
        background_once.run(
            lambda: api.update_profile(
                ProfileUpdate(background_b64=base64.b64encode(raw).decode(), background_crop=crop)
            ),
            on_success=load,
        )

    def position_background(raw: bytes) -> None:
        open_position_dialog(page, raw, aspect=BACKGROUND_ASPECT, on_confirm=apply_background, _=_, avatar_overlay=True)

    pick_bg = image_file_picker(page, position_background, set_bg_status, _)

    def card(controls: list, title: str) -> ft.Container:
        rows = [ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary())]
        rows.extend(controls)
        return ft.Container(
            content=ft.Column(rows, spacing=10),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=14,
        )

    # Size reason: over the limits until BACKLOG B62 splits it.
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
            opacity=1.0 if enabled else 0.4,  # locked pickers must look locked
            ink=enabled,
        )

    # Size reason: over the limits until BACKLOG B62 splits it.
    def color_picker(label: str, palette: list[str], current: str | None, on_pick, enabled: bool) -> ft.Column:
        return ft.Column(
            [
                ft.Text(label, size=13, weight=ft.FontWeight.W_500),
                ft.Row(
                    [swatch(None, current is None, on_pick, enabled)]
                    + [swatch(c, c == current, on_pick, enabled) for c in palette],
                    wrap=True,
                    spacing=8,
                    run_spacing=8,
                ),
            ],
            spacing=6,
        )

    # Size reason: over the limits until BACKLOG B62 splits it.
    def fill(user: dict, palette: list[str]):  # noqa: PLR0914, PLR0915 until BACKLOG B62 splits it
        premium = bool(user.get("is_premium"))
        bg_status.value = ""  # clear any upload status from a previous interaction

        # a swatch has no disabled state to show it is busy: save_style refuses a second tap while one is saving
        def pick_ring(color):
            save_style(PremiumStyle(ring_color=color))

        def pick_name(color):
            save_style(PremiumStyle(name_color=color))

        # ---- status ----
        if premium:
            until = user.get("premium_until")
            status_text = _("Active until {date}").format(date=format_moment_day(until, _)) if until else _("Premium")
            status_icon = badge_icon({"badge": "premium"}, size=22, _=_)
        else:
            status_text = _("Not active")
            status_icon = premium_icon(size=22, tooltip=_("Premium"))
            status_icon.opacity = 0.4  # locked features must look locked

        # what premium actually does — kept 1:1 with every require_premium gate
        # in the backend (style/background/verification have cards below;
        # themes, progress style, episode label, status colors and ranking
        # are edited from the Profile and Stats pages; custom posters,
        # backdrops and episode stills are edited from the title/episode
        # pages), so this list never promises something the account can't
        # back up. The one exception is priority processing (users/
        # export_queue.py): every account can request a data export for
        # free, premium just gets dequeued first — never a way to withhold
        # a free feature, only to process it faster.
        benefits = [
            (ft.Icons.WORKSPACE_PREMIUM, _("Premium badge next to your name")),
            (ft.Icons.PALETTE, _("Custom photo ring & username color")),
            (ft.Icons.PALETTE_OUTLINED, _("Extra app themes")),
            (ft.Icons.DONUT_LARGE_OUTLINED, _("More Home progress styles & colors")),
            (ft.Icons.NUMBERS_OUTLINED, _("More episode label formats")),
            (ft.Icons.COLOR_LENS_OUTLINED, _("Custom watch-status colors")),
            (ft.Icons.WALLPAPER, _("Custom profile background image")),
            (ft.Icons.IMAGE_OUTLINED, _("Custom posters, backdrops & episode stills")),
            (ft.Icons.EMOJI_EVENTS, _("Leaderboard rankings")),
            (ft.Icons.BOLT, _("Priority access to free features")),
            (ft.Icons.VERIFIED_OUTLINED, _("Verified badge for public figures")),
        ]

        def benefit_row(icon, label: str) -> ft.Row:
            return ft.Row(
                [
                    ft.Container(
                        content=ft.Icon(icon, size=16, color=ft.Colors.PRIMARY),
                        width=30,
                        height=30,
                        bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.PRIMARY),
                        border_radius=15,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(label, size=13, expand=True),
                    ft.Icon(
                        ft.Icons.CHECK_CIRCLE if premium else ft.Icons.LOCK_OUTLINE,
                        size=16,
                        color=ft.Colors.PRIMARY if premium else ft.Colors.ON_SURFACE_VARIANT,
                    ),
                ],
                spacing=10,
            )

        benefits_list = ft.Container(
            content=ft.Column([benefit_row(icon, label) for icon, label in benefits], spacing=10),
            # free users need to see what they're missing; premium users already
            # know and can peek via the info button to avoid re-selling them
            visible=not premium,
        )

        def toggle_benefits(e):
            benefits_list.visible = not benefits_list.visible
            page.update()

        status_row = [status_icon, ft.Text(status_text, size=15, weight=ft.FontWeight.W_600, expand=True)]
        if premium:
            status_row.append(
                ft.IconButton(
                    ft.Icons.INFO_OUTLINE,
                    icon_size=18,
                    tooltip=_("What premium includes"),
                    on_click=toggle_benefits,
                )
            )

        status = card(
            [
                ft.Row(status_row, spacing=8),
                benefits_list,
            ]
            + (
                []
                if premium
                else [
                    ft.Text(
                        _("Ask the server admin to activate premium on your account."),
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                ]
            ),
            title=_("Premium"),
        )

        if not premium:
            # non-premium sees the pitch (status + benefits) only — the edit
            # controls below are meaningless without premium, so don't show
            # a page full of disabled buttons
            content.controls = [status]
            page.update()
            return

        # ---- live preview (what other users see) ----
        shown = display_user(user)
        preview = card(
            [
                ft.Row(
                    [avatar(shown, 22, api), *username_controls(shown, page=page, size=16, badge_size=16, _=_)],
                    spacing=8,
                    alignment=ft.MainAxisAlignment.CENTER,
                )
            ],
            title=_("Preview"),
        )

        # ---- style pickers ----
        style = card(
            [
                color_picker(_("Ring around your photo"), palette, user.get("ring_color"), pick_ring, True),
                color_picker(_("Username color"), palette, user.get("name_color"), pick_name, True),
            ],
            title=_("Style"),
        )

        # ---- background image ----
        has_bg = bool(user.get("background"))
        bg_src = api.image_src(user.get("background")) if has_bg else None
        bg_preview = (
            ft.Container(
                content=ft.Image(src=bg_src, fit=ft.BoxFit.COVER, expand=True),
                height=100,
                border_radius=10,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            if bg_src
            else None
        )
        upload_btn = ft.OutlinedButton(
            _("Upload background image"),
            icon=ft.Icons.WALLPAPER,
            on_click=pick_bg,
        )
        remove_btn = ft.OutlinedButton(
            _("Remove background"),
            icon=ft.Icons.CLEAR,
            disabled=not has_bg,
            opacity=1.0 if has_bg else 0.4,
        )
        remove_btn.on_click = lambda e: run_action(
            page,
            api,
            lambda: api.update_profile(ProfileUpdate(background_b64="")),
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=load,
            busy_control=remove_btn,
        )
        background = card(
            [
                ft.Text(
                    _("Upload an image to show behind your profile header."),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                *([bg_preview] if bg_preview else []),
                ft.Row([upload_btn, remove_btn], spacing=8, wrap=True),
                bg_status,
            ],
            title=_("Background image"),
        )

        # ---- verification ----
        verify_rows: list[ft.Control] = []
        if user.get("verified"):
            verify_rows.append(
                ft.Row(
                    [badge_icon({"badge": "verified"}, size=20, _=_), ft.Text(_("Your account is verified"))],
                    spacing=8,
                )
            )
        elif user.get("verification_requested"):
            withdraw_btn = ft.IconButton(ft.Icons.CLOSE, tooltip=_("Withdraw request"))
            withdraw_btn.on_click = lambda e: run_action(
                page,
                api,
                api.withdraw_verification_request,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
                busy_control=withdraw_btn,
            )
            verify_rows.append(
                ft.Row(
                    [ft.Text(_("Verification request pending"), expand=True), withdraw_btn],
                    spacing=8,
                )
            )
        else:
            request_btn = ft.OutlinedButton(
                _("Request verification"),
                icon=ft.Icons.VERIFIED_OUTLINED,
            )
            request_btn.on_click = lambda e: run_action(
                page,
                api,
                api.request_verification,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
                busy_control=request_btn,
            )
            verify_rows.append(request_btn)
        verify_rows.append(
            ft.Text(
                _(
                    # the msgid is a translation key in every locale — keep it whole
                    "Verification is a Premium add-on for public figures: opt in and your badge upgrades from Premium to Verified."  # noqa: E501 until BACKLOG B62 splits it
                ),
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        )
        verification = card(verify_rows, title=_("Verification"))

        content.controls = [status, preview, style, background, verification]
        page.update()

    def show_failure(err: Exception) -> None:
        content.controls = [failure_with_retry(page, api_error_message(err, _), retry)]
        page.update()

    def retry():
        content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def load():
        try:
            me_future, palette_future = submit_all(api.me, api.premium_palette)  # one round trip
            user = me_future.result()
            palette = palette_future.result()
            # Every mutating action on this page (`pick_ring`/`pick_name`/
            # `apply_background`/remove background) routes back through this
            # same `load()` on success rather than applying its own response
            # locally — so syncing here once, right after the fetch that's
            # about to render, covers all of them: the `settings_changed` echo
            # that PATCH triggers (see `sync_own_settings`'s docstring) would
            # otherwise land as a second, redundant `reload_views()` shortly
            # after this page has already re-rendered with the same data.
            sync_own_settings(page, user)
            fill(user, palette)  # inside the try: a malformed account shows the error, not a stuck spinner
        except ApiError as err:
            if handle_401(page, api, err):
                return
            show_failure(err)
        except Exception as err:
            show_failure(err)

    view = themed_view(
        page,
        route="/premium",
        appbar=ft.AppBar(
            leading=back_button(page, fallback="/profile"),
            title=ft.Text(_("Premium")),
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
