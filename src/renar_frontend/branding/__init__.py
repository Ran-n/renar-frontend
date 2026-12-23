#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.396407
Revised: 2026/12/23 13:12:12.060102

App logo and badge artwork embedded as base64 so they render regardless of
asset serving.
"""
# File-size reason: over 500 lines until the split by concern planned in BACKLOG.md B45 lands.

import base64
import logging
import re
import struct
import weakref
from enum import Enum
from functools import cache
from pathlib import Path

from .name_contrast import SCRIM_BACKDROP, app_backdrop, readable_name_color
from .themes import is_light_theme

_log = logging.getLogger(__name__)

_ASSETS = Path(__file__).parent.parent / "assets"


class Look(Enum):
    """The two looks a logo and its frames come in: the one for a dark page and the one for a light page."""

    DARK = "dark"
    LIGHT = "light"


def page_look(page) -> Look:
    """The look `page` shows: the light one for a light theme, else the dark one."""
    import flet as ft

    return Look.LIGHT if page.theme_mode == ft.ThemeMode.LIGHT else Look.DARK


# Image.src is a plain data URI that Flet never re-resolves on page.update()
# the way theme-color tokens (ft.Colors.PRIMARY, ...) are, so a logo built
# under one theme keeps that theme's PNG baked in forever unless something
# flips it explicitly. Track every mounted logo per page (weakly, so views
# popped off page.views don't leak) and let apply_theme() re-point them.
_page_logos: weakref.WeakKeyDictionary[object, weakref.WeakSet] = weakref.WeakKeyDictionary()

# The same for every interactive mark (drawing_logo, home_button): registered when it mounts, given the new look's
# image and frames by look_changed() on a theme switch.
_page_marks: weakref.WeakKeyDictionary[object, weakref.WeakSet] = weakref.WeakKeyDictionary()


def _mounted_page(control) -> object | None:
    """`control.page` raises RuntimeError (not None) once a control is
    unmounted or before it's ever mounted, so every did-it-get-removed-mid-
    animation check in this module needs this instead of a bare
    `control.page is None`."""
    try:
        return control.page
    except RuntimeError:
        return None


@cache
def _asset_b64(filename: str) -> str | None:
    try:
        return base64.b64encode((_ASSETS / filename).read_bytes()).decode()
    except OSError:
        _log.warning("branding asset missing: %s", filename, exc_info=True)
        return None


def _load_frames(filename: str) -> list[tuple[str, int]] | None:
    """Parse a packed frame-sequence asset (see branding-tools' extraction
    step): [u16 frame count] then, per frame, [u32 PNG length][u16 duration
    ms][PNG bytes]. Returns (data-uri src, duration_ms) per frame.

    Frame-by-frame playback driven from Python, not an embedded animated
    format: both GIF (Flutter renders frame-disposal transparency as opaque
    black instead of clearing to transparent) and WebP (its ANIM loop count
    isn't reliably honored either) turned out to loop indefinitely regardless
    of how they were encoded. Stepping stills under our own control is the
    only way to guarantee "plays once, then stays still."
    """
    try:
        data = (_ASSETS / filename).read_bytes()
    except OSError:
        _log.warning("branding asset missing: %s", filename, exc_info=True)
        return None
    pos = 0
    (count,) = struct.unpack_from(">H", data, pos)
    pos += 2
    frames = []
    for _ in range(count):
        length, duration_ms = struct.unpack_from(">IH", data, pos)
        pos += 6
        png = data[pos : pos + length]
        pos += length
        frames.append((f"data:image/png;base64,{base64.b64encode(png).decode()}", duration_ms))
    return frames


LOGO_B64: str | None = _asset_b64("icon.png")
LOGO_LIGHT_B64: str | None = _asset_b64("icon_light.png")
_PREMIUM_BADGE_B64 = _asset_b64("badge_premium.svg")
_VERIFIED_BADGE_B64 = _asset_b64("badge_verified.svg")
_TESTER_BADGE_B64 = _asset_b64("badge_tester.svg")

# Self-drawing reveal (rings -> dot -> spiral traced out to the tip, then
# hold) as individual PNG frames, not a single animated file — see
# _load_frames' docstring for why. Spinning mark (loading indicator): only
# the mark + dot rotate about the rings' shared center, so it reads as a
# needle spinning inside a fixed halo rather than the whole logo tumbling —
# see gen_logo_spin_frames.py. Pulsating mark (PULSE_*): what pulsing_logo()
# plays for the splash's breathing logo — originally a live client-side
# scale/opacity transform instead, replaced with this frame-by-frame
# playback once that transform turned out to snap/jump at each turning
# point regardless of server-side timing (see pulsing_logo()'s docstring).
# See gen_logo_pulse_frames.py.
#
# All six are `__getattr__`-lazy (PEP 562) rather than loaded at import
# time: `branding` itself is imported unconditionally at app startup, and
# PULSE_LOGO_FRAMES specifically is needed immediately for the splash, but
# the other five are only ever needed by specific screens reached later
# (about_view, home_button's drawing reveal, ...) — decoding and
# base64-encoding ~150 PNG frames combined on every single cold boot,
# including logged-out ones that never reach those screens, was pure waste
# sitting in the unbrandable gap before Python's first paint. prewarm.py
# loads them in the background after it, so no screen waits for the disk.
_FRAME_ASSETS = {
    "DRAW_LOGO_FRAMES": "logo_draw_frames_dark.bin",
    "DRAW_LOGO_FRAMES_LIGHT": "logo_draw_frames_light.bin",
    "SPIN_LOGO_FRAMES": "logo_spin_frames_dark.bin",
    "SPIN_LOGO_FRAMES_LIGHT": "logo_spin_frames_light.bin",
    "PULSE_LOGO_FRAMES": "logo_pulse_frames_dark.bin",
    "PULSE_LOGO_FRAMES_LIGHT": "logo_pulse_frames_light.bin",
}

FRAME_SETS = tuple(_FRAME_ASSETS)


def frame_sets_for(page) -> tuple[str, ...]:
    """The frame sets of the look `page` shows: one device has no use for the
    other look's few MB."""
    import flet as ft

    light = page.theme_mode == ft.ThemeMode.LIGHT
    return tuple(name for name in FRAME_SETS if name.endswith("_LIGHT") == light)


def draw_frames_for(page) -> list[tuple[str, int]] | None:
    """The reveal's frames in the look `page` shows."""
    return _frames_in_look("DRAW_LOGO_FRAMES", page)


def _frames_in_look(dark_set: str, page):
    """`dark_set` or its light counterpart, loading only the one shown."""
    return _look_frames(dark_set, page_look(page) if page is not None else Look.DARK)


def _look_frames(dark_set: str, look: Look):
    """`dark_set` or its light counterpart for `look`, loading only that one."""
    return (_frames(f"{dark_set}_LIGHT") if look is Look.LIGHT else None) or _frames(dark_set)


def _look_loaded(look: Look) -> bool:
    """True once the look's draw and spin frame sets are in memory, so a theme switch can show them without reading
    the disk on the UI loop."""
    suffix = "_LIGHT" if look is Look.LIGHT else ""
    return f"DRAW_LOGO_FRAMES{suffix}" in globals() and f"SPIN_LOGO_FRAMES{suffix}" in globals()


def mark_look(look: Look) -> tuple[str | None, list | None, list | None]:
    """(resting image, draw frames, spin frames) of the interactive mark in one look. The one choice drawing_logo
    and a theme switch both make, so a switched mark shows exactly what a cold start would."""
    b64 = (LOGO_LIGHT_B64 if look is Look.LIGHT else LOGO_B64) or LOGO_B64
    return b64, _look_frames("DRAW_LOGO_FRAMES", look), _look_frames("SPIN_LOGO_FRAMES", look)


def load_frame_sets(names: tuple[str, ...]) -> None:
    """Load the named frame sets now. Blocking: call it from a worker thread."""
    for name in names:
        _frames(name)


def _frames(name: str):
    """Load-and-cache one of _FRAME_ASSETS' lazy sets by name. `__getattr__`
    below is what makes `from branding import DRAW_LOGO_FRAMES` etc. work for
    outside callers; code inside this module (drawing_logo, animated_logo)
    calls this directly instead, since a bare name reference here would hit
    Python's normal global lookup — which never triggers `__getattr__` — and
    NameError before the lazy value is ever populated into globals()."""
    value = globals().get(name, ...)
    if value is not ...:
        return value
    return __getattr__(name)


def __getattr__(name: str):
    filename = _FRAME_ASSETS.get(name)
    if filename is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = _load_frames(filename)
    globals()[name] = value  # cache: later accesses hit the plain module global
    return value


def logo(size: int, page=None) -> object:
    """App logo, dark-mark variant by default (matches the app icon).

    Pass `page` so a light-theme page (white/light background) gets the
    light-background variant (dark mark) instead of the dark-bg reversed
    mark, which would otherwise wash out.
    """
    import flet as ft

    on_light = page is not None and page.theme_mode == ft.ThemeMode.LIGHT
    b64 = (LOGO_LIGHT_B64 if on_light else LOGO_B64) or LOGO_B64
    if b64:
        img = ft.Image(src=b64, width=size, height=size)
        if page is not None:
            _page_logos.setdefault(page, weakref.WeakSet()).add(img)
        return img
    return ft.Icon(ft.Icons.PLAY_CIRCLE, size=size)


# Size reason: over the limits until BACKLOG B45 splits it.
def follow_theme(page, control, pick, attr: str = "src") -> None:
    """Keep `control.<attr>` in step with the theme: after every theme change
    (sync_logo_theme) it is set to `pick(page)`. For pictures that depend on
    the theme's brightness but aren't the app's PNG logos (the Breren mark in
    Profile → About), and for a view's background (`attr="bgcolor"`). A pick
    that returns None leaves the control as it is."""
    control._theme_pick = pick
    control._theme_attr = attr
    followers = getattr(page, "_theme_followers", None)
    if followers is None:
        followers = page._theme_followers = weakref.WeakSet()
    followers.add(control)


def _refresh_followers(page) -> None:
    for control in list(getattr(page, "_theme_followers", ())):
        value = control._theme_pick(page)
        if value is not None:
            setattr(control, getattr(control, "_theme_attr", "src"), value)


def _refresh_marks(page) -> None:
    for mark in list(_page_marks.get(page, ())):
        mark.look_changed(page_look(page))


def sync_logo_theme(page) -> None:
    """Re-point every logo mounted on `page` at the light/dark PNG matching
    its current theme_mode. Call after changing page.theme_mode so logos
    built under the previous theme don't keep showing the wrong variant."""
    import flet as ft

    _refresh_followers(page)
    _refresh_marks(page)
    logos = _page_logos.get(page)
    if not logos:
        return
    on_light = page.theme_mode == ft.ThemeMode.LIGHT
    b64 = (LOGO_LIGHT_B64 if on_light else LOGO_B64) or LOGO_B64
    if not b64:
        return
    for img in logos:
        img.src = b64


def interactive_mark(look: object, size: int, options: object | None = None) -> object:
    """Self-drawing, tap-to-replay, double-tap-to-spin mark for `look` (see branding.mark_gesture.InteractiveMark).
    Loaded lazily: the gesture module imports flet at import time, and this package does not."""
    from branding.mark_gesture import MarkOptions, build_interactive_mark

    return build_interactive_mark(look, size, options or MarkOptions())


def drawing_logo(size: int, page=None) -> object:
    """Self-drawing variant of `logo()`: rings appear, the centre dot pops
    in, then the spiral traces out from the dot to the tip and holds — once
    on mount, then sits still. Tap it to replay the reveal from the start;
    double-tap spins the mark one full turn instead. Either gesture is
    ignored while the other is still playing, so spamming taps can't pile up
    overlapping replays. Transparent background, so it drops onto any
    surface like the static logo does. For a one-off branded moment (login,
    register, about page), not for static UI where `logo()` is the right
    call.

    Frame-by-frame playback under our own control (see `_load_frames`) —
    not an embedded animated GIF/WebP, both of which turned out to loop
    indefinitely here regardless of encoding.
    """
    import flet as ft

    from branding.mark_gesture import MarkLook, MarkOptions

    look = page_look(page) if page is not None else Look.DARK
    b64, draw_frames, spin_frames = mark_look(look)
    if not draw_frames:
        return logo(size, page=page)

    return ft.Container(
        content=interactive_mark(MarkLook(b64, draw_frames, spin_frames, look), size, MarkOptions(auto_draw=True)),
        width=size,
        height=size,
        border_radius=size // 2,
        alignment=ft.Alignment.CENTER,
    )


def animated_logo(size: int, page=None) -> object:
    """Spinning variant of `logo()` — the mark rotates continuously about the
    rings' shared center, on loop, for as long as this control stays
    mounted. For a one-off branded moment (intro screen, loading state), not
    for static UI (nav bars, headers, ...) where `logo()` is the right call.

    Frame-by-frame playback under our own control (see `_load_frames`), not
    an embedded animated GIF/WebP — a plain `ft.Rotate` transform driven by
    `on_animation_end` turned out not to loop reliably either (one silent
    360-degree turn back to the start, then nothing), same unreliability
    `drawing_logo` already worked around.
    """
    import asyncio

    import flet as ft

    frames = _frames_in_look("SPIN_LOGO_FRAMES", page)
    if not frames:
        return logo(size, page=page)

    img = ft.Image(src=frames[0][0], width=size, height=size, fit=ft.BoxFit.CONTAIN, gapless_playback=True)

    class _SpinningLogo(ft.Container):
        _generation = 0

        def did_mount(self):
            self._generation += 1
            page = _mounted_page(self)
            if page is not None:
                page.run_task(self._loop, self._generation)

        def will_unmount(self):
            self._generation += 1  # invalidates any in-flight _loop

        async def _loop(self, generation: int):
            while generation == self._generation:
                for src, duration_ms in frames:
                    if generation != self._generation:
                        return
                    img.src = src
                    try:
                        img.update()
                    except RuntimeError:
                        # Session was torn down (client disconnect) in the
                        # window between the generation check above and this
                        # update — will_unmount hasn't run yet to bump
                        # _generation, so the check alone can't catch it.
                        return
                    await asyncio.sleep(duration_ms / 1000)

    return _SpinningLogo(content=img, width=size, height=size, alignment=ft.Alignment.CENTER)


def pulsing_logo(size: int, page=None) -> object:
    """Pulsing variant of `logo()` — the mark breathes (grows and shrinks) in
    place, on loop, for as long as this control stays mounted. For a one-off
    branded moment (splash hand-off, loading state), not for static UI where
    `logo()` is the right call.

    Frame-by-frame playback via `PULSE_LOGO_FRAMES` (see `_load_frames`'s
    docstring for why frame-by-frame beats an embedded animated GIF/WebP),
    the same proven mechanism `animated_logo()`'s spin uses — not a live
    client-side `scale`/`opacity` transform as this function tried first.
    That approach kept producing a visible snap/jump at each rest/grown
    turning point no matter how much slack was added to the server-side
    toggle interval, on top of `on_animation_end` already being unreliable
    here (see `animated_logo()`'s docstring on the same finding for
    `ft.Rotate`) — evidence the underlying implicit-animation retargeting
    itself isn't trustworthy for this control, not just a timing race
    fixable from the Python side. Frame swapping sidesteps that class of
    bug entirely: each tick just sets `img.src` to a pre-rendered PNG, the
    exact operation `animated_logo()`/`drawing_logo()` already rely on
    without reports of this artifact.

    One trade-off from the switch: the frames only vary scale, not opacity
    (see gen_logo_pulse_frames.py) — the live version's dim-to-bright fade
    is dropped, not just re-encoded, since baking a second dimension into
    the frame set would double the PNG count for a subtler effect than the
    scale breathe alone already reads fine on its own.

    Which frame plays is a function of the wall clock, not of when this
    control mounted, because this splash takes over mid-breath from
    launcher.py's `_patch_loading_page()` screen — which draws the identical
    curve off the same clock. Starting at frames[0] on mount instead made
    the mark snap back to its smallest size and restart the breath at that
    hand-off, which read as the loading screen reloading itself partway
    through. Both sides being pinned to one absolute clock is what makes
    the swap invisible; see that function's docstring for the other half.
    """
    import asyncio
    import bisect
    import time

    import flet as ft

    frames = _frames_in_look("PULSE_LOGO_FRAMES", page)
    if not frames:
        return logo(size, page=page)

    # Where each frame starts within one breath, so the frame to show can be
    # derived from the wall clock instead of from "however long this control
    # has been mounted". launcher.py's _branded_loading_page_dart() draws the
    # same curve off the same clock, so when Flutter swaps that screen for
    # this one the mark carries on at the size it already had; starting at
    # frames[0] instead made the breath restart at the hand-off, which read
    # as the loading screen reloading itself partway through.
    frame_starts: list[int] = []
    cycle_ms = 0
    for _, duration_ms in frames:
        frame_starts.append(cycle_ms)
        cycle_ms += duration_ms

    def frame_now() -> int:
        """Index of the frame this instant falls in, phase-locked to the
        wall clock. Recomputed every tick rather than advanced by one, so
        playback self-corrects instead of drifting as `update()` latency
        accumulates over a wait long enough to matter."""
        return bisect.bisect_right(frame_starts, int(time.time() * 1000) % cycle_ms) - 1

    img = ft.Image(src=frames[frame_now()][0], width=size, height=size, fit=ft.BoxFit.CONTAIN, gapless_playback=True)

    class _PulsingLogo(ft.Container):
        _generation = 0

        def did_mount(self):
            self._generation += 1
            page = _mounted_page(self)
            if page is not None:
                page.run_task(self._loop, self._generation)

        def will_unmount(self):
            self._generation += 1  # invalidates any in-flight _loop

        async def _loop(self, generation: int):
            while generation == self._generation:
                index = frame_now()
                img.src = frames[index][0]
                try:
                    img.update()
                except RuntimeError:
                    # Session was torn down (client disconnect) in the
                    # window between the generation check above and this
                    # update — will_unmount hasn't run yet to bump
                    # _generation, so the check alone can't catch it.
                    return
                await asyncio.sleep(frames[index][1] / 1000)

    return _PulsingLogo(content=img, width=size, height=size, alignment=ft.Alignment.CENTER)


# Size reason: over the limits until BACKLOG B45 splits it.
def primary_button(icon, tooltip: str, on_click=None, width: int = 320) -> object:
    """Wide filled icon button used for a page's main action (log in, save…).

    bgcolor/color are per-state (not flat values) so a disabled button
    actually looks disabled — a flat color applies unchanged to every state,
    including DISABLED, so `pick_btn.disabled = True` would otherwise render
    identically to the active button.
    """
    import flet as ft

    return ft.IconButton(
        icon,
        tooltip=tooltip,
        icon_size=28,
        width=width,
        height=48,
        style=ft.ButtonStyle(
            bgcolor={
                ft.ControlState.DISABLED: ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE),
                ft.ControlState.DEFAULT: ft.Colors.PRIMARY,
            },
            color={
                ft.ControlState.DISABLED: ft.Colors.with_opacity(0.38, ft.Colors.ON_SURFACE),
                ft.ControlState.DEFAULT: ft.Colors.ON_PRIMARY,
            },
            shape=ft.RoundedRectangleBorder(radius=8),
        ),
        on_click=on_click,
    )


def avatar(user: dict, radius: int, api=None) -> object:
    """Round profile picture, or an initial when the user has none.

    `user["avatar"]` is a backend URL path (/images/<hash>), shown from its
    URL or, once cached, from the image disk cache.
    Premium users with a ring_color (already blanked server-side when
    premium lapses) get a colored ring around it, outlined when it could
    vanish into the surface (see `needs_halo`).
    """
    import flet as ft

    src = api.image_src(user.get("avatar")) if api else None
    if src:
        # Same disk-cache-first pattern as views/ui.py's poster_image() —
        # avatars are hash-named (`/images/<hash>`, immutable per hash, same
        # as a poster URL) but rendered everywhere a username shows
        # (comments, reviews, profile, social lists), so an uncached avatar
        # was re-fetched over the network far more often than a poster is.
        from image_disk_cache import cached_path, warm

        local = cached_path(src)
        if local is not None:
            src = str(local)
        else:
            warm(src)
        d = radius * 2
        pic = ft.Container(
            content=ft.Image(src=src, width=d, height=d, fit=ft.BoxFit.COVER),
            width=d,
            height=d,
            border_radius=radius,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )
    else:
        pic = ft.CircleAvatar(
            content=ft.Text((user.get("username") or "?")[:1].upper(), size=max(12, int(radius * 0.75))),
            radius=radius,
        )
    ring = user.get("ring_color")
    if not ring:
        return pic
    return ft.Container(
        content=pic,
        padding=max(1, radius // 12),
        border=ft.Border.all(max(2, radius // 10), ring),
        border_radius=radius * 2,
        shadow=_ring_halo() if needs_halo(ring) else None,
    )


def edge_halo():
    """The hairline glow `_ring_halo` draws, for any tile that could lose its
    edge on the surface (a streaming service's logo)."""
    return _ring_halo()


def _ring_halo():
    """A hairline glow outside a ring of a neutral color: white on a light
    surface or black on a dark one had no visible edge."""
    import flet as ft

    color = ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)
    return ft.BoxShadow(spread_radius=1, blur_radius=2, color=color, blur_style=ft.BlurStyle.OUTER)


# Badges are fixed brand artwork, not theme colors: the same gold and blue
# SVGs on every theme, like every other platform's badges. The plain-color
# font icons only appear if the SVG assets are missing.
_PREMIUM_BADGE_COLOR = "#FFB224"
_VERIFIED_BADGE_COLOR = "#0090FF"
_REVIEWER_BADGE_COLOR = "#46A758"
_TESTER_BADGE_COLOR = "#A855F7"


# Size reason: over the limits until BACKLOG B45 splits it.
def _badge_image(b64: str | None, fallback_icon, fallback_color: str, size: int, tooltip: str | None) -> object:
    import flet as ft

    if b64:
        return ft.Image(src=b64, width=size, height=size, fit=ft.BoxFit.CONTAIN, tooltip=tooltip)
    return ft.Icon(fallback_icon, size=size, color=fallback_color, tooltip=tooltip)


def premium_icon(size: int = 20, tooltip: str | None = None) -> object:
    """The premium crown on its own, for menus and buttons that point at the
    premium page (the username badge comes from badge_icon instead)."""
    import flet as ft

    return _badge_image(_PREMIUM_BADGE_B64, ft.Icons.AUTO_AWESOME, _PREMIUM_BADGE_COLOR, size, tooltip)


def locked_premium_icon(size: int = 24, tooltip: str | None = None) -> object:
    """Crown + lock badge, for a premium feature a free account can't use yet
    (as opposed to premium_icon, which just points at the premium page)."""
    import flet as ft

    crown = ft.Icon(ft.Icons.WORKSPACE_PREMIUM, size=size, color=ft.Colors.ON_SURFACE_VARIANT)
    lock_size = max(10, round(size * 0.5))
    lock_badge = ft.Container(
        content=ft.Icon(ft.Icons.LOCK, size=round(lock_size * 0.65), color=ft.Colors.ON_SURFACE_VARIANT),
        width=lock_size,
        height=lock_size,
        border_radius=lock_size,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border=ft.Border.all(1, ft.Colors.SURFACE),
        alignment=ft.Alignment.CENTER,
        right=-lock_size * 0.15,
        bottom=-lock_size * 0.15,
    )
    return ft.Stack(
        [crown, lock_badge],
        width=size,
        height=size,
        tooltip=tooltip,
    )


def badge_icon(user: dict, size: int = 14, _=None) -> object | None:
    """The single badge next to a username (server sends at most one:
    verified replaces premium). None for users without one."""
    import flet as ft

    badge = user.get("badge")
    if badge == "verified":
        img = _badge_image(
            _VERIFIED_BADGE_B64, ft.Icons.VERIFIED, _VERIFIED_BADGE_COLOR, size, _("Verified") if _ else None
        )
    elif badge == "premium":
        img = _badge_image(
            _PREMIUM_BADGE_B64, ft.Icons.AUTO_AWESOME, _PREMIUM_BADGE_COLOR, size, _("Premium") if _ else None
        )
    else:
        return None
    # Rows center the badge on the text's full line box, which reads as
    # floating above lowercase-heavy names; nudge it down to the glyphs'
    # optical center (offset is a fraction of the control's own height).
    img.offset = ft.Offset(0, 0.08)
    return img


def reviewer_badge_icon(user: dict, size: int = 14, _=None) -> object | None:
    """Whitelisted-reviewer badge — orthogonal to (and rendered alongside,
    never instead of) badge_icon's premium/verified badge, since a user can
    be both. No embedded SVG for this one (unlike premium/verified — see
    _PREMIUM_BADGE_B64/_VERIFIED_BADGE_B64): _badge_image's fallback icon is
    the only rendering, not a stand-in for a missing asset. A custom
    clay-tablet mark is backlogged (see BACKLOG.md) rather than
    finished here — several hand-drawn attempts didn't hold up at this
    badge's actual 14-20px render size."""
    import flet as ft

    if not user.get("is_reviewer"):
        return None
    img = _badge_image(None, ft.Icons.STAR, _REVIEWER_BADGE_COLOR, size, _("Reviewer") if _ else None)
    img.offset = ft.Offset(0, 0.08)
    return img


def tester_badge_icon(user: dict, size: int = 14, _=None) -> object | None:
    """The closed-test testers' sailboat ("First crew"), beside the other
    badges and never instead of them: it stays when premium lapses."""
    import flet as ft

    if not user.get("is_tester"):
        return None
    img = _badge_image(_TESTER_BADGE_B64, ft.Icons.SAILING, _TESTER_BADGE_COLOR, size, _("First crew") if _ else None)
    img.offset = ft.Offset(0, 0.08)
    return img


def display_user(user: dict) -> dict:
    """/auth/me returns the stored colors and background even while premium
    is lapsed (so the style picker can show the saved choice); blank them for
    rendering so the owner sees exactly what everyone else sees. Public
    payloads arrive already blanked — passing them through here is a no-op."""
    if user.get("is_premium", True):
        return user
    return {**user, "ring_color": None, "name_color": None, "background": None}


# Size reason: over the limits until BACKLOG B45 splits it.
def tappable_avatar(user: dict, radius: int, api, on_tap, *, camera_badge: bool = False) -> object:
    """Avatar wrapped in a GestureDetector for tap-to-edit interactions.

    Pass ``camera_badge=True`` (edit-profile view) to overlay a camera icon in
    the bottom-right corner so the tap affordance is visually obvious. Badge
    dimensions are derived from ``radius`` so the proportions stay consistent
    across different avatar sizes.
    """
    import flet as ft

    pic = avatar(user, radius, api)
    if camera_badge:
        badge_size = max(24, round(radius * 0.64))
        pic = ft.Stack(
            [
                pic,
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.PHOTO_CAMERA,
                        size=round(badge_size * 0.5),
                        color=ft.Colors.ON_PRIMARY,
                    ),
                    width=badge_size,
                    height=badge_size,
                    bgcolor=ft.Colors.PRIMARY,
                    border_radius=badge_size // 2,
                    alignment=ft.Alignment.CENTER,
                    right=0,
                    bottom=0,
                ),
            ],
            width=radius * 2,
            height=radius * 2,
        )
    return ft.GestureDetector(content=pic, on_tap=on_tap, mouse_cursor=ft.MouseCursor.CLICK)


def header_backdrop(user: dict, api) -> str | None:
    """The source of a profile header's background image, None when the header is plain. A name in such a header sits
    under the scrim (see `name_color_on`), so the header and every name in it must agree on this one answer."""
    bg_url = user.get("background")
    return api.image_src(bg_url) if (api and bg_url) else None


# Size reason: over the limits until BACKLOG B45 splits it.
def profile_header_stack(user: dict, api, foreground, padding=None) -> object:
    """Profile header that renders a background image (premium flair) when present.

    When ``user["background"]`` is set and the image can be fetched, the
    foreground (avatar + username Column, etc.) is overlaid on a full-bleed
    background image with a semi-transparent dark scrim for legibility.
    Falls back to a plain centred Container — identical to the pre-background
    layout — when there is no background image.

    The header sizes itself to the foreground's natural height rather than
    clipping to a fixed height, so callers that add extra rows (follow
    button, watch-time line, ...) never get their content cut off or pushed
    out of reach. Foreground text/icons that use theme colour roles
    (``ON_SURFACE_VARIANT``, ``PRIMARY``, ...) are forced to light,
    scrim-safe variants so they stay readable regardless of the app's
    light/dark theme or the background image's own colours.

    ``padding`` defaults to ``ft.Padding(top=12, bottom=4)`` (matching the
    own-profile header).  Pass an int (e.g. ``10``) for the other-user header.
    """
    import flet as ft

    if padding is None:
        padding = ft.Padding(top=12, bottom=4)

    src = header_backdrop(user, api)

    if not src:
        return ft.Container(
            content=foreground,
            padding=padding,
            alignment=ft.Alignment.CENTER,
        )

    # Same disk-cache-first pattern as avatar()/views/ui.py's poster_image().
    from image_disk_cache import cached_path, warm

    local = cached_path(src)
    if local is not None:
        src = str(local)
    else:
        warm(src)

    # The scrim is always dark, so force theme-role colours used by the
    # foreground to light, scrim-safe values instead of whatever the app's
    # active (possibly light) theme would otherwise resolve them to.
    on_scrim_theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            on_surface=ft.Colors.WHITE,
            on_surface_variant=ft.Colors.WHITE_70,
            primary=ft.Colors.WHITE,
        )
    )

    # Background image and scrim are absolutely positioned to fill the
    # Stack's bounds; the foreground is a normal (non-positioned) child, so
    # the Stack sizes itself to fit the foreground's actual content instead
    # of clipping it to a fixed height.
    bg_layer = ft.Container(
        content=ft.Image(src=src, fit=ft.BoxFit.COVER, expand=True),
        top=0,
        left=0,
        right=0,
        bottom=0,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )
    scrim = ft.Container(
        bgcolor=ft.Colors.BLACK,
        opacity=0.6,
        top=0,
        left=0,
        right=0,
        bottom=0,
    )
    fg_layer = ft.Container(
        content=foreground,
        alignment=ft.Alignment.CENTER,
        padding=padding,
        theme=on_scrim_theme,
        theme_mode=ft.ThemeMode.LIGHT,
    )
    return ft.Container(
        content=ft.Stack([bg_layer, scrim, fg_layer], alignment=ft.Alignment.CENTER),
        border_radius=12,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )


_HALO_OFFSETS = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
_HEX_DIGITS = re.compile(r"[0-9a-fA-F]{6}")

# Saturated palette accents (red, blue, teal, ...) already read as color on
# both the light and dark theme, per premium.PALETTE's own design intent —
# only the neutrals (black/white/grey) and the near-black or near-white of any
# hue risk vanishing into a same-toned surface, so only those get the halo
# treatment.
_NEUTRAL_SATURATION_THRESHOLD = 0.15
_DARKEST_LIGHTNESS = 0.15
_LIGHTEST_LIGHTNESS = 0.9


def needs_halo(name_color: str) -> bool:
    """Whether text in `name_color` needs the halo. Only a #rrggbb colour is measured. A named Material colour (a
    built-in theme's accent, such as "red300", which Midnight uses) has no hex here and is never measured: the built-in
    accents are saturated or light-grey shades that read on the surfaces they are used on. Measuring it used to crash
    the title screen (found while checking TODO 60)."""
    import colorsys

    hex_color = name_color.lstrip("#")
    if not _HEX_DIGITS.fullmatch(hex_color):
        return False
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4))
    _, lightness, saturation = colorsys.rgb_to_hls(r, g, b)
    return saturation < _NEUTRAL_SATURATION_THRESHOLD or not _DARKEST_LIGHTNESS <= lightness <= _LIGHTEST_LIGHTNESS


def _name_halo():
    """A soft, blurred glow (not a hard-edged stroke) behind neutral-colored
    names, so black/white/grey text stays readable instead of blending into
    a same-toned surface."""
    import flet as ft

    on_surface = ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)
    return ft.TextStyle(
        shadow=[ft.BoxShadow(blur_radius=3, offset=offset, color=on_surface) for offset in _HALO_OFFSETS]
    )


def name_color_on(page, color: str | None, *, on_image: bool = False) -> str | None:
    """`color` made readable on what a name sits on under the active theme: the scrimmed header image (`on_image`) or
    the app's surface of the active brightness. Re-run on every theme switch (see `username_controls`)."""
    if not color:
        return None
    backdrop = SCRIM_BACKDROP if on_image else app_backdrop(is_light_theme(page))
    return readable_name_color(color, backdrop)


# Size reason: over the limits until BACKLOG B45 splits it.
def username_controls(
    user: dict,
    *,
    page,
    size: int = 13,
    weight=None,
    badge_size: int = 14,
    _=None,
    expand: bool = False,
    on_image: bool = False,
) -> list:
    """Username text (in the user's premium name color, when set) followed by
    their badge icon(s) — splice into any Row next to other content.

    Pass expand=True when the row also has other content after the username
    (a badge, a date, ...) so a long username gets bounded width and ellipsis
    instead of overflowing/overlapping that trailing content.

    Pass on_image=True for a name inside a profile header with a background image
    (`header_backdrop`). The chosen colour is made readable on the backdrop the name
    sits on, and kept readable when the theme switches."""
    import flet as ft

    name_color = user.get("name_color")

    def readable(current_page) -> str | None:
        return name_color_on(current_page, name_color, on_image=on_image)

    name = ft.Text(
        user.get("username") or "",
        size=size,
        weight=weight or ft.FontWeight.W_600,
        color=readable(page),
        style=_name_halo() if name_color and needs_halo(name_color) else None,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
        expand=expand,
    )
    if name_color:
        follow_theme(page, name, readable, attr="color")
    controls: list = [name]
    badges = (make(user, size=badge_size, _=_) for make in (tester_badge_icon, reviewer_badge_icon, badge_icon))
    controls += [badge for badge in badges if badge is not None]
    return controls
