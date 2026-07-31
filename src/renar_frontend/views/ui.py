#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:24:59.333627
Revised: 2026/07/30 12:29:07.641275

Small UI helpers shared across views: snackbars, loading placeholders,
and poster images with an icon fallback.
"""

import logging
from collections.abc import Callable
from pathlib import Path

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from i18n import tr
from image_disk_cache import cached_path, warm

_log = logging.getLogger(__name__)

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)  # flet won't create it, and uploads fail without it


def image_file_picker(page: ft.Page, on_bytes: Callable[[bytes], None], set_status: Callable[..., None], _) -> Callable:
    """FilePicker wired for a single image file; returns the async pick()
    entry point. Desktop reads the file directly; web uploads through the
    flet server first (browsers cannot hand over a path). Shared by the
    avatar picker and the premium custom-poster picker."""

    def on_upload(e: ft.FilePickerUploadEvent):
        if e.error:
            set_status(_("Upload failed: {error}").format(error=e.error), error=True)
            return
        if e.progress == 1:
            path = UPLOAD_DIR / e.file_name
            try:
                on_bytes(path.read_bytes())
            except OSError as exc:
                set_status(_("Could not read upload: {error}").format(error=exc), error=True)
            finally:
                try:
                    path.unlink()
                except OSError:
                    _log.warning("could not delete uploaded temp file %s", path, exc_info=True)

    picker = ft.FilePicker(on_upload=on_upload)

    async def pick(e=None):
        files = await picker.pick_files(allow_multiple=False, allowed_extensions=["png", "jpg", "jpeg", "webp"])
        if not files:
            set_status(_("No file selected"))
            return
        f = files[0]
        if f.path:  # desktop
            try:
                on_bytes(Path(f.path).read_bytes())
            except OSError:
                set_status(_("Could not read that file"), error=True)
        else:  # web: upload to the flet server first
            set_status(_("Uploading…"))
            try:
                await picker.upload([ft.FilePickerUploadFile(upload_url=page.get_upload_url(f.name, 600), name=f.name)])
            except Exception as exc:
                set_status(_("Upload error: {error}").format(error=exc), error=True)

    return pick


def navigate_safe(page: ft.Page, route: str) -> None:
    """Thread-safe equivalent of `page.navigate()`.

    `page.navigate()` calls `asyncio.create_task()`, which needs a running
    event loop *in the calling thread*. That's true for on_click handlers,
    but not for code running via `page.run_thread` (e.g. a view's `load()`,
    or a `run_action` on_success/on_error callback) — there it raises
    "no running event loop" and the navigation silently never happens.
    Route through `page.run_task`, which schedules onto the page's own loop
    from any thread, and is safe to call from the UI thread too.
    """

    async def _go():
        await page.push_route(route)

    page.run_task(_go)


def handle_401(page: ft.Page, api: ApiClient, err: ApiError) -> bool:
    """Expired/invalid session: drop the token and bounce to /login.

    Returns True when the error was a 401 and was handled — the caller
    should simply return; any other ApiError is the caller's to render.
    """
    if err.status_code == 401:
        api.logout()
        navigate_safe(page, "/login")
        return True
    return False


def open_user_profile(page: ft.Page, user_id: int) -> None:
    """Jump to another user's public profile; /user reads the id back from
    the session store. Shared by every place a user can be tapped (feed,
    search, following list, comment authors)."""
    page.session.store.set("profile_user_id", user_id)
    page.navigate("/user")


def back_button(page: ft.Page, fallback: str) -> ft.IconButton:
    """AppBar back arrow that returns to the previous screen in the view
    history (mirroring the hardware back button), so screens reachable from
    several places go back to where the user actually came from. `fallback`
    is used when this is the first screen in the history."""

    def go(e):
        if len(page.views) > 1:
            page.views.pop()
            page.navigate(page.views[-1].route)
        else:
            page.navigate(fallback)

    return ft.IconButton(ft.Icons.ARROW_BACK, on_click=go)


def home_button(page: ft.Page, tooltip: str | None = None, *, auto_draw: bool = False) -> ft.Container:
    """App logo as an AppBar leading control that jumps to `/home`, shared by
    every top-level tab (Library, Explore, Upcoming, Stats, Profile) so the
    same tap target is always in the same place. Tap plays the self-drawing
    reveal — that replaces the plain ink ripple as the tap's feedback — and
    navigates in the same gesture; `border_radius` still matches the logo's
    own footprint so the tap target itself stays circular.

    Tapping this button tears down the tapping screen (and this control
    along with it) as part of the same navigation, so the reveal it starts
    there never gets to finish playing. Pass `auto_draw=True` — Home's own
    call — so the logo draws itself on mount instead: that's what actually
    lands on screen as "opens while drawing" for every route that leads to
    Home, tap-triggered or not.
    """
    from branding import DRAW_LOGO_FRAMES, DRAW_LOGO_FRAMES_LIGHT, LOGO_B64, LOGO_LIGHT_B64, interactive_mark

    on_light = page.theme_mode == ft.ThemeMode.LIGHT
    draw_frames = (DRAW_LOGO_FRAMES_LIGHT if on_light else DRAW_LOGO_FRAMES) or DRAW_LOGO_FRAMES
    b64 = (LOGO_LIGHT_B64 if on_light else LOGO_B64) or LOGO_B64

    mark = interactive_mark(b64, draw_frames, None, 46, auto_draw=auto_draw, on_tap=lambda e: page.navigate("/home"))

    return ft.Container(
        content=mark,
        width=56,
        height=56,
        alignment=ft.Alignment.CENTER,
        border_radius=8,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        tooltip=tooltip,
    )


def make_notifier(page: ft.Page) -> Callable[..., None]:
    """Snackbar notifier. Colors come from surface_colors()/ft.Colors.ON_ERROR
    rather than leaving bgcolor unset — like show_confirm_email_banner below,
    an unset SnackBar bgcolor falls back to Flutter's own Material default
    (a light neutral) instead of this app's ColorScheme, so on a dark theme
    it renders as a pale box no matter how the rest of the screen looks."""

    def notify(msg: str, error: bool = False, duration_ms: int | None = None) -> None:
        from branding.themes import surface_colors

        bg, fg = (ft.Colors.ERROR, ft.Colors.ON_ERROR) if error else surface_colors(page)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(msg, color=fg),
                bgcolor=bg,
                duration=duration_ms if duration_ms is not None else 4000,
            )
        )

    return notify


def _build_confirm_email_banner(page: ft.Page, on_confirm: Callable) -> ft.SnackBar:
    from branding.themes import accents, surface_colors

    _ = tr(page)
    bg, fg = surface_colors(page)
    return ft.SnackBar(
        ft.Text(_("Please confirm your email address"), color=fg),
        bgcolor=bg,
        action=ft.SnackBarAction(label=_("Confirm now"), text_color=accents(page)["yellow"], on_click=on_confirm),
        duration=8000,
    )


def show_confirm_email_banner(page: ft.Page, on_confirm: Callable) -> None:
    """The soft "please confirm your email" nudge shown after login/session-
    restore for an account still inside its grace period (see main.py and
    auth_views.py's complete_login). Its colors come from surface_colors()
    rather than an ft.Colors.* token — SnackBar doesn't pick up this app's
    custom ColorScheme roles reactively — so if the user switches theme
    while this is still on screen, apply_theme() calls
    refresh_confirm_email_banner_theme() below to put up a freshly colored
    one instead of leaving it stuck with the colors it was built with."""
    page._confirm_email_on_confirm = on_confirm
    banner = _build_confirm_email_banner(page, on_confirm)
    page._confirm_email_banner = banner
    page.show_dialog(banner)


def refresh_confirm_email_banner_theme(page: ft.Page) -> None:
    """Swap in a freshly colored confirm-email banner if one is currently
    showing — see show_confirm_email_banner() for why this is needed at
    all. Mutating the existing SnackBar's colors and calling update() looks
    like it succeeds (no exception, banner.open stays True) but the client
    silently ignores it once the widget has been on screen a while — Flet's
    SnackBar isn't wired to repaint from further server-side property
    changes the way ordinary page content is. Popping it and showing a
    brand new one sidesteps that: a freshly mounted widget always renders
    with whatever colors it's built with."""
    on_confirm = getattr(page, "_confirm_email_on_confirm", None)
    banner = getattr(page, "_confirm_email_banner", None)
    if banner is None or on_confirm is None:
        return
    page.pop_dialog()
    show_confirm_email_banner(page, on_confirm)


def open_url(page: ft.Page, url: str) -> None:
    """launch_url() is now async-only (flet 0.90+); wrap it so callers can
    keep using it from plain on_click lambdas without each fixing up their
    own missing await."""

    async def _launch():
        await ft.UrlLauncher().launch_url(url)

    page.run_task(_launch)


def run_action(
    page: ft.Page,
    api: ApiClient,
    action: Callable[[], None],
    *,
    on_error: Callable[[str], None],
    unreachable_msg: str,
    on_success: Callable[[], None] | None = None,
    busy_control: ft.Control | None = None,
) -> None:
    """Run a blocking `action` (an ApiClient call) off the UI thread.

    Guards against double-clicks by disabling `busy_control` for the duration,
    routes an ApiError's message (or a generic "server unreachable" message on
    any other exception) to `on_error`, and calls `on_success` afterwards.
    A 401 logs the user out and redirects to /login instead of calling either
    callback.
    """

    def work():
        if busy_control is not None:
            busy_control.disabled = True
            page.update()
        try:
            action()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            on_error(err.detail)
            return
        except Exception:
            log_api_failure(_log, "action failed")
            on_error(unreachable_msg)
            return
        finally:
            if busy_control is not None:
                busy_control.disabled = False
                page.update()
        if on_success:
            on_success()

    page.run_thread(work)


def set_field_error(page: ft.Page, error_text: ft.Text, msg: str) -> None:
    error_text.value = msg
    error_text.visible = True
    page.update()


def loading_row(page: ft.Page | None = None) -> ft.Row:
    """Shared loading placeholder — the brand mark spinning in place, instead
    of a generic ProgressRing. Pass `page` so the mark picks the light/dark
    variant matching the current theme (see `branding.animated_logo`)."""
    from branding import animated_logo

    return ft.Row([animated_logo(40, page=page)], alignment=ft.MainAxisAlignment.CENTER)


def poster_image(
    api: ApiClient,
    poster_url: str | None,
    fallback_icon: str,
    width: int | None = 44,
    height: int | None = 66,
    size: str | None = "w92",
    border_radius: int = 6,
    icon_size: int = 20,
    expand: bool = False,
) -> ft.Container:
    src = api.poster_src(poster_url, size=size) if poster_url else None
    fallback_content = ft.Icon(fallback_icon, size=icon_size)
    if src:
        # on desktop/mobile a previously-seen image is served from the local
        # disk cache instead of the network (survives app restarts, unlike
        # Flet's in-memory NetworkImage cache); a miss still shows `src` over
        # the network immediately and warms the cache for next time
        local = cached_path(src)
        if local is not None:
            src = str(local)
        else:
            warm(src)
    if not src:
        return ft.Container(
            width=width,
            height=height,
            border_radius=border_radius,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            content=fallback_content,
            alignment=ft.Alignment.CENTER,
            expand=expand,
        )
    # the surface-colored Container paints on the very first frame — the
    # network image loads and fetches in the background over it, so a slow
    # connection shows a themed placeholder tile instead of a black/blank
    # gap (Flet's Image shows nothing at all while `src` is a still-loading
    # URL, unlike the old base64 approach where bytes were already in hand)
    return ft.Container(
        width=width,
        height=height,
        border_radius=border_radius,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        # no `alignment` here: setting one makes Flutter's Container wrap the
        # child in an Align, which gives it loose constraints instead of
        # forcing it to fill the box — the Image would then size itself to
        # its own natural pixel dimensions and just get centered, leaving the
        # bgcolor above showing as bars on the sides instead of BoxFit.COVER
        # actually cropping to fill.
        content=ft.Image(
            src=src,
            fit=ft.BoxFit.COVER,
            error_content=fallback_content,
            expand=True,
        ),
        expand=expand,
    )


def open_zoom_dialog(page: ft.Page, api: ApiClient, src: str | None, width: int, size: str = "w1280") -> None:
    """Show `src` full-size in a dialog. Shared by every tap-to-zoom backdrop/poster.

    The actual TMDB image rarely matches a caller-guessed aspect ratio (16:9
    for backdrops/stills, 2:3 for posters) exactly, so forcing the Image
    into a fixed-size box with `BoxFit.CONTAIN` used to letterbox it,
    padding the dialog out with empty themed-bgcolor bands that added no
    value. Instead, only `width` is fixed and the height is left for Flet to
    derive from the image's own aspect ratio, so the dialog hugs the image
    exactly.
    """
    if not src:
        return
    big = api.poster_src(src, size=size)
    if not big:
        return
    dialog = ft.AlertDialog(
        content=ft.Container(
            width=width,
            border_radius=12,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Image(
                src=big,
                width=width,
                fit=ft.BoxFit.CONTAIN,
                error_content=ft.Icon(ft.Icons.BROKEN_IMAGE, size=40),
            ),
        ),
        content_padding=8,
    )
    page.show_dialog(dialog)


def backdrop_banner(
    page: ft.Page,
    api: ApiClient,
    backdrop_url: str | None,
    overlay_content: ft.Control | None = None,
    edit_button: ft.Control | None = None,
    height: int = 230,
    zoom_width: int = 780,
    size: str = "w780",
    zoom_size: str = "w1280",
) -> ft.Container | None:
    """Full-bleed art + bottom scrim + tap-to-zoom banner, used for both media
    backdrops and episode stills so the two behave identically.

    `size`/`zoom_size` must match the TMDB buckets the image kind actually
    supports (see `_tmdb_resize`'s docstring in api_client.py) — episode
    stills only go up to w300/original, unlike backdrops (w780/w1280).
    """
    if not backdrop_url:
        return None

    stack_controls = [
        ft.Container(
            content=poster_image(
                api, backdrop_url, ft.Icons.MOVIE, width=None, height=None, size=size, border_radius=0, expand=True
            ),
            top=0,
            left=0,
            right=0,
            bottom=0,
        ),
        # darkens toward the bottom so overlay content sitting on top of the
        # art stays legible over any backdrop
        ft.Container(
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=[
                    ft.Colors.with_opacity(0, ft.Colors.BLACK),
                    ft.Colors.with_opacity(0.85, ft.Colors.BLACK),
                ],
                stops=[0.35, 1.0],
            ),
            top=0,
            left=0,
            right=0,
            bottom=0,
        ),
    ]
    if overlay_content is not None:
        stack_controls.append(ft.Container(left=14, right=14, bottom=14, content=overlay_content))
    if edit_button is not None:
        stack_controls.append(edit_button)

    return ft.Container(
        height=height,
        border_radius=16,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        # a single GestureDetector wraps the whole banner so every pixel is
        # tappable (a plain Container with a decoration, like the darkening
        # gradient, otherwise claims hit-testing over its full rect and
        # blocks taps from reaching anything beneath it); nested
        # GestureDetector/on_click controls (poster, edit badge) still win
        # over this general zoom tap within their own bounds
        content=ft.GestureDetector(
            content=ft.Stack(stack_controls),
            on_tap=lambda e: open_zoom_dialog(page, api, backdrop_url, zoom_width, size=zoom_size),
            mouse_cursor=ft.MouseCursor.CLICK,
        ),
    )


def corner_edit_button(icon: str, tooltip: str, on_click, **position) -> ft.Container:
    """Small, dim badge — present but easy to look past. A plain Container
    (not IconButton, which keeps its ~40px Material tap target no matter how
    small icon_size is) so the circle is actually as small as it looks;
    opacity dims icon + circle together so it stays subtle in both light and
    dark themes. Shared by every "change poster/backdrop/still" affordance."""
    return ft.Container(
        width=24,
        height=24,
        border_radius=12,
        bgcolor=ft.Colors.BLACK,
        opacity=0.45,
        alignment=ft.Alignment.CENTER,
        ink=True,
        tooltip=tooltip,
        on_click=on_click,
        content=ft.Icon(icon, color=ft.Colors.WHITE, size=13),
        **position,
    )


def make_follow_button(
    user: dict,
    user_id: int,
    api: ApiClient,
    page: ft.Page,
    _,
    notify,
    on_done,
    *,
    icon_color: str | None = None,
    visible: bool = True,
) -> ft.IconButton:
    """Follow/unfollow toggle button for a user, pre-wired with toggle logic.

    ``on_done`` is called (no arguments) after the API call succeeds — typically
    a list-refresh or a full view reload. Shared by user_profile_view and the
    social view's user-tile so the icon selection, tooltip, and busy-guard are
    defined in one place.
    """
    btn = ft.IconButton(
        ft.Icons.CHECK_CIRCLE if user["is_following"] else ft.Icons.ADD_CIRCLE_OUTLINE,
        tooltip=_("Unfollow") if user["is_following"] else _("Follow"),
        icon_color=icon_color,
        visible=visible,
    )

    def do_toggle():
        if user["is_following"]:
            api.unfollow(user_id)
        else:
            api.follow(user_id)

    def on_click(e):
        run_action(
            page,
            api,
            do_toggle,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_done,
            busy_control=btn,
        )

    btn.on_click = on_click
    return btn


def open_alternate_image_picker(
    page: ft.Page,
    api: ApiClient,
    *,
    locked_title: str,
    locked_text: str,
    dialog_title: str,
    success_text: str,
    preview_width: int,
    preview_height: int,
    tmdb_alternates: Callable[[], list[dict]] | None,
    apply_tmdb: Callable[[str], dict],
    apply_upload: Callable[[bytes], dict] | None = None,
    clear_custom: Callable[[], dict] | None = None,
    restore_label: str | None = None,
    alternates_label: str = "",
    no_alternates_label: str = "",
    load_error_label: str = "",
    current_url: str | None = None,
    on_changed: Callable[[dict], None],
) -> None:
    """Premium-gated "pick an image" dialog: a grid of TMDB alternates and
    (optionally) an upload button and a "restore default" button. Shared by
    the poster, backdrop and episode-still pickers — they differ only in
    which endpoints they call and what they call the image, not in how the
    dialog behaves. `current_url`, when given, marks whichever alternate
    tile matches it as the active one — compared by TMDB filename, not the
    full URL, since the same underlying image is fetched at different size
    buckets depending on context (e.g. a default episode still is `w300`
    while this picker's own alternates are `original`)."""
    _ = tr(page)
    notify = make_notifier(page)

    def _same_tmdb_image(url: str, other: str) -> bool:
        return url.rsplit("/", 1)[-1] == other.rsplit("/", 1)[-1]

    def show_locked():
        from branding import premium_icon

        dialog = ft.AlertDialog(
            title=ft.Text(locked_title),
            content=ft.Text(locked_text),
            actions=[
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.pop_dialog()),
                ft.TextButton(
                    _("About premium"),
                    icon=premium_icon(size=18),
                    on_click=lambda e: (page.pop_dialog(), page.navigate("/premium")),
                ),
            ],
        )
        page.show_dialog(dialog)

    def show_picker():
        holder: dict = {}
        status_text = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        buttons: list[ft.Control] = []
        # (detector, its real tap handler) for every alternate tile — kept
        # separate from the detector's own `on_tap` so set_busy() can blank
        # it out and restore the exact same handler afterwards, without
        # caring whether that tile is also the current-selection one (whose
        # handler is already None and should stay that way).
        tile_taps: list[tuple[ft.GestureDetector, Callable | None]] = []
        busy_overlay = ft.Container(
            content=loading_row(page),
            alignment=ft.Alignment.CENTER,
            bgcolor=ft.Colors.with_opacity(0.6, ft.Colors.SURFACE),
            visible=False,
        )
        close_button = ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: page.pop_dialog())

        def set_status(msg: str, error: bool = False):
            status_text.value = msg
            status_text.color = ft.Colors.ERROR if error else ft.Colors.ON_SURFACE_VARIANT
            page.update()

        def set_busy(busy: bool):
            # tiles/buttons stay disabled and the grid dims under a spinner
            # for the whole round trip — otherwise the only feedback was a
            # small status line, easy to miss, with nothing stopping a
            # second tap while the first was still in flight.
            busy_overlay.visible = busy
            close_button.disabled = busy
            for b in buttons:
                b.disabled = busy
            for detector, tap in tile_taps:
                detector.content.opacity = 0.4 if busy else 1.0
                detector.mouse_cursor = (
                    ft.MouseCursor.BASIC if busy else (ft.MouseCursor.CLICK if tap else ft.MouseCursor.BASIC)
                )
                detector.on_tap = None if busy else tap
            page.update()

        def finish():
            page.pop_dialog()
            notify(success_text)
            on_changed(holder["item"])

        def apply(call):
            set_busy(True)

            def on_error(msg: str):
                set_busy(False)
                set_status(msg, error=True)

            run_action(
                page,
                api,
                lambda: holder.__setitem__("item", call()),
                on_error=on_error,
                unreachable_msg=_("Cannot reach server"),
                on_success=finish,
            )

        def choose_tmdb(url: str):
            set_status(_("Applying…"))
            apply(lambda: apply_tmdb(url))

        def upload_bytes(raw: bytes):
            set_status(_("Applying…"))
            apply(lambda: apply_upload(raw))

        def clear(e):
            apply(clear_custom)

        grid = ft.Row(wrap=True, spacing=8, run_spacing=8)
        grid_holder = ft.Column([], spacing=6)

        def load_alternates():
            try:
                alternates = tmdb_alternates()
            except Exception:
                log_api_failure(_log, "could not load alternate images")
                grid_holder.controls = [ft.Text(load_error_label, color=ft.Colors.ERROR)]
                page.update()
                return
            tile_taps.clear()
            tiles = []
            for a in alternates:
                src = api.poster_src(a["preview_url"])
                if not src:
                    continue
                is_current = current_url is not None and _same_tmdb_image(a["url"], current_url)
                tap = None if is_current else (lambda e, u=a["url"]: choose_tmdb(u))
                # A same-hue border competes with the photo's own colors and
                # can vanish against a matching background (reported:
                # invisible on a gold/yellow poster) — a solid-fill mat
                # behind the image reads as a frame regardless of what's in
                # the picture. The mat eats into the image's own box (rather
                # than growing the tile) so every tile keeps the same
                # footprint in the grid.
                mat = 3 if is_current else 0
                image = ft.Container(
                    content=ft.Image(
                        src=src,
                        width=preview_width - 2 * mat,
                        height=preview_height - 2 * mat,
                        fit=ft.BoxFit.COVER,
                        border_radius=6,
                    ),
                    border_radius=6,
                )
                if is_current:
                    image = ft.Container(
                        content=image,
                        padding=mat,
                        bgcolor=ft.Colors.PRIMARY,
                        border_radius=8,
                    )
                detector = ft.GestureDetector(
                    content=image,
                    on_tap=tap,
                    mouse_cursor=ft.MouseCursor.CLICK if tap else ft.MouseCursor.BASIC,
                )
                tile_taps.append((detector, tap))
                if is_current:
                    tiles.append(
                        ft.Stack(
                            [
                                detector,
                                ft.Container(
                                    content=ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.PRIMARY, size=18),
                                    bgcolor=ft.Colors.WHITE,
                                    border_radius=999,
                                    padding=2,
                                    top=1,
                                    right=1,
                                ),
                            ],
                            width=preview_width,
                            height=preview_height,
                        )
                    )
                else:
                    tiles.append(detector)
            grid.controls = tiles
            grid_holder.controls = (
                [ft.Text(alternates_label, size=13, weight=ft.FontWeight.W_500), grid]
                if tiles
                else [ft.Text(no_alternates_label, color=ft.Colors.ON_SURFACE_VARIANT)]
            )
            page.update()

        top_row = []
        if apply_upload is not None:
            pick_file = image_file_picker(page, upload_bytes, set_status, _)
            upload_button = ft.OutlinedButton(_("Upload image"), icon=ft.Icons.UPLOAD_FILE, on_click=pick_file)
            buttons.append(upload_button)
            top_row.append(upload_button)
        if clear_custom is not None:
            restore_button = ft.OutlinedButton(restore_label, icon=ft.Icons.RESTORE, on_click=clear)
            buttons.append(restore_button)
            top_row.append(restore_button)

        content = ([ft.Row(top_row, wrap=True, spacing=8)] if top_row else []) + [status_text]
        if tmdb_alternates is not None:
            grid_holder.controls = [loading_row(page)]
            content.append(grid_holder)
            page.run_thread(load_alternates)

        dialog = ft.AlertDialog(
            title=ft.Text(dialog_title),
            content=ft.Stack(
                [
                    ft.Column(content, tight=True, width=420, scroll=ft.ScrollMode.AUTO, height=460),
                    busy_overlay,
                ],
                width=420,
                height=460,
            ),
            actions=[close_button],
        )
        page.show_dialog(dialog)

    def check_premium():
        try:
            me = api.me()
        except Exception:
            log_api_failure(_log, "could not check premium state")
            notify(_("Cannot reach server"), error=True)
            return
        if me.get("is_premium"):
            show_picker()
        else:
            show_locked()

    page.run_thread(check_premium)
