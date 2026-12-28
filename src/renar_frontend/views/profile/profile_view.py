#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:30.950835
Revised: 2026/12/28 06:59:51.731581

Profile view: identity header, quick numbers, and grouped settings list.
"""
# File-size reason: over 500 lines until the split into small modules planned in BACKLOG.md B37 lands.

import asyncio
import logging

import flet as ft
import flet_secure_storage as fss

import app_update
from api_client import ApiClient, ApiError, frontend_version, log_api_failure, log_unread_failures, submit_all
from api_params import ProfileUpdate
from branding import (
    display_user,
    header_backdrop,
    premium_icon,
    profile_header_stack,
    tappable_avatar,
    username_controls,
)
from branding.text_colors import text_error, text_primary
from branding.themes import (
    DEFAULT_EPISODE_LABEL_STYLE,
    DEFAULT_PROGRESS_STYLE,
    DEFAULT_THEME,
    PROGRESS_STYLES,
    THEMES,
    apply_theme,
    format_episode_label,
    get_theme,
    themed_view,
)
from i18n import LANGUAGES, TitleNames, apply_lang, flag_image, get_lang, set_title_names, tr
from media_labels import premium_end_label
from session_keys import TOKEN_KEY
from share_prefs import RatingChoice, load_share_rating_choice, save_share_rating_choice
from views.auth.authenticator_code import code_field, typed_code
from views.auth.current_account import open_confirm_email, refresh_account
from views.library.page_size import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZES,
    effective_page_size,
    load_page_size,
    save_page_size,
)
from views.load_failure import failure_with_retry
from views.nav import build_navbar
from views.profile.about_rows import (
    AUTHOR_EMAIL,
    AUTHOR_NAME,
    BREREN_SITE,
    BREREN_URL,
    author_mailto,
    breren_logo,
    license_title,
    problem_mailto,
)
from views.profile.app_update_tile import app_version_tile
from views.profile.badge_shelf import BadgeShelf
from views.profile.blocked_users_view import BLOCKED_USERS_ICON
from views.profile.blocked_users_view import ROUTE as BLOCKED_USERS_ROUTE
from views.profile.crew_line import crew_line
from views.single_action import SingleAction
from views.stats.stats_shared import format_watch_time
from views.ui import (
    api_error_message,
    close_dialog,
    handle_401,
    home_button,
    loading_row,
    make_notifier,
    open_url,
    run_action,
    set_field_error,
    sync_own_settings,
)
from views.update_desktop import desktop_update_controls

_log = logging.getLogger(__name__)

_THEME_MODE_KEY = "renar.theme_picker.mode"
_THEME_MODES = ("all", "light", "dark")


def _deletion_subtitle(days_left: int | None, _) -> str:
    """When a pending deletion takes effect, in words; `days_left` is None when the server doesn't say."""
    if days_left is None or days_left <= 0:
        return _("This account is scheduled for permanent deletion.")
    if days_left == 1:
        return _("This account will be permanently deleted in 1 day.")
    return _("This account will be permanently deleted in {days} days.").format(days=days_left)


def _theme_mode_key(user_id: int | None) -> str:
    """Remembered per account, as the comments sort is: each person on a shared device keeps their own filter."""
    return _THEME_MODE_KEY + (f".{user_id}" if user_id is not None else "")


async def save_theme_mode(value: str, user_id: int | None) -> None:
    try:
        await ft.SharedPreferences().set(_theme_mode_key(user_id), value)
    except Exception:
        # the filter still applies this session; it just won't be remembered
        _log.warning("could not save the theme picker filter", exc_info=True)


async def load_theme_mode(user_id: int | None) -> str:
    """The light/dark filter the picker opened with last time; "all" when none is saved or it is not a filter."""
    try:
        saved = await ft.SharedPreferences().get(_theme_mode_key(user_id))
    except Exception:
        _log.warning("could not read the theme picker filter — using all themes", exc_info=True)
        return "all"
    return saved if saved in _THEME_MODES else "all"


# The server's answer to a mistyped current password: a 401, like an expired
# session, so only the text tells them apart.
_WRONG_CURRENT_PASSWORD = "Current password is incorrect"


def change_password(api: ApiClient, current: str, new: str, *, code: str | None = None) -> None:
    """`api.change_password`, with a mistyped current password raised as a
    plain refusal: as a 401, `run_action` would take it for an expired session
    and sign the user out. ``code``: the authenticator's, when the account has one."""
    try:
        api.change_password(current, new, code=code)
    except ApiError as err:
        if err.status_code == 401 and err.detail == _WRONG_CURRENT_PASSWORD:
            raise ApiError(403, err.detail) from err
        raise


def _count_col(value: str, label: str) -> ft.Column:
    return ft.Column(
        [
            ft.Text(value, size=18, weight=ft.FontWeight.BOLD),
            ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=2,
    )


# Size reason: over the limits until BACKLOG B37 splits it.
def profile_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B37 splits it
    _ = tr(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)

    notify = make_notifier(page)
    state = {"premium": False}
    shelf = BadgeShelf(page, api, api.my_badges)  # one for the screen, so a repaint keeps what it shows
    view_ref: dict = {}  # filled once the View exists; see app_version_tile
    # one theme save at a time for the whole screen: reopening the picker must not start a second one
    theme_save = SingleAction(page, api, on_error=lambda msg: notify(msg, error=True))

    # main.py's router rebuilds this view from scratch every time the user
    # backs out of an option screen back onto /profile (deliberately, so data
    # stays fresh — see route_change's "replaying the same screen" branch).
    # That means a fresh `content` Column here too, so the scroll offset has
    # to survive in page.session.store instead of a local closure var, or
    # the screen visibly snaps back to the top on every such return.
    content.on_scroll = lambda e: page.session.store.set("profile_scroll_offset", e.pixels)

    def restore_scroll():
        try:
            offset = page.session.store.get("profile_scroll_offset") or 0
        except RuntimeError:
            _log.info("profile scroll restore skipped: session closed")
            return
        if offset > 0:

            async def do_restore():
                try:
                    await content.scroll_to(offset=offset, duration=0)
                except RuntimeError:
                    _log.info("profile scroll restore skipped: session closed mid-restore")

            page.run_task(do_restore)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def tile(icon, title, on_click, color=None, subtitle=None, trailing_chevron=True):
        # `icon` is an icon name, or a ready control (e.g. the premium crown image)
        return ft.ListTile(
            leading=icon if isinstance(icon, ft.Control) else ft.Icon(icon, color=color),
            title=ft.Text(title, color=color),
            subtitle=ft.Text(subtitle, size=12, color=ft.Colors.ON_SURFACE_VARIANT) if subtitle else None,
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.ON_SURFACE_VARIANT) if trailing_chevron else None,
            on_click=on_click,
        )

    def page_size_tile() -> ft.ListTile:
        """Library page size, edited in place with a dropdown. Premium only:
        a free account sees the default, greyed out, and the tile leads to
        the premium page instead."""
        premium = state["premium"]
        dropdown = ft.Dropdown(
            value=str(DEFAULT_PAGE_SIZE),
            options=[ft.dropdown.Option(str(n)) for n in PAGE_SIZES],
            width=96,
            dense=True,
            disabled=not premium,
        )

        # the size actually in force: what the dropdown goes back to when a
        # choice can't be saved, so it never shows a size that won't apply
        in_force = {"value": str(DEFAULT_PAGE_SIZE)}

        def on_select(e):
            chosen = dropdown.value

            async def persist():
                if await save_page_size(api, int(chosen)):
                    in_force["value"] = chosen
                    return
                dropdown.value = in_force["value"]
                notify(_("Could not save this setting"), error=True)
                page.update()

            page.run_task(persist)

        async def restore():
            saved = await load_page_size(api)
            in_force["value"] = str(effective_page_size(saved, premium))
            if dropdown.value != in_force["value"]:
                dropdown.value = in_force["value"]
                page.update()

        dropdown.on_select = on_select
        page.run_task(restore)
        return ft.ListTile(
            leading=ft.Icon(ft.Icons.VIEW_MODULE_OUTLINED),
            title=ft.Text(_("Library page size")),
            subtitle=ft.Text(
                _("Items loaded at a time while you scroll your library.")
                if premium
                else _("Choose how many items load at a time with Premium"),
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            trailing=dropdown,
            on_click=None if premium else (lambda e: page.navigate("/premium")),
        )

    def share_own_rating_tile() -> ft.ListTile:
        """Device-local switch: share cards carry the user's own rating
        instead of the app's aggregate (see share_prefs.py)."""
        sw = ft.Switch(value=False)

        def on_change(e):
            wanted = sw.value

            async def persist():
                choice = RatingChoice.OWN if wanted else RatingChoice.APP
                if not await save_share_rating_choice(api, choice):
                    sw.value = not wanted
                    notify(_("Could not save this setting"), error=True)
                    page.update()

            page.run_task(persist)

        async def restore():
            saved = await load_share_rating_choice(api) is RatingChoice.OWN
            if sw.value != saved:
                sw.value = saved
                page.update()

        sw.on_change = on_change
        page.run_task(restore)
        return ft.ListTile(
            leading=ft.Icon(ft.Icons.GRADE_OUTLINED),
            title=ft.Text(_("My rating on share cards")),
            subtitle=ft.Text(
                _("Share images show your own rating instead of the community average."),
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            trailing=sw,
        )

    # Size reason: over the limits until BACKLOG B37 splits it.
    def switch_tile(icon, title, subtitle, value: bool, on_toggle) -> ft.ListTile:
        """`on_toggle(new_value)` should return the fresh `user` dict from
        its own PATCH (or `None` if it doesn't touch a rendering field) —
        threaded into `sync_own_settings` on success so a toggle that does
        change a rendering field (`home_hero_enabled`, `show_original_
        titles`) doesn't get its own `settings_changed` echo read as a
        remote change and reload this screen out from under itself."""
        sw = ft.Switch(value=value)
        confirmed = {"value": value}  # the last value the server answered with; a failed toggle goes back to it
        pending = {"value": value}  # the value of the toggle being saved; a refused toggle shows it, not the saved one

        def on_change(e):
            new_value = sw.value
            if getattr(
                sw, "_renar_busy", False
            ):  # a toggle still saving: refused, the switch keeps the one being saved
                sw.value = pending["value"]
                notify(_("Still saving the last change."), error=True)
                page.update()
                return
            pending["value"] = new_value
            result = {}

            def do_toggle():
                result["user"] = on_toggle(new_value)

            def confirm():
                confirmed["value"] = new_value
                sync_own_settings(page, result["user"])

            def revert(msg: str):
                sw.value = confirmed["value"]
                notify(msg, error=True)
                page.update()

            run_action(
                page,
                api,
                do_toggle,
                on_error=revert,
                unreachable_msg=_("Cannot reach server"),
                on_success=confirm,
                busy_control=sw,
            )

        sw.on_change = on_change
        return ft.ListTile(
            leading=ft.Icon(icon),
            title=ft.Text(title),
            subtitle=ft.Text(subtitle, size=12, color=ft.Colors.ON_SURFACE_VARIANT) if subtitle else None,
            trailing=sw,
        )

    def section(title: str, tiles: list) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Container(
                        content=ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary()),
                        padding=ft.Padding(left=16, top=8),
                    ),
                    *tiles,
                ],
                spacing=0,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
        )

    # ---------- dialogs ----------

    # Size reason: over the limits until BACKLOG B37 splits it.
    def open_theme_dialog(e):  # noqa: C901, PLR0915 until BACKLOG B37 splits it
        current = get_theme(page)
        premium = state["premium"]
        mode_filter = {"value": "all", "touched": False}

        def choose(name: str):
            close_dialog(page, dialog)
            if name == current:
                return

            async def apply_and_refresh():
                # page.run_task swallows exceptions from this coroutine
                # (console-only, never shown to the user) — without this
                # try/except, a failure here would leave the old theme on
                # screen with no indication the switch silently failed.
                try:
                    await apply_theme(page, name)
                    page.update()
                except Exception:
                    log_api_failure(_log, "failed to apply theme %s", name)
                    notify(_("Could not apply this theme"), error=True)

            result = {}

            def do_choose():
                result["user"] = api.update_profile(ProfileUpdate(theme=name))

            def on_synced():
                sync_own_settings(page, result["user"])
                page.run_task(apply_and_refresh)

            # one save at a time: a theme picked while the last pick still saves is refused, and the reader told
            if theme_save.busy:
                notify(_("Still saving the last change."), error=True)
                return
            theme_save.run(do_choose, on_success=on_synced)

        def unlock(e):
            close_dialog(page, dialog)
            page.navigate("/premium")

        # Size reason: over the limits until BACKLOG B37 splits it.
        def theme_row(key: str, spec: dict) -> ft.Control:
            selected = key == current
            locked = spec.get("premium") and not premium
            # Fixed-width wrapper so rows with/without the premium badge still
            # line up their mode icons and default chips in the same column.
            trailing = ft.Container(
                content=premium_icon(size=14) if locked else None,
                width=16,
                alignment=ft.Alignment.CENTER,
            )
            default_badge = (
                ft.Container(
                    content=ft.Text(
                        _("Default").upper(),
                        size=9,
                        weight=ft.FontWeight.W_600,
                        color=text_primary() if selected else ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    padding=ft.Padding(left=5, right=5, top=1, bottom=1),
                    border_radius=5,
                    border=ft.Border.all(1, ft.Colors.PRIMARY if selected else ft.Colors.OUTLINE_VARIANT),
                    tooltip=_("Default theme"),
                )
                if key == DEFAULT_THEME
                else None
            )
            is_light = spec["mode"] == ft.ThemeMode.LIGHT
            mode_icon = ft.Icon(
                ft.Icons.LIGHT_MODE if is_light else ft.Icons.DARK_MODE,
                size=13,
                color=ft.Colors.AMBER_600 if is_light else ft.Colors.INDIGO_300,
                tooltip=_("Light theme") if is_light else _("Dark theme"),
            )
            return ft.Container(
                content=ft.Row(
                    [
                        ft.Container(
                            width=3, height=15, bgcolor=ft.Colors.PRIMARY if selected else None, border_radius=2
                        ),
                        ft.Text(
                            _(spec["label"]),
                            size=13,
                            weight=ft.FontWeight.W_600 if selected else None,
                            color=(text_primary() if selected else (ft.Colors.ON_SURFACE_VARIANT if locked else None)),
                            expand=True,
                        ),
                        *([default_badge] if default_badge else []),
                        mode_icon,
                        trailing,
                    ],
                    spacing=8,
                ),
                on_click=unlock if locked else (lambda e, k=key: choose(k)),
                ink=True,
                border_radius=7,
                padding=ft.Padding(left=6, right=8, top=6, bottom=6),
                bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.PRIMARY) if selected else None,
                tooltip=_("Requires Premium") if locked else None,
            )

        theme_list = ft.Column(
            [theme_row(k, v) for k, v in THEMES.items()],
            width=340,
            height=460,
            spacing=1,
            scroll=ft.ScrollMode.AUTO,
        )

        def matches_filter(spec: dict) -> bool:
            if mode_filter["value"] == "light":
                return spec["mode"] == ft.ThemeMode.LIGHT
            if mode_filter["value"] == "dark":
                return spec["mode"] == ft.ThemeMode.DARK
            return True

        def apply_filter(value: str) -> None:
            mode_filter["value"] = value
            theme_list.controls = [theme_row(k, v) for k, v in THEMES.items() if matches_filter(v)]
            filter_bar.content = build_segmented()
            filter_bar.update()
            theme_list.update()

        def set_filter(value: str):
            mode_filter["touched"] = True
            apply_filter(value)
            page.run_task(save_theme_mode, value, api.user_id)

        async def restore_filter():
            saved = await load_theme_mode(api.user_id)
            # a choice made while the saved one was being read is the one that counts
            if not mode_filter["touched"] and saved != mode_filter["value"]:
                apply_filter(saved)

        def segment(value: str, icon: str | None, label: str) -> ft.Control:
            active = mode_filter["value"] == value
            fg = ft.Colors.ON_PRIMARY if active else ft.Colors.ON_SURFACE_VARIANT
            return ft.Container(
                content=ft.Row(
                    [*([ft.Icon(icon, size=11, color=fg)] if icon else []), ft.Text(label, size=11, color=fg)],
                    spacing=3,
                    tight=True,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                padding=ft.Padding(left=6, right=6, top=3, bottom=3),
                border_radius=13,
                bgcolor=ft.Colors.PRIMARY if active else None,
                expand=True,
                on_click=lambda e, v=value: set_filter(v),
                ink=True,
                animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
            )

        def build_segmented() -> ft.Control:
            return ft.Row(
                [
                    segment("all", None, _("All")),
                    segment("light", ft.Icons.LIGHT_MODE, _("Light")),
                    segment("dark", ft.Icons.DARK_MODE, _("Dark")),
                ],
                spacing=2,
            )

        filter_bar = ft.Container(
            content=build_segmented(),
            padding=2,
            border_radius=15,
            bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE),
        )

        dialog = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Text(_("Theme"), expand=True),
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
                [filter_bar, ft.Divider(height=1), theme_list],
                width=340,
                spacing=6,
                tight=True,
            ),
        )
        page.show_dialog(dialog)
        page.run_task(restore_filter)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def open_language_dialog(e):
        current = get_lang(page)

        picked = {"done": False}

        async def choose(code: str):
            if picked["done"]:
                return  # a second tap before the dialog is gone: the first one already applies
            picked["done"] = True
            close_dialog(page, dialog)
            if code != current:
                await apply_lang(page, code, api.user_id)
                synced = False
                try:
                    # must complete before we move on: the server is the source of
                    # truth on next cold start (see main.py), so a language change
                    # that isn't confirmed saved here can silently revert on relaunch
                    await asyncio.to_thread(api.update_profile, ProfileUpdate(language=code))
                    synced = True
                except Exception:
                    log_api_failure(_log, "could not sync language to backend")
                # rebuild the whole stack in the new language. page.navigate("/profile")
                # would not work here: navigating to the current route makes Flet
                # reuse the mounted view and skip the retranslated one.
                reload = getattr(page, "reload_views", None)
                if reload:
                    reload()
                else:
                    page.navigate("/profile")
                if not synced:
                    # the next sign-in would bring the old language back
                    notify(tr(page)("Could not save this setting"), error=True)

        def lang_row(code: str, name: str) -> ft.Control:
            selected = code == current
            return ft.Container(
                content=ft.Row(
                    [
                        flag_image(code, height=24),
                        ft.Text(
                            name,
                            size=15,
                            weight=ft.FontWeight.W_600 if selected else None,
                            color=text_primary() if selected else None,
                            expand=True,
                        ),
                        ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.PRIMARY) if selected else ft.Container(),
                    ],
                    spacing=14,
                ),
                on_click=lambda e, c=code: page.run_task(choose, c),
                ink=True,
                border_radius=8,
                padding=ft.Padding(left=8, right=8, top=10, bottom=10),
            )

        dialog = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Text(_("Language"), expand=True),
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
                [lang_row(code, name) for code, name in LANGUAGES.items()],
                tight=True,
                width=300,
                spacing=2,
            ),
        )
        page.show_dialog(dialog)

    def open_change_password(e):
        current_tf = ft.TextField(label=_("Current password"), password=True, can_reveal_password=True)
        new_tf = ft.TextField(label=_("New password (min 8 chars)"), password=True, can_reveal_password=True)
        # an account with an authenticator proves it here too (renar-backend refuses the password alone)
        code_tf = code_field(_("Authenticator code"), visible=state.get("authenticator", False))
        err_text = ft.Text(color=text_error(), visible=False)
        save_btn = ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"))

        def on_saved():
            # api.change_password already swapped in the fresh token (the
            # old one stops working the instant the password changes) —
            # persist it or a restart would try the dead one and force a
            # needless re-login.
            page.run_task(fss.SecureStorage().set, TOKEN_KEY, api.token)
            close_dialog(page, dialog)
            notify(_("Password changed"))

        def save(e):
            run_action(
                page,
                api,
                lambda: change_password(
                    api, current_tf.value or "", new_tf.value or "", code=typed_code(code_tf) or None
                ),
                on_error=lambda msg: set_field_error(page, err_text, msg),
                unreachable_msg=_("Cannot reach server"),
                on_success=on_saved,
                busy_control=save_btn,
            )

        save_btn.on_click = save
        dialog = ft.AlertDialog(
            title=ft.Text(_("Change password")),
            content=ft.Column([current_tf, new_tf, code_tf, err_text], tight=True, width=320),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=lambda e: close_dialog(page, dialog)),
                save_btn,
            ],
        )
        page.show_dialog(dialog)

    # ---------- layout ----------

    # Size reason: over the limits until BACKLOG B37 splits it.
    def fill(user, s, social, server):  # noqa: C901, PLR0915 until BACKLOG B37 splits it
        if user is None:
            content.controls.append(failure_with_retry(page, _("Could not load profile"), retry))
            return

        state["premium"] = bool(user.get("is_premium"))
        state["authenticator"] = bool(user.get("authenticator_enabled"))
        state["progress_style"] = (
            user.get("home_progress_style", DEFAULT_PROGRESS_STYLE) if state["premium"] else DEFAULT_PROGRESS_STYLE
        )
        state["episode_label_style"] = (
            user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE)
            if state["premium"]
            else DEFAULT_EPISODE_LABEL_STYLE
        )
        shown = display_user(user)
        foreground = ft.Column(
            [
                tappable_avatar(shown, 44, api, lambda e: page.navigate("/edit-profile")),
                ft.Row(
                    username_controls(
                        shown,
                        page=page,
                        size=22,
                        weight=ft.FontWeight.BOLD,
                        badge_size=18,
                        _=_,
                        on_image=bool(header_backdrop(shown, api)),
                    ),
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                *crew_line(user, _),
                ft.Text(user["email"], size=13, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        )

        def build_deletion_pending_banner() -> ft.Container:
            subtitle = _deletion_subtitle(user.get("deletion_grace_days_remaining"), _)
            cancel_btn = ft.TextButton(_("Cancel"))

            def do_cancel(e):
                run_action(
                    page,
                    api,
                    api.cancel_account_deletion,
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=load,
                    busy_control=cancel_btn,
                )

            cancel_btn.on_click = do_cancel
            return ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=ft.Colors.ERROR),
                        ft.Column(
                            [
                                ft.Text(_("Account deletion pending"), weight=ft.FontWeight.BOLD, size=13),
                                ft.Text(subtitle, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        cancel_btn,
                    ],
                    alignment=ft.MainAxisAlignment.START,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.ERROR),
                border=ft.Border.all(1, ft.Colors.with_opacity(0.35, ft.Colors.ERROR)),
                border_radius=12,
                padding=12,
            )

        header = profile_header_stack(shown, api, foreground)
        content.controls.append(header)

        if user.get("deletion_requested_at"):
            content.controls.append(build_deletion_pending_banner())

        numbers = []
        if s is not None:
            numbers += [
                _count_col(str(s["total_items"]), _("Saved")),
                _count_col(format_watch_time(s["total_watch_minutes"], _), _("Watched")),
            ]
        if social is not None:
            numbers += [
                _count_col(str(social["followers"]), _("Followers")),
                _count_col(str(social["following"]), _("Following")),
            ]
        if numbers:
            content.controls.append(
                ft.Container(
                    content=ft.Row(numbers, alignment=ft.MainAxisAlignment.SPACE_EVENLY),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=14,
                )
            )

        content.controls.append(shelf)

        # Language tile carries its own flag indicator instead of a chevron
        lang_code = get_lang(page)
        language_tile = ft.ListTile(
            leading=ft.Icon(ft.Icons.TRANSLATE),
            title=ft.Text(_("Language")),
            subtitle=ft.Text(LANGUAGES[lang_code], size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            trailing=flag_image(lang_code, height=22),
            on_click=open_language_dialog,
        )

        def go_verify_email(e):
            # Registered while confirmation wasn't required (see models.py's
            # User.email_confirmation_bypassed) — nothing is gated on this,
            # so the tile below only ever offers it, never demands it.
            open_confirm_email(page, "voluntary")

        account_tiles = [
            tile(
                ft.Icons.PERSON_OUTLINE,
                _("Edit profile"),
                lambda e: page.navigate("/edit-profile"),
                subtitle=_("Name, email and photo"),
            ),
            tile(ft.Icons.LOCK_OUTLINE, _("Change password"), open_change_password),
            tile(
                ft.Icons.SECURITY,
                _("Security"),
                lambda e: page.navigate("/security"),
                subtitle=_("Ask for a code from an authenticator app when signing in"),
            ),
            tile(
                ft.Icons.PLAYLIST_PLAY,
                _("My Lists"),
                lambda e: page.navigate("/lists"),
                subtitle=_("Your custom collections of titles"),
            ),
        ]
        if user.get("email_confirmation_bypassed"):
            account_tiles.append(
                tile(
                    ft.Icons.MARK_EMAIL_READ_OUTLINED,
                    _("Verify email"),
                    go_verify_email,
                    subtitle=_("Optional, with no obligation to confirm"),
                )
            )
        account_tiles += [
            tile(
                ft.Icons.DOWNLOAD_OUTLINED,
                _("Export your data"),
                lambda e: page.navigate("/export-data"),
                subtitle=_("Download everything Renar stores about your account"),
            ),
            tile(
                ft.Icons.MOVE_TO_INBOX,
                _("Import"),
                lambda e: page.navigate("/import"),
                subtitle=_("Restore a Renar export, or migrate from TV Time"),
            ),
            switch_tile(
                ft.Icons.HOME_OUTLINED,
                _("Open on Home"),
                _("Launch into Home instead of Library."),
                user.get("home_on_launch", True),
                lambda v: api.update_profile(ProfileUpdate(home_on_launch=v)),
            ),
        ]

        def toggle_hero(v: bool) -> dict:
            fresh = api.update_profile(ProfileUpdate(home_hero_enabled=v))
            api.cache_invalidate("home")
            return fresh

        def toggle_original_titles(v: bool) -> dict:
            fresh = api.update_profile(ProfileUpdate(show_original_titles=v))
            # picked at render time by library_view.shown_title() — the
            # next Library visit reflects it, no cache to bust
            set_title_names(page, TitleNames.ORIGINAL if v else TitleNames.LOCALIZED)
            return fresh

        content.controls.extend([
            section(_("Account"), account_tiles),
            section(
                _("Premium"),
                [
                    tile(
                        premium_icon(size=24),
                        _("Premium"),
                        lambda e: page.navigate("/premium"),
                        subtitle=(
                            premium_end_label(user["premium_until"], _)
                            if user.get("is_premium") and user.get("premium_until")
                            else _("Badge, colors and custom posters")
                        ),
                    ),
                ],
            ),
            section(
                _("Social"),
                [
                    tile(ft.Icons.DYNAMIC_FEED, _("Activity feed"), lambda e: page.navigate("/social")),
                    tile(ft.Icons.NOTIFICATIONS_NONE, _("Notifications"), lambda e: page.navigate("/notifications")),
                    tile(BLOCKED_USERS_ICON, _("Blocked users"), lambda e: page.navigate(BLOCKED_USERS_ROUTE)),
                ],
            ),
            section(
                _("Appearance"),
                [
                    tile(
                        ft.Icons.PALETTE_OUTLINED,
                        _("Theme"),
                        open_theme_dialog,
                        subtitle=None if state["premium"] else _("Unlock more themes with Premium"),
                    ),
                    tile(
                        ft.Icons.BRUSH_OUTLINED,
                        _("Custom themes"),
                        lambda e: page.navigate("/custom-themes"),
                        subtitle=None if state["premium"] else _("Build your own theme with Premium"),
                    ),
                    tile(
                        ft.Icons.DONUT_LARGE_OUTLINED,
                        _("Home progress style"),
                        lambda e: page.navigate("/home-progress-style"),
                        subtitle=(
                            _(PROGRESS_STYLES[state["progress_style"]]["label"])
                            if state["premium"]
                            else _("Unlock more styles with Premium")
                        ),
                    ),
                    tile(
                        ft.Icons.TUNE_OUTLINED,
                        _("Colors & styles"),
                        lambda e: page.navigate("/appearance-colors"),
                        subtitle=None if state["premium"] else _("Unlock custom colors with Premium"),
                    ),
                    tile(
                        ft.Icons.NUMBERS_OUTLINED,
                        _("Episode label"),
                        lambda e: page.navigate("/episode-label-style"),
                        subtitle=(
                            format_episode_label(state["episode_label_style"], 1, 5, page)
                            if state["premium"]
                            else _("Unlock more styles with Premium")
                        ),
                    ),
                    page_size_tile(),
                    switch_tile(
                        ft.Icons.PLAY_CIRCLE_OUTLINE,
                        _("Continue-watching hero"),
                        _("Show a large featured card for your most recent watch at the top of Home."),
                        user.get("home_hero_enabled", True),
                        toggle_hero,
                    ),
                    switch_tile(
                        ft.Icons.SUBTITLES_OUTLINED,
                        _("Show original titles"),
                        _("Always show each title in its original language instead of yours."),
                        user.get("show_original_titles", False),
                        toggle_original_titles,
                    ),
                    share_own_rating_tile(),
                    language_tile,
                ],
            ),
            section(
                _("Session"),
                [
                    tile(
                        ft.Icons.LOGOUT,
                        _("Sign out"),
                        lambda e: (api.logout(), page.navigate("/login")),
                        trailing_chevron=False,
                    ),
                ],
            ),
            section(
                _("About"),
                [
                    tile(
                        ft.Icons.INFO_OUTLINE,
                        _("About Renar"),
                        lambda e: page.navigate("/about"),
                        subtitle=_("The name, the mark and the palette"),
                    ),
                    tile(
                        ft.Icons.POLICY_OUTLINED,
                        _("Legal"),
                        lambda e: page.navigate("/legal"),
                        subtitle=_("Data sources, privacy policy and terms"),
                    ),
                    app_version_tile(page, view_ref, notify, _),
                    *desktop_update_controls(page, notify, _),  # Settings › Updates on a desktop build
                    tile(
                        ft.Icons.DNS_OUTLINED,
                        _("Server version"),
                        None,
                        subtitle=server["version"] if server else _("Unavailable"),
                        trailing_chevron=False,
                    ),
                    tile(
                        breren_logo(page),
                        _("Made by Breren"),
                        lambda e: open_url(page, BREREN_URL),
                        subtitle=BREREN_SITE,
                    ),
                    tile(
                        ft.Icons.PERSON_OUTLINE,
                        AUTHOR_NAME,
                        lambda e: open_url(page, author_mailto(), allow_mailto=True),
                        subtitle=AUTHOR_EMAIL,
                    ),
                    tile(
                        ft.Icons.DESCRIPTION_OUTLINED,
                        license_title(_),
                        lambda e: page.navigate("/license"),
                    ),
                    tile(
                        ft.Icons.INVENTORY_2_OUTLINED,
                        _("Third-party licenses"),
                        lambda e: page.navigate("/licenses"),
                        subtitle=_("Every package in the app, with its license"),
                    ),
                    tile(
                        ft.Icons.BUG_REPORT_OUTLINED,
                        _("Report a problem"),
                        lambda e: open_url(page, problem_mailto(frontend_version()), allow_mailto=True),
                    ),
                ],
            ),
        ])

    def paint(data: tuple) -> None:
        """Fill the screen from `data`. A failure while filling (a malformed
        profile) shows the error with a retry instead of a blank screen."""
        content.controls.clear()
        try:
            fill(*data)
        except Exception as err:
            content.controls = [failure_with_retry(page, api_error_message(err, _), retry)]
        page.update()
        restore_scroll()

    def retry():
        content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def load():  # noqa: C901, PLR0912, PLR0915 until BACKLOG B37 splits it
        cached = api.cache_get("profile")
        if cached is not None:
            paint(cached)  # paint the last-known profile instantly, then refresh below

        user = s = social = server = None
        # stats, social counters and server info don't depend on /auth/me's
        # answer, so all four go out at once: one round trip, not two. The
        # social lookup needs the user id; it's known after any earlier me()
        # (login / session restore), else it waits for this one's.
        known_id = api.user_id
        me_future, stats_future, server_future = submit_all(
            lambda: refresh_account(page, api), api.stats, api.server_info
        )
        social_future = submit_all(lambda: api.get_user(known_id))[0] if known_id is not None else None
        try:
            user = me_future.result()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            log_api_failure(_log, "profile load refused")
        except Exception:
            # fill() shows "Could not load profile" for whatever stayed None
            log_api_failure(_log, "profile load failed")

        if user is not None:
            if social_future is None or user["id"] != known_id:
                social_future = submit_all(lambda: api.get_user(user["id"]))[0]
            try:
                s = stats_future.result()
            except Exception:
                log_api_failure(_log, "could not load stats for profile")
            try:
                social = social_future.result()
            except Exception:
                log_api_failure(_log, "could not load social counters for profile")
            try:
                server = server_future.result()
            except Exception:
                log_api_failure(_log, "could not load server info for profile")

        if user is None:
            # the other answers are not shown, so nobody reads their futures: log what failed in them, once
            log_unread_failures(_log, stats_future, server_future, social_future)
            if cached is None:
                paint((None, None, None, None))  # the error with a retry; a failed load is never cached
            return  # with a cached profile, keep showing it rather than an error
        if not api.cache_set_changed("profile", (user, s, social, server)) and cached is not None:
            return  # unchanged data keeps the page already on screen
        paint((user, s, social, server))

    view = themed_view(
        page,
        route="/profile",
        appbar=ft.AppBar(leading=home_button(page, tooltip=_("Home")), title=ft.Text(_("Profile"))),
        navigation_bar=build_navbar(page, 4),
        controls=[content],
        padding=16,
    )
    view_ref["view"] = view
    content.controls = [loading_row(page)]
    page.run_thread(load)
    shelf.load()
    if (ctl := app_update.controller()) is not None:
        page.run_thread(ctl.check)  # cached 10 min; the tile re-renders via its listener
    return view
