#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 09:24:59.333627
Revised: 2026/12/20 22:52:29.077719

Small UI helpers shared across views: snackbars, loading placeholders,
and poster images with an icon fallback.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B40 lands.

import asyncio
import logging
import re
from collections.abc import Callable
from functools import partial
from pathlib import Path
from urllib.parse import urlsplit

import flet as ft
import httpx

from api_client import ApiClient, ApiError, StaleSessionError, log_api_failure
from branding.text_colors import page_text_shade, text_error, text_user_colour
from i18n import tr
from i18n.server_text import server_text
from image_disk_cache import cached_path, warm
from views.auth.current_account import awaits_confirmation, open_confirm_email
from views.file_intake import FileIntake
from views.lazy_list import update_with_row

_log = logging.getLogger(__name__)

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)  # flet won't create it, and uploads fail without it


# Size reason: over the limits until BACKLOG B40 splits it.
def image_file_picker(page: ft.Page, on_bytes: Callable[[bytes], None], set_status: Callable[..., None], _) -> Callable:
    """FilePicker wired for a single image file; returns the async pick()
    entry point. Shared by the avatar picker and the premium custom-poster
    picker. `on_bytes` runs on a worker thread (see FileIntake)."""
    intake = FileIntake(page, UPLOAD_DIR, lambda data, name: on_bytes(data), set_status)

    async def pick(e=None):
        if not await intake.pick(["png", "jpg", "jpeg", "webp"]):
            set_status(_("No file selected"))

    return pick


def navigate_safe(page: ft.Page, route: str | Callable[[], str]) -> None:
    """Thread-safe equivalent of `page.navigate()`.

    `page.navigate()` calls `asyncio.create_task()`, which needs a running
    event loop *in the calling thread*. That's true for on_click handlers,
    but not for code running via `page.run_thread` (e.g. a view's `load()`,
    or a `run_action` on_success/on_error callback) — there it raises
    "no running event loop" and the navigation silently never happens.
    Route through `page.run_task`, which schedules onto the page's own loop
    from any thread, and is safe to call from the UI thread too.

    A callable `route` is called on the page's loop, right before the
    navigation, so whatever it changes (the view history) changes in the
    same step as the navigation.
    """

    async def _go():
        await page.push_route(route() if callable(route) else route)

    page.run_task(_go)


def handle_401(page: ft.Page, api: ApiClient, err: ApiError) -> bool:
    """Expired/invalid session: drop the token and bounce to /login.

    Returns True when the error was a 401 and was handled — the caller
    should simply return; any other ApiError is the caller's to render. Also
    True for the answer to a request of a session that already ended: nothing
    on the screen of the next one should show it.
    """
    if isinstance(err, StaleSessionError):
        return True
    if err.status_code == 401:
        api.logout()
        navigate_safe(page, "/login")
        return True
    return False


def api_error_message(
    err: BaseException, _: Callable[[str], str], unreachable: str | None = None, *, context: str = ""
) -> str:
    """What a user is shown for a failed call, and the one place it is logged.

    A server `detail` is shown in the user's language through
    i18n/server_text.py. An answer without one (an HTML error page, a
    plain-text 500), or with one the app has no words for, never reaches the
    UI: it becomes a generic line with the HTTP status. A transport
    failure says the server can't be reached (`unreachable` overrides that
    line where a view has a more specific one). An answer to a request of a
    session that has ended says so. Anything else is a bug: it is logged with
    its traceback and shown as "Something went wrong". Callers must not log
    the same failure again; `context` (what was being fetched, never user
    input) goes into that one log line instead.
    """
    where = f" ({context})" if context else ""
    if isinstance(err, StaleSessionError):
        _log.info("answer to a request of a session that has ended%s: %s", where, err.detail)
        return _("Your session has ended. Please try again.")
    if isinstance(err, ApiError):
        _log.info("server answered HTTP %s%s", err.status_code, where)
        _log.debug("server detail: %s", err.detail)
        shown = server_text(err.detail, _) if err.detail else None
        if shown is not None:
            return shown
        if err.detail:
            _log.warning("server detail (HTTP %s) has no words in the app; the generic line is shown", err.status_code)
        return _("The server returned an error (HTTP {status}). Please try again.").format(status=err.status_code)
    if isinstance(err, httpx.TransportError):
        _log.warning("server unreachable%s: %s", where, err)
        return unreachable or _("Cannot reach server")
    _log.error("unexpected failure%s", where, exc_info=err)
    return _("Something went wrong")


def gone_line(err: BaseException, _: Callable[[str], str], gone: str | None) -> str | None:
    """The line a caller names for a 404 (`gone`, a key: the thing was deleted meanwhile), or None when the
    server's own words are to be shown. api_error_message handles every other answer."""
    if gone is None or not isinstance(err, ApiError) or err.status_code != 404:
        return None
    _log.info("server answered HTTP 404 for something the user acted on: shown as deleted meanwhile")
    return _(gone)


def open_user_profile(page: ft.Page, user_id: int) -> None:
    """Jump to another user's public profile; /user reads the id back from
    the session store. Shared by every place a user can be tapped (feed,
    search, following list, comment authors)."""
    page.session.store.set("profile_user_id", user_id)
    page.navigate("/user")


def go_back(page: ft.Page, fallback: str) -> None:
    """Return to the previous screen in the view history (mirroring the
    hardware back button), so screens reachable from several places go back
    to where the user actually came from. `fallback` is used when this is
    the first screen in the history. The screen returned to is rebuilt, so
    it reloads its data. Callable from the UI thread and from a worker: the
    history pop and the navigation both happen on the page's loop, together."""

    def _previous_route() -> str:
        if len(page.views) > 1:
            page.views.pop()
            return page.views[-1].route
        return fallback

    navigate_safe(page, _previous_route)


def back_button(page: ft.Page, fallback: str) -> ft.IconButton:
    """AppBar back arrow: see `go_back`."""
    return ft.IconButton(ft.Icons.ARROW_BACK, tooltip=tr(page)("Back"), on_click=lambda e: go_back(page, fallback))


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
    from branding import LOGO_B64, LOGO_LIGHT_B64, Look, draw_frames_for, interactive_mark, page_look
    from branding.mark_gesture import MarkLook, MarkOptions

    look = page_look(page)
    b64 = (LOGO_LIGHT_B64 if look is Look.LIGHT else LOGO_B64) or LOGO_B64

    mark = interactive_mark(
        MarkLook(b64, draw_frames_for(page), None, look),
        46,
        MarkOptions(auto_draw=auto_draw, on_tap=lambda e: page.navigate("/home")),
    )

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
    rather than leaving bgcolor unset — an unset SnackBar bgcolor falls back
    to Flutter's own Material default (a light neutral) instead of this
    app's ColorScheme, so on a dark theme it renders as a pale box no matter
    how the rest of the screen looks."""

    # Size reason: over the limits until BACKLOG B40 splits it.
    def notify(
        msg: str,
        error: bool = False,
        duration_ms: int | None = None,
        *,
        action: str | None = None,
        on_action: Callable | None = None,
    ) -> None:
        from branding.themes import surface_colors

        bg, fg = (ft.Colors.ERROR, ft.Colors.ON_ERROR) if error else surface_colors(page)
        page.show_dialog(
            ft.SnackBar(
                ft.Text(msg, color=fg),
                bgcolor=bg,
                duration=duration_ms if duration_ms is not None else 4000,
                action=action,
                on_action=on_action,
            )
        )

    return notify


def close_dialog(page: ft.Page, dialog: ft.AlertDialog) -> None:
    """Close this dialog, whatever opened after it. Never `page.pop_dialog`: it
    closes what opened last, and a SnackBar counts, so a message shown over the
    dialog was closed in its place. Closing one already dismissed is harmless."""
    dialog.open = False
    page.update()


def halo_style(color: str | None) -> ft.TextStyle | None:
    """The glow behind text in a user-picked color that could vanish into the
    surface (white on light, black on dark): the same one usernames get."""
    from branding import _name_halo, needs_halo

    return _name_halo() if color and needs_halo(color) else None


def accent_text_style(color: str) -> ft.TextStyle:
    """Style for text (a span) in a user-picked accent color, lifted to a shade readable on the app's surfaces
    (text_user_colour), with the halo when that shade could still vanish into the surface. A `Text` takes the
    two apart (`color=` plus `style=halo_style(shade)`); a span takes them together."""
    shade = text_user_colour(color) or color
    halo = halo_style(shade)
    return ft.TextStyle(color=shade, shadow=halo.shadow if halo else None)


def countdown_pill(label: str, color: str) -> ft.Container:
    """Tinted pill for a countdown/label badge — shared by upcoming_view's
    rows and appearance_colors_view's preview of the same premium color, so
    the two never drift apart."""
    shade = text_user_colour(color) or color  # the text is readable on the surface; the tint keeps the raw colour
    return ft.Container(
        content=ft.Text(label, size=12, weight=ft.FontWeight.BOLD, color=shade, style=halo_style(shade)),
        padding=ft.Padding(10, 6, 10, 6),
        border_radius=20,
        bgcolor=ft.Colors.with_opacity(0.12, color),
    )


_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_valid_hex_color(value: str) -> bool:
    """`#rrggbb` check shared by every color-entry field/validator in the
    app, so "what counts as a valid hex color" can't drift between them."""
    return bool(_HEX_COLOR_RE.fullmatch(value))


# Size reason: over the limits until BACKLOG B40 splits it.
def color_swatch(
    color: str | None,
    selected: bool,
    on_pick: Callable[[str | None], None],
    size: int = 32,
    default_color: str | None = None,
    key: str | None = None,
) -> ft.Container:
    """One tappable circle: a real color, or (color=None) the "clear/no
    override" slot. Shared by every premium color picker (status colors,
    pill colors, home progress colors, custom theme builder) so the swatch
    look/behavior never drifts between them.

    `default_color` is what that "no override" slot actually resolves to —
    the theme's own value for whatever this picker is overriding. When it's
    known, the slot fills with that color (dimmed, with a replay icon over
    it) instead of a flat, contextless block icon, so the slot itself shows
    what "no override" currently means rather than making the user recall
    or go check. Left as the plain block icon (unfilled) when no resolved
    default is available to show.

    `key` — a stable Flutter widget key (see `color_swatch_row`'s
    `key_prefix`). Without one, this circle and the neighboring hex field
    have no explicit identity for the client to key reconciliation off of,
    which is the suspected cause of a confirmed rendering bug (see
    TODO.md) where the hex field's displayed text flips to a
    just-clicked preset's code even though no Python code path ever writes
    to it."""
    if color is None and default_color:
        inner = ft.Icon(ft.Icons.REPLAY, size=size // 2, color=ft.Colors.ON_SURFACE_VARIANT)
        bgcolor = default_color
        opacity = 0.6
    elif color is None:
        inner = ft.Icon(ft.Icons.BLOCK, size=size // 2, color=ft.Colors.ON_SURFACE_VARIANT)
        bgcolor = None
        opacity = 1.0
    else:
        inner = None
        bgcolor = color
        opacity = 1.0
    swatch = ft.Container(
        content=inner,
        width=size,
        height=size,
        border_radius=size / 2,
        bgcolor=bgcolor,
        border=ft.Border.all(3, ft.Colors.ON_SURFACE) if selected else ft.Border.all(1, ft.Colors.OUTLINE),
        on_click=lambda e, c=color: on_pick(c),
        opacity=opacity,
        ink=True,
        tooltip=color,
        key=key,
    )

    def set_selected(is_selected: bool):
        swatch.border = ft.Border.all(3, ft.Colors.ON_SURFACE) if is_selected else ft.Border.all(1, ft.Colors.OUTLINE)

    swatch.data = {"set_selected": set_selected, "color": color}
    return swatch


# Size reason: over the limits until BACKLOG B40 splits it.
def color_swatch_row(
    current: str | None,
    palette: list[str],
    on_pick: Callable[[str | None], None],
    allow_clear: bool = True,
    size: int = 32,
    trailing: list[ft.Control] | None = None,
    default_color: str | None = None,
    key_prefix: str | None = None,
) -> ft.Row:
    """A row of `color_swatch` circles for every palette color, plus an
    optional leading "clear" swatch (color=None, see `color_swatch`'s
    `default_color` for what it shows). `trailing` controls (the hex field)
    get appended into this same Wrap — a Wrap always sizes itself to the
    full width its parent gives it to decide where to break lines,
    regardless of what's in it, so folding the field in here keeps every
    full line of swatches at full width and only touches the last,
    already-partial line — unlike putting the field in a side-by-side
    `expand` column, which reserves its width out of every line instead of
    just the last one.

    Built once and meant to stay built: the returned Row carries `set_
    current(color)` in `.data` (`row.data["set_current"]`) — callers should
    build this row exactly once and, on every later pick, call `set_
    current` instead of reassigning `.controls` from a fresh call to this
    function. Swapping `.controls` for a wholesale-rebuilt list (even one
    that reuses the same `trailing` control objects by reference) means the
    client has to reconcile a batch of brand-new sibling controls in the
    same update that touches nothing on the reused ones — for a `trailing`
    hex field/dot that's supposed to stay untouched by a palette pick,
    that's an unnecessary risk to take on every single pick. `set_current`
    instead only ever flips each swatch's own `set_selected` in place, so a
    palette pick never sends anything for `trailing` at all.

    `key_prefix`, when given, seeds a stable, distinct Flutter `key` for
    every swatch (`f"{key_prefix}:swatch:{color}"`) plus the row itself —
    see `color_swatch`'s docstring for why: without explicit keys, this row
    and `trailing`'s hex field share no identity the client can use to keep
    reconciliation from conflating them, the suspected mechanism behind a
    confirmed hex-field rendering bug (TODO.md)."""

    def _key(suffix: str) -> str | None:
        return f"{key_prefix}:{suffix}" if key_prefix else None

    clear = (
        [color_swatch(None, current is None, on_pick, size, default_color, key=_key("swatch:clear"))]
        if allow_clear
        else []
    )
    swatches = clear + [color_swatch(c, c == current, on_pick, size, key=_key(f"swatch:{c}")) for c in palette]
    by_color = {s.data["color"]: s for s in swatches}

    def set_current(new_current: str | None):
        for color, swatch in by_color.items():
            swatch.data["set_selected"](color == new_current)

    row = ft.Row(
        swatches + (trailing or []),
        wrap=True,
        spacing=8,
        run_spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        key=_key("row"),
    )
    row.data = {"set_current": set_current}
    return row


# Size reason: over the limits until BACKLOG B40 splits it.
def hex_color_field(
    page: ft.Page, current: str | None, on_pick: Callable[[str], None], key: str | None = None
) -> ft.TextField:
    """Typed hex-code entry — how a color outside the curated palette gets
    set: type the 6 hex digits and, once they parse, it's applied the same
    as tapping a swatch (`on_pick` below), passed through as a full
    `#rrggbb` string same as everywhere else in the app. The leading `#`
    is a fixed `prefix` (plain text, not part of the editable value), so
    `max_length=6` caps entry at exactly the digits a hex color actually
    has — typing can't run past a valid code the way it could when the
    `#` itself counted against a length of 7.

    No color indicator built into the field itself — see
    `hex_field_with_swatch()` below for that. Three separate attempts at
    embedding one (`prefix`, `prefix_icon`, `suffix_icon` — the last with
    its size constraints zeroed, the documented fix explore_view.py's
    search field uses for its own icon) all rendered as an oval/rounded
    rectangle instead of a true circle: Material's icon slot doesn't
    reliably preserve a custom control's exact `border_radius`, no matter
    how its constraints are tuned. A plain sibling control outside the
    field's decoration entirely is the only way that's actually rendered
    correctly.

    The clear (×) button *is* a `suffix_icon`, unlike the color dot —
    it's a built-in `IconButton`, not a custom-shaped control, so it
    doesn't hit that same rendering bug (same as the `×` on explore_view.py's
    search field, which uses the identical pattern).

    At 124 with the original 10px left padding and the default IconButton
    footprint, the dead space between the value and the × was wide enough
    to look unintentional (screenshot-confirmed). Shrinking `width` to
    close that gap instead of shrinking the padding turned out to clip the
    6th digit — the field's content area (width minus prefix, padding, and
    the suffix box) has to fit "rrggbb" in full, so `width` itself has to
    stay put. The gap is closed from the other two ends instead:
    `content_padding.left` shrunk from 10 to 6 (less dead air before `#`),
    and the suffix `IconButton` given `padding=0` + zeroed `size_
    constraints` of its own — `suffix_icon_size_constraints` only zeroes
    the *slot* Material reserves for it, the button's own default padding
    was still puffing the icon back out inside that slot."""
    _ = tr(page)
    digits = (current or "").removeprefix("#")

    def clear_field(e):
        field.value = ""
        field.on_change(e)

    field = ft.TextField(
        value=digits,
        hint_text="rrggbb",
        dense=True,
        width=108,
        max_length=6,
        counter="",
        prefix="#",
        content_padding=ft.Padding(left=6, right=0, top=0, bottom=0),
        suffix_icon=ft.IconButton(
            ft.Icons.CLOSE,
            icon_size=16,
            padding=0,
            size_constraints=ft.BoxConstraints(min_width=0, min_height=0),
            tooltip=_("Clear"),
            on_click=clear_field,
        ),
        suffix_icon_size_constraints=ft.BoxConstraints(min_width=0, min_height=0),
        text_style=ft.TextStyle(font_family="monospace", size=12),
        key=key,
    )

    def on_change(e):
        digits = field.value or ""
        value = f"#{digits}"
        if digits == "":
            field.error = None
        elif _HEX_COLOR_RE.fullmatch(value):
            field.error = None
            on_pick(value)
        else:
            field.error = _("Must be 6 hex digits")
        # Always flushed, even on the valid-digits branch (previously only
        # the empty/invalid branches called this) — `hex_field_with_swatch`
        # wraps this `on_change` to also move its own dot's color/opacity
        # on every keystroke, and relied on this function's own page.update()
        # to push that. Without it those dot changes stayed dirty on the
        # Python side, un-flushed, until some *later* unrelated pick finally
        # called page.update() and swept them up together with that pick's
        # own changes in a single batch — multiple sibling controls in the
        # same swatch Wrap all patched in one update. That's the exact
        # shape of update the confirmed hex-field rendering bug (see
        # TODO.md) was reproduced under; flushing on every keystroke
        # keeps each pick's update batch to just that pick's own change.
        page.update()

    field.on_change = on_change
    return field


# Size reason: over the limits until BACKLOG B40 splits it.
def hex_field_with_swatch(  # noqa: PLR0915 until BACKLOG B40 splits it
    page: ft.Page,
    current: str | None,
    on_pick: Callable[[str], None],
    default_color: str | None = None,
    key_prefix: str | None = None,
) -> list[ft.Control]:
    """`color_swatch()` and `hex_color_field()` — see `hex_color_field()`'s
    docstring for why the swatch isn't embedded inside the field itself.
    `size=32` matches `color_swatch_row`'s own default, so this reads as
    one of the palette circles rather than a smaller stand-in.

    Previously returned as a flat `[swatch, field]` pair so `color_swatch_
    row`'s Wrap could break the line between them like it does between any
    two swatches — but that made the swatch indistinguishable from just
    another palette pick: it sat the same 8px away from the field as it did
    from its other neighbors, so nothing signaled it was a *readout of the
    field* rather than one more selectable color. Now wrapped in a single
    tight sub-`Row` (spacing=4, tighter than the row's own 8px) so the pair
    visually reads as one unit — trading back the rare case where the two
    no longer split across a wrap line on their own, in favor of the dot's
    ownership being unambiguous at a glance.

    The dot itself still isn't enough once the current color happens to be
    a muted/grey tone (a palette swatch and this readout then look like the
    same neutral circle side by side, screenshot-confirmed). Built directly
    rather than via `color_swatch()` so it can carry a 2px PRIMARY ring
    (vs. every palette swatch's 1px OUTLINE) plus a small pencil badge in
    the bottom-right corner — a shape/color cue that survives regardless of
    what color is actually being previewed, unlike relying on the color
    itself to stand out.

    Wrapped again in an outer `Container` with `margin.left=8` on top of
    the row's own `spacing=8` between items — the extra 8px reads as a
    deliberate gap ahead of this group specifically, separating it from
    the palette swatches, rather than just another evenly-spaced swatch
    slot in the Wrap.

    The returned Container carries a `set_active(bool)` callback in its
    `.data` (`container.data["set_active"]`) — `color_picker_with_hex`
    pulls it out to flip the dot's ring to the same 3px selected style a
    palette swatch gets, for exactly one of "a palette swatch" or "this
    field" at a time, without needing to rebuild the field itself (which
    would wipe out whatever the user has typed into it).

    Typing valid hex digits only moves the dot's own preview (color, icon,
    opacity) — it does *not* call `on_pick`. `on_pick` fires only when the
    dot itself is clicked, committing whatever's currently typed (or the
    "no override" default if the field's empty). This keeps typing a color
    from firing a PATCH on every keystroke that happens to parse, and keeps
    the dot's role unambiguous: it's the one control that actually applies
    the field's contents, distinct from a palette swatch (which applies
    itself immediately on click, no separate commit step).

    Fully one-directional the other way too: a palette pick landing never
    touches this field or its dot, even though that pick just became the
    new current color. The field is a *hex entry box*, not a readout of
    whatever's currently selected — showing it stale after a palette pick
    is the deliberate trade-off for it never getting silently overwritten
    out from under someone mid-type."""
    _ = tr(page)

    def _key(suffix: str) -> str | None:
        return f"{key_prefix}:{suffix}" if key_prefix else None

    pending = {"value": current}
    field = hex_color_field(page, current, lambda c: None, key=_key("field"))

    def _swatch_content(hex_value: str | None) -> ft.Control | None:
        if hex_value:
            return None
        icon = ft.Icons.REPLAY if default_color else ft.Icons.BLOCK
        return ft.Icon(icon, size=16, color=ft.Colors.ON_SURFACE_VARIANT)

    def commit(e):
        on_pick(pending["value"])

    dot = ft.Container(
        content=_swatch_content(current),
        width=32,
        height=32,
        border_radius=16,
        bgcolor=current or default_color,
        border=ft.Border.all(2, ft.Colors.PRIMARY),
        opacity=1.0 if current else (0.6 if default_color else 1.0),
        on_click=commit,
        ink=True,
        tooltip=_("Apply this hex color"),
        key=_key("dot"),
    )
    badge = ft.Container(
        content=ft.Icon(ft.Icons.EDIT, size=9, color=ft.Colors.ON_PRIMARY),
        width=14,
        height=14,
        border_radius=7,
        bgcolor=ft.Colors.PRIMARY,
        border=ft.Border.all(1.5, ft.Colors.SURFACE),
        alignment=ft.Alignment.CENTER,
    )
    preview = ft.Stack([dot, ft.Container(content=badge, right=-2, bottom=-2)], width=32, height=32)
    field_on_change = field.on_change

    def on_change(e):
        digits = field.value or ""
        if digits == "":
            pending["value"] = None
            dot.bgcolor = default_color
            dot.opacity = 0.6 if default_color else 1.0
            dot.content = _swatch_content(None)
        elif _HEX_COLOR_RE.fullmatch(f"#{digits}"):
            pending["value"] = f"#{digits}"
            dot.bgcolor = f"#{digits}"
            dot.opacity = 1.0
            dot.content = _swatch_content(dot.bgcolor)
        field_on_change(e)

    field.on_change = on_change

    def set_active(active: bool):
        dot.border = ft.Border.all(3, ft.Colors.ON_SURFACE) if active else ft.Border.all(2, ft.Colors.PRIMARY)

    wrapper = ft.Container(
        content=ft.Row(
            [preview, field],
            spacing=4,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            key=_key("preview-row"),
        ),
        margin=ft.Margin(left=8, top=0, right=0, bottom=0),
        key=_key("wrapper"),
    )
    wrapper.data = {"set_active": set_active}
    return [wrapper]


# Size reason: over the limits until BACKLOG B40 splits it.
def trailing_hex_field(
    page: ft.Page,
    current: str | None,
    on_pick: Callable[[str], None],
    default_color: str | None = None,
    key_prefix: str | None = None,
) -> list[ft.Control]:
    """`hex_field_with_swatch()` for appending as `color_swatch_row`'s
    `trailing` — pass it unpacked (`trailing=trailing_hex_field(...)`, not
    `trailing=[trailing_hex_field(...)]`): it's a one-item list wrapping the
    swatch+field pair as a single grouped control."""
    return hex_field_with_swatch(page, current, on_pick, default_color, key_prefix=key_prefix)


# Size reason: over the limits until BACKLOG B40 splits it.
def synced_color_swatch_row(
    page: ft.Page,
    palette: list[str],
    current: str | None,
    on_pick: Callable[[str | None], None],
    allow_clear: bool = True,
    size: int = 32,
    default_color: str | None = None,
    key_prefix: str | None = None,
    on_change: Callable[[str | None], None] | None = None,
) -> ft.Row:
    """Swatch row + trailing hex field, kept in sync with each other (which
    swatch is ringed, whether the hex dot reads as "active", what the hex
    field itself is allowed to show) without the caller ever needing to
    rebuild anything on a pick. The state-tracking/sync core of
    `color_picker_with_hex` below, pulled out so `appearance_colors_view.
    py`'s per-status row — which wants the same swatch-row-with-hex-field
    but under its own custom mini-card preview instead of a plain label —
    can reuse it instead of re-deriving the same logic. That row used to do
    exactly that (hand-copied, not shared), which is how it kept the exact
    bug this function's `hex_current` filtering below fixes, after the fix
    had already landed here — see docs/design-decisions.md's "Same-session
    echo suppression" note and git history for the full story.

    `on_pick` is called with `None` from the clear swatch, or from the hex
    field's dot if it's clicked while the field is empty. `on_change`, if
    given, fires on *every* pick alongside the built-in sync (before
    `on_pick`) — for a caller with its own preview to move in lockstep,
    e.g. status_row's mini_card; omit it if the caller has nothing else to
    move.

    Self-contained rather than a pure render of `current`: the swatch row
    and the hex field's own "active" ring both need to move in response to
    *either* input, but neither the hex field nor the swatch row itself is
    ever rebuilt after the first call — only individual swatches' `set_
    selected` and the hex dot's `set_active` get flipped in place (see
    `color_swatch_row`'s docstring for why a wholesale `.controls` swap was
    dropped: the hex field object being *reused* across a rebuilt sibling
    list wasn't actually enough to keep it visually untouched by a palette
    pick). So picking a palette swatch never overwrites whatever the user
    has typed into the field — same one-directional model as custom_theme_
    builder_view.py's accent pickers ("clicking a swatch never writes back
    into this field"). Only actually typing in the field changes what's
    written into it; only actually clicking a swatch moves the swatch ring.
    Exactly one of "a palette swatch" or "the hex field" is ever marked
    active at a time — whichever one the current color didn't come from
    stays a plain, unmarked readout.

    The returned Row carries `set_value(color)` in its `.data` (`row.data
    ["set_value"]`) — an escape hatch for callers doing optimistic updates:
    if the PATCH triggered by a pick fails, the caller can roll the
    picker's own swatch ring / hex-active marker back to the pre-pick value
    without needing to rebuild (and thereby losing whatever the user has
    since typed into the hex field).

    `key_prefix` seeds a stable, distinct Flutter `key` for every swatch and
    the hex field/dot (see `color_swatch`'s docstring)."""
    state = {"value": current}

    def refresh():
        set_hex_active(state["value"] is not None and state["value"] not in palette)
        set_swatch_current(state["value"])

    def handle_pick(color: str | None):
        state["value"] = color
        refresh()
        if on_change:
            on_change(color)
        on_pick(color)

    def set_value(color: str | None):
        state["value"] = color
        refresh()
        if on_change:
            on_change(color)

    # Only seed the hex field/dot with `current` when it's actually a custom
    # value (not one of `palette`'s own swatches) — otherwise a color picked
    # via a palette swatch shows up pre-filled in the hex field on the next
    # mount (e.g. navigating away and back), even though the field was never
    # the one that set it. `state["value"]`/`refresh()` above already track
    # the *real* current value for the swatch ring and the hex-active
    # marker; this narrower `hex_current` only affects what the field itself
    # is allowed to claim as its own on a fresh build.
    hex_current = current if current not in palette else None
    hex_items = trailing_hex_field(page, hex_current, handle_pick, default_color, key_prefix=key_prefix)
    set_hex_active = hex_items[0].data["set_active"]
    swatch_row = color_swatch_row(
        current,
        palette,
        handle_pick,
        allow_clear,
        size,
        trailing=hex_items,
        default_color=default_color,
        key_prefix=key_prefix,
    )
    if allow_clear:
        swatch_row.controls[0].tooltip = tr(page)("Default")
    set_swatch_current = swatch_row.data["set_current"]
    set_hex_active(state["value"] is not None and state["value"] not in palette)

    swatch_row.data["set_value"] = set_value
    return swatch_row


# Size reason: over the limits until BACKLOG B40 splits it.
def color_picker_with_hex(
    page: ft.Page,
    label: str,
    palette: list[str],
    current: str | None,
    on_pick: Callable[[str | None], None],
    allow_clear: bool = True,
    default_color: str | None = None,
    key_prefix: str | None = None,
) -> ft.Column:
    """Label + swatch row + hex field, stacked — the common shape for a
    premium color picker that PATCHes immediately on every pick (status
    colors, pill colors, home progress colors). See `synced_color_swatch_
    row` above for the actual pick/sync logic this wraps.

    `default_color` — the theme's resolved value for whatever's being
    overridden here — makes the "no override" swatch and the hex readout
    dot show that color (dimmed) instead of a blank/block icon when nothing
    is overridden yet. Pass it whenever the caller actually has a resolved
    default to show; omit it and both fall back to the plain block icon.

    `key_prefix` defaults to `label` (already distinct between sibling
    pickers on the same screen, e.g. "Season progress color" vs "Series
    progress color") — pass an explicit one instead when two pickers on the
    same page could ever share a label."""
    key_prefix = key_prefix or label
    swatch_row = synced_color_swatch_row(
        page, palette, current, on_pick, allow_clear, default_color=default_color, key_prefix=key_prefix
    )
    column = ft.Column([ft.Text(label, size=13, weight=ft.FontWeight.W_500), swatch_row], spacing=6)
    column.data = {"set_value": swatch_row.data["set_value"]}
    return column


# Size reason: over the limits until BACKLOG B40 splits it.
def notice_row(icon: str, color: str, text: str, trailing: ft.Control | None = None) -> ft.Row:
    """Icon in its own tinted badge, next to the message — the shared look
    for every small inline notice in the app (paired with notice_card()
    below for the tinted background + accent bar around it), so they all
    read as one deliberate component rather than each screen inventing its
    own warning box.

    Without `trailing`, the text gets expand=True to fill the row (so long
    messages — confirm_email_view's account-state notices, say — wrap
    instead of overflowing). With `trailing`, that flips: the text sizes to
    its own content instead, and `trailing` itself is what gets expand=True.
    Reason: expand=True renders the text left-aligned *inside* its whole
    claimed width, so anything placed after an expanded text sits past a
    stretch of empty space rather than right next to the actual glyphs —
    exactly wrong for confirm_email_notice() below, which wants its chevron
    hugging the text. Handing the expansion to `trailing` instead means
    whatever's built there controls its own internal spacing — see that
    function's own spacer between its chevron and its dismiss button."""
    icon_badge = ft.Container(
        content=ft.Icon(icon, color=color, size=16),
        width=28,
        height=28,
        border_radius=8,
        bgcolor=ft.Colors.with_opacity(0.12, color),
        alignment=ft.Alignment.CENTER,
    )
    if trailing is None:
        return ft.Row(
            [icon_badge, ft.Text(text, size=13, expand=True)],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
    trailing.expand = True
    return ft.Row(
        [icon_badge, ft.Text(text, size=13), trailing],
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


# Size reason: over the limits until BACKLOG B40 splits it.
def notice_card(
    icon: str,
    color: str,
    text: str,
    *,
    trailing: ft.Control | None = None,
    on_click: Callable | None = None,
    width: int | None = None,
    margin: ft.Margin | None = None,
) -> ft.Container:
    """Tinted-fill card around notice_row(), with a left accent bar instead
    of a full outline. `width=None` (the default) leaves sizing to the
    parent: a Row's own default is to fill whatever width it's given, which
    is what confirm_email_notice() below relies on to span a screen edge to
    edge without needing the parent View's layout touched; pass a fixed
    width for a card that should stay put at its own size regardless (e.g.
    the centered auth-screen notices in confirm_email_view.py). Carries its
    own animate_opacity/animate_size so any later in-place property mutation
    (confirm_email_view's stale/account-state swaps, confirm_email_notice's
    own dismiss below) eases in instead of popping — a freshly *constructed*
    control still just appears in its initial state on first mount either
    way, since there's no "before" state to animate from until it's already
    on screen. clip_behavior keeps the collapse in animate_size clean
    instead of letting content spill past the shrinking bounds mid-animation.

    `on_click`, when given, is wired to this whole outer card — not to some
    inner sub-region — so its ink ripple fills the entire visible bar edge
    to edge on tap, matching what's actually clickable. Wiring it to just
    the icon+text portion instead (an earlier version of this did) leaves
    it sized to that short text via expand, so the ripple ends up covering
    a big rectangle of empty space between the text and `trailing` with
    nothing in it — reads as broken, not as a bigger tap target. A
    `trailing` IconButton (e.g. confirm_email_notice's dismiss) still gets
    to claim its own tap first — Flutter's gesture arena resolves to the
    more specific descendant control, not this container, so nesting one
    inside a clickable card is the normal, safe pattern here.

    A full outline in the accent color was tried here for the clickable
    case, to signal "tappable" without relying on the ink (which only
    shows up once actually pressed). Looked wrong once actually rendered:
    combined with the icon badge already using that color, it read as an
    alert/error box, out of place next to the plain, borderless cards the
    rest of the app uses for everything else. Left as the same plain
    left-bar treatment as every other notice instead — the chevron badge
    in `trailing` is what signals "tappable" now, not the card shape."""
    return ft.Container(
        content=notice_row(icon, color, text, trailing),
        width=width,
        margin=margin,
        padding=ft.Padding(left=14, top=12, right=10 if trailing else 14, bottom=12),
        border_radius=14,
        # A neutral surface, the same one profile_view's own section cards
        # use — not the accent color washed over the whole card at low
        # opacity (an earlier version did that). Alpha-blending a
        # saturated color at a few percent opacity onto a near-black dark
        # theme doesn't read as "a hint of that color" the way it would on
        # a lighter surface — it desaturates into a muddy, off-color tint
        # (SECONDARY's orange came out looking brown). The accent stays
        # confined to what's actually meant to draw the eye: the icon and
        # the left bar below, not the card's own base color.
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border=ft.Border(left=ft.BorderSide(3, color)),
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        on_click=on_click,
        ink=on_click is not None,
        animate_opacity=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
        animate_size=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
    )


# Size reason: over the limits until BACKLOG B40 splits it.
def confirm_email_notice(page: ft.Page) -> ft.Control:
    """The in-layout "please confirm your email" nudge, spliced into the
    top of qualifying screens (see main.py's _EMAIL_NOTICE_ROUTES) instead
    of shown as a SnackBar.

    A SnackBar is Material's widget for something transient — auto-hiding
    after a few seconds is the whole point — but this stays relevant for
    days (confirm_email_view.py's _GRACE_DAYS), and as a floating overlay
    it sits on top of whatever's scrolled to the bottom of the current
    screen (e.g. profile_view's last tile), covering it for as long as
    it's shown with no way to scroll clear of it — that content is already
    at max scroll offset. Laid out in-flow instead, it just pushes the
    rest of the screen's content down, so nothing is ever unreachable, and
    it can stay up until confirmed or dismissed instead of racing an
    arbitrary duration against whether the user noticed in time.

    Always returns a control — a zero-height one when there's nothing to
    show — so callers can splice it into their layout unconditionally.
    """
    if not awaits_confirmation(page) or getattr(page, "_email_confirm_dismissed", False):
        return ft.Container(height=0)
    _ = tr(page)
    # Populated right after `card` is built below — the dismiss handler
    # needs a reference to this exact mounted control to animate it out in
    # place; a plain closure over `card` isn't possible since `card` doesn't
    # exist yet at the point `action` (which wires dismiss) is built.
    card_ref: dict[str, ft.Container] = {}

    def dismiss(e):
        # Fades and collapses this exact control in place instead of a
        # reload_views() rebuild — a freshly *rebuilt* replacement (a zero-
        # height Container swapped in for a whole new View) has no "before"
        # state to animate from, so it would just pop out of existence
        # instantly. Mutating the mounted control's own properties lets its
        # animate_opacity/animate_size (see notice_card) actually ease it
        # away instead.
        page._email_confirm_dismissed = True
        card = card_ref["card"]
        card.opacity = 0
        card.update()

        async def collapse():
            await asyncio.sleep(0.18)  # let the fade (same 180ms) finish first
            card.height = 0
            card.padding = 0
            card.margin = ft.Margin()
            card.update()

        page.run_task(collapse)

    card = notice_card(
        ft.Icons.MARK_EMAIL_UNREAD_OUTLINED,
        # A ColorScheme role, not accents()["yellow"] or a literal like
        # ft.Colors.AMBER — both of those are plain hex values computed
        # once wherever they're read, so a screen already on-screen when
        # the theme is switched keeps showing the old color until it
        # happens to rebuild (profile_view's own theme picker only calls
        # page.update(), not a rebuild). A ColorScheme role is resolved
        # client-side against the page's current Theme, so it repaints on
        # its own. SECONDARY specifically: Gruvbox maps it to that theme's
        # orange (a real warm/attention tone, already used the same way by
        # upcoming_view's own countdown badges), and every other theme
        # gets its own harmonious secondary derived from that theme's seed
        # color — TERTIARY looked right in principle but Gruvbox maps it
        # to "aqua", which is actually green, an odd, unplaced color for a
        # nudge like this.
        ft.Colors.SECONDARY,
        _("Confirm your email address"),
        on_click=lambda e: open_confirm_email(page),
        # A small round badge echoing the leading icon's own badge (same
        # size, same tint), not a bare chevron floating in space — reads as
        # a matched bookend pair (info in, action out) instead of an
        # afterthought glued on the end. Circular rather than the leading
        # badge's rounded square is the one deliberate difference, so the
        # two don't just look like the same element repeated: info is
        # squared-off/static, action is round/directional. ARROW_FORWARD_
        # IOS_ROUNDED instead of CHEVRON_RIGHT — visibly slimmer at this
        # size, where a full chevron glyph reads as bulky and slightly
        # crude.
        #
        # notice_row hands this control expand=True (see its docstring), so
        # it — not the text — claims the row's leftover width. The spacer
        # below sits *before* the chevron, not after it: pushes the chevron
        # (and dismiss right after it) over toward the card's right edge,
        # away from the text, rather than gluing the chevron to the text and
        # stranding dismiss out on its own past a stretch of empty space.
        # `spacing` still keeps a deliberate small gap between chevron and
        # dismiss so the two stay two distinct, unambiguous tap targets.
        trailing=ft.Row(
            [
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Icon(ft.Icons.ARROW_FORWARD_IOS_ROUNDED, color=ft.Colors.SECONDARY, size=12),
                    width=26,
                    height=26,
                    border_radius=13,
                    bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.SECONDARY),
                    alignment=ft.Alignment.CENTER,
                ),
                ft.IconButton(
                    ft.Icons.CLOSE,
                    icon_size=16,
                    icon_color=ft.Colors.ON_SURFACE_VARIANT,
                    tooltip=_("Dismiss"),
                    on_click=dismiss,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        # top, not bottom: this sits last in the screen's content (see
        # main.py's build_view), right above the navigation bar, which
        # already reads as its own distinct bar — the margin that matters
        # here is separating the notice from whatever content is above it.
        # No left/right: the View's own padding (8-16, different per
        # screen — see main.py's _EMAIL_NOTICE_ROUTES) already insets this
        # like any other top-level child; adding more on top of that just
        # left dead space down both sides instead of letting it read as a
        # full-width bar.
        margin=ft.Margin(top=10),
    )
    card_ref["card"] = card
    # Mounts invisible, then fades in a beat later — a freshly built control
    # just appears in whatever state it's constructed with on its first
    # paint (there's no "before" to animate from yet), so setting opacity=1
    # up front would make it pop in with the rest of the screen instead of
    # easing in. page.run_task schedules this for the next event-loop turn,
    # after route_change/reload_views (both plain sync functions) have
    # already appended/mounted this view and called page.update() — only
    # then is card.update() below acting on an already-mounted control,
    # which is what lets notice_card's animate_opacity actually animate it.
    card.opacity = 0

    async def fade_in():
        await asyncio.sleep(0.05)
        card.opacity = 1
        card.update()

    page.run_task(fade_in)
    return card


_WEB_SCHEMES = frozenset({"http", "https"})
_SCHEME_SHAPE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*")
_BLANK_OR_CONTROL = re.compile(r"[\x00-\x20\x7f]")


def _may_open(url: str, *, allow_mailto: bool) -> bool:
    """Only web links with a host; a link from a user (a title's source, a notification) must never reach the OS
    as a file, a script or an app's own handler. A malformed URL, or one with a space or a control character (which
    the parser would silently drop), is refused, not raised."""
    if _BLANK_OR_CONTROL.search(url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    scheme = parts.scheme.lower()
    if scheme == "mailto":
        return allow_mailto
    return scheme in _WEB_SCHEMES and bool(parts.netloc)


def _scheme_for_log(url: str) -> str:
    """The scheme as far as it can be told, for the warning: only text shaped like a scheme, never the rest of the
    URL, which can carry secrets."""
    head, sep, _ = url.partition(":")
    return head if sep and _SCHEME_SHAPE.fullmatch(head) else "none"


def open_url(page: ft.Page, url: str, *, allow_mailto: bool = False) -> None:
    """launch_url() is now async-only (flet 0.90+); wrap it so callers can
    keep using it from plain on_click lambdas without each fixing up their
    own missing await. Only http and https links open; any other is refused
    with an error line, and a warning with its scheme. `allow_mailto` is for
    the app's own mailto: addresses, never for a link from a user."""
    if not _may_open(url, allow_mailto=allow_mailto):
        _log.warning("refused to open a link with the scheme %r", _scheme_for_log(url))
        make_notifier(page)(tr(page)("Something went wrong"), error=True)
        return

    async def _launch():
        await ft.UrlLauncher().launch_url(url)

    page.run_task(_launch)


def sync_own_settings(page: ft.Page, user: dict | None) -> None:
    """Call with the fresh `user` a settings-changing PATCH (`/auth/profile`,
    `/premium/style`) hands back, whenever that call touches one of
    `main.py`'s `_RENDERING_FIELDS` (theme, avatar, background, ring/name
    color, home progress style/colors, status/countdown colors, ...).

    That PATCH also makes the backend push a `settings_changed` SSE event to
    every open session on the account — including this one (see
    renar-backend's `routers/events.py`: no session-affinity exclusion, by
    design, since the sync is meant to be symmetric across devices). Left
    unhandled, `main.py`'s `check_remote_settings` reads that self-echo as
    an apparent remote change and `reload_views()`s the current screen out
    from under whatever it's doing — see TODO.md's former "hex
    color field" entry for how that showed up on `home_progress_style_
    view.py`. This updates `check_remote_settings`'s own last-seen snapshot
    immediately from the PATCH's response, so the echo that follows compares
    equal and no-ops instead. No-op itself if `user` is `None` (a failed
    PATCH) or if `page.note_own_settings_change` isn't set (a bare `ft.Page`
    in a test, not a real running app)."""
    if user is None:
        return
    note = getattr(page, "note_own_settings_change", None)
    if note:
        note(user)


# Status polls (export, import): seconds between tries after a failed poll, and
# how many failed polls in a row a screen waits through before it gives up.
POLL_RETRY_S = 3.0
POLL_FAILURE_LIMIT = 5


# Size reason: over the limits until BACKLOG B40 splits it.
def run_action(
    page: ft.Page,
    api: ApiClient,
    action: Callable[[], None],
    *,
    on_error: Callable[[str], None],
    unreachable_msg: str,
    on_success: Callable[[], None] | None = None,
    busy_control: ft.Control | None = None,
    on_gone: Callable[[], None] | None = None,
    gone: str | None = None,
) -> None:
    """Run a blocking `action` (an ApiClient call) off the UI thread.

    While it runs `busy_control` is disabled, and a second call with the same
    control is dropped: a double tap sends its second event before the client
    has drawn the first one's disabling. Routes an ApiError's message (or a
    generic "server unreachable" message on any other exception) to
    `on_error`, and calls `on_success` afterwards. A 401 logs the user out and
    redirects to /login instead of calling either callback. A 410 (an account the server suspended) calls `on_gone`
    instead of `on_error`, when one is given. `gone` is the key a 404 shows (see gone_line).
    """
    if busy_control is not None:
        if getattr(busy_control, "_renar_busy", False):
            return
        busy_control._renar_busy = True

    def outcome() -> Callable[[], None] | None:
        _ = tr(page)
        try:
            action()
        except ApiError as err:
            if on_gone is not None and err.status_code == 410:
                return on_gone
            return (
                None
                if handle_401(page, api, err)
                else partial(on_error, gone_line(err, _, gone) or api_error_message(err, _))
            )
        except httpx.TransportError as err:
            _log.warning("action: server unreachable: %s", err)
            return partial(on_error, unreachable_msg)
        except Exception as err:
            return partial(on_error, api_error_message(err, _))
        return on_success

    def work():
        _set_busy(page, busy_control, True)
        try:
            callback = outcome()
        finally:
            _set_busy(page, busy_control, False)
        if callback:
            callback()

    page.run_thread(work)


def _set_busy(page: ft.Page, control: ft.Control | None, busy: bool) -> None:
    if control is None:
        return
    control._renar_busy = control.disabled = busy
    update_with_row(page, control)


def set_field_error(page: ft.Page, error_text: ft.Text, msg: str) -> None:
    error_text.value = msg
    error_text.visible = True
    page.update()


def tag_pill(text: str, size: int | None = None) -> ft.Container:
    """A display-only label in a filled pill (a genre, an unmatched title).
    Not ft.Chip: a chip with no tap handler is a disabled chip to Material,
    and since Flet 1.0 it is drawn as one (outline only, dimmed text)."""
    return ft.Container(
        content=ft.Text(text, size=size, color=ft.Colors.ON_SURFACE),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=8,
        padding=ft.Padding.symmetric(vertical=6, horizontal=12),
    )


def loading_row(page: ft.Page | None = None) -> ft.Row:
    """Shared loading placeholder — the brand mark spinning in place, instead
    of a generic ProgressRing. Pass `page` so the mark picks the light/dark
    variant matching the current theme (see `branding.animated_logo`)."""
    from branding import animated_logo

    return ft.Row([animated_logo(40, page=page)], alignment=ft.MainAxisAlignment.CENTER)


# Size reason: over the limits until BACKLOG B40 splits it.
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
    fit: ft.BoxFit = ft.BoxFit.COVER,
) -> ft.Container:
    """A poster tile: the image over `fallback_icon`, which shows until the
    image is painted and stays for one that never loads (Flet's Image has no
    load event to wait for, and shows nothing until then)."""
    src = api.poster_src(poster_url, size=size) if poster_url else None
    fallback = ft.Icon(fallback_icon, size=icon_size)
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
            content=fallback,
            alignment=ft.Alignment.CENTER,
            expand=expand,
        )
    # The icon behind is positioned, so only the image sizes the Stack, and
    # PASS_THROUGH hands it the tile's own constraints (see `alignment` below).
    layers = ft.Stack(
        [
            ft.Container(content=fallback, alignment=ft.Alignment.CENTER, left=0, top=0, right=0, bottom=0),
            ft.Image(src=src, fit=fit, error_content=ft.Container()),
        ],
        fit=ft.StackFit.PASS_THROUGH,
    )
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
        content=layers,
        expand=expand,
    )


# Size reason: over the limits until BACKLOG B40 splits it.
def open_zoom_dialog(page: ft.Page, api: ApiClient, src: str | None, width: int, size: str = "w1280") -> None:
    """Show `src` full-size in a dialog. Shared by every tap-to-zoom backdrop/poster.

    The actual catalog image rarely matches a caller-guessed aspect ratio (16:9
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


# Size reason: over the limits until BACKLOG B40 splits it.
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

    `size`/`zoom_size` must be a picture size the image kind actually
    supports (see the /images sizes in api_client.py's poster_src) — episode
    stills only go up to w300/original, unlike backdrops (w780/w1280).

    With no `backdrop_url` the banner still renders as a themed placeholder
    (no image, no zoom tap) as long as `edit_button` is given — an owned
    item with no backdrop yet still needs a banner-shaped slot to add one
    from, instead of the layout collapsing back to the plain poster+title
    row and losing the "add a backdrop" affordance entirely.
    """
    if not backdrop_url and edit_button is None:
        return None

    if backdrop_url:
        stack_controls = [
            ft.Container(
                content=poster_image(
                    api,
                    backdrop_url,
                    ft.Icons.MOVIE,
                    width=None,
                    height=None,
                    size=size,
                    border_radius=0,
                    expand=True,
                ),
                top=0,
                left=0,
                right=0,
                bottom=0,
            ),
            # darkens toward the bottom so overlay content sitting on top of
            # the art stays legible over any backdrop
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
    else:
        stack_controls = [
            ft.Container(
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                # at the top: the poster and a name of up to four lines rise from the bottom over the middle
                alignment=ft.Alignment.TOP_CENTER,
                padding=ft.Padding.only(top=20),
                content=ft.Icon(ft.Icons.MOVIE_OUTLINED, size=40, color=ft.Colors.ON_SURFACE_VARIANT),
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

    banner_content = ft.Stack(stack_controls)
    if backdrop_url:
        # a single GestureDetector wraps the whole banner so every pixel is
        # tappable (a plain Container with a decoration, like the darkening
        # gradient, otherwise claims hit-testing over its full rect and
        # blocks taps from reaching anything beneath it); nested
        # GestureDetector/on_click controls (poster, edit badge) still win
        # over this general zoom tap within their own bounds
        banner_content = ft.GestureDetector(
            content=banner_content,
            on_tap=lambda e: open_zoom_dialog(page, api, backdrop_url, zoom_width, size=zoom_size),
            mouse_cursor=ft.MouseCursor.CLICK,
        )

    return ft.Container(
        height=height,
        border_radius=16,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=banner_content,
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


# Size reason: over the limits until BACKLOG B40 splits it.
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
    on_gone: Callable[[], None] | None = None,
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

    def on_followed():
        _flip_follow(btn, user, page=page, _=_)  # the button shows the new state even when no list repaints
        on_done()

    def on_click(e):
        run_action(
            page,
            api,
            do_toggle,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=on_followed,
            busy_control=btn,
            on_gone=on_gone,
        )

    btn.on_click = on_click
    return btn


def _flip_follow(btn: ft.IconButton, user: dict, *, page: ft.Page, _) -> None:
    """The follow state changed on the server: the user's record and the button's icon and tooltip follow it."""
    user["is_following"] = not user["is_following"]
    btn.icon = ft.Icons.CHECK_CIRCLE if user["is_following"] else ft.Icons.ADD_CIRCLE_OUTLINE
    btn.tooltip = _("Unfollow") if user["is_following"] else _("Follow")
    page.update()


# Size reason: over the limits until BACKLOG B40 splits it.
def open_alternate_image_picker(  # noqa: C901, PLR0915 until BACKLOG B40 splits it
    page: ft.Page,
    api: ApiClient,
    *,
    locked_title: str,
    locked_text: str,
    dialog_title: str,
    success_text: str,
    preview_width: int,
    preview_height: int,
    alternates: Callable[[], list[dict]] | None,
    apply_alternate: Callable[[str], dict],
    apply_upload: Callable[[bytes], dict] | None = None,
    clear_custom: Callable[[], dict] | None = None,
    restore_label: str | None = None,
    alternates_label: str = "",
    no_alternates_label: str = "",
    load_error_label: str = "",
    current_artwork_id: str | None = None,
    on_changed: Callable[[dict], None],
) -> None:
    """Premium-gated "pick an image" dialog: a grid of the title's catalog
    alternates and (optionally) an upload button and a "restore default"
    button. Shared by the poster, backdrop and episode-still pickers — they
    differ only in which endpoints they call and what they call the image,
    not in how the dialog behaves. Each alternate is chosen by its
    artwork_id; `current_artwork_id`, when given, marks the alternate with
    that id as the active one."""
    _ = tr(page)
    notify = make_notifier(page)

    def show_locked():
        from branding import premium_icon

        dialog = ft.AlertDialog(
            title=ft.Row(
                [
                    ft.Text(locked_title, expand=True),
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
            content=ft.Text(locked_text),
            actions=[
                ft.TextButton(
                    _("About premium"),
                    icon=premium_icon(size=18),
                    on_click=lambda e: (close_dialog(page, dialog), page.navigate("/premium")),
                ),
            ],
        )
        page.show_dialog(dialog)

    # Size reason: over the limits until BACKLOG B40 splits it.
    def show_picker():  # noqa: C901, PLR0914, PLR0915 until BACKLOG B40 splits it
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
        close_button = ft.IconButton(
            ft.Icons.CLOSE,
            tooltip=_("Close"),
            on_click=lambda e: close_dialog(page, dialog),
            icon_size=18,
            style=ft.ButtonStyle(padding=0),
        )

        def set_status(msg: str, error: bool = False):
            status_text.value = msg
            status_text.color = (
                page_text_shade(page, "error", ft.Colors.ERROR) if error else ft.Colors.ON_SURFACE_VARIANT
            )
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
            close_dialog(page, dialog)
            notify(success_text)
            on_changed(holder["item"])

        def apply(call):
            set_busy(True)

            def on_error(msg: str):
                set_busy(False)
                set_status(msg, error=True)

            def run_call():
                try:
                    holder["item"] = call()
                except BaseException:
                    set_busy(False)  # every outcome releases the overlay: a 401 gives no callback
                    raise

            run_action(
                page,
                api,
                run_call,
                on_error=on_error,
                unreachable_msg=_("Cannot reach server"),
                on_success=finish,
            )

        def choose_alternate(artwork_id: str):
            set_status(_("Applying…"))
            apply(lambda: apply_alternate(artwork_id))

        def upload_bytes(raw: bytes):
            set_status(_("Applying…"))
            apply(lambda: apply_upload(raw))

        def clear(e):
            apply(clear_custom)

        grid = ft.Row(wrap=True, spacing=8, run_spacing=8)
        grid_holder = ft.Column([], spacing=6)

        # Size reason: over the limits until BACKLOG B40 splits it.
        def load_alternates():  # noqa: PLR0915 until BACKLOG B40 splits it
            try:
                loaded = alternates()
            except Exception as err:
                if isinstance(err, ApiError) and handle_401(page, api, err):
                    return
                log_api_failure(_log, "could not load alternate images")
                grid_holder.controls = [ft.Text(load_error_label, color=text_error())]
                page.update()
                return
            tile_taps.clear()
            tiles = []
            for a in loaded:
                src = api.poster_src(a["preview_url"])
                if not src:
                    continue
                is_current = current_artwork_id is not None and a["artwork_id"] == current_artwork_id
                tap = None if is_current else (lambda e, aid=a["artwork_id"]: choose_alternate(aid))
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
                                    content=ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.ON_PRIMARY, size=18),
                                    bgcolor=ft.Colors.PRIMARY,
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
        if alternates is not None:
            grid_holder.controls = [loading_row(page)]
            content.append(grid_holder)
            page.run_thread(load_alternates)

        dialog = ft.AlertDialog(
            title=ft.Row(
                [ft.Text(dialog_title, expand=True), close_button],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            content=ft.Stack(
                [
                    ft.Column(content, tight=True, width=420, scroll=ft.ScrollMode.AUTO, height=460),
                    busy_overlay,
                ],
                width=420,
                height=460,
            ),
        )
        page.show_dialog(dialog)

    def check_premium():
        try:
            me = api.me()
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            notify(api_error_message(err, _), error=True)
            return
        if me.get("is_premium"):
            show_picker()
        else:
            show_locked()

    page.run_thread(check_premium)
