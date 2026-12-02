#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:15:59.301696
Revised: 2026/11/30 08:42:53.982290

The interactive Renar mark: a tap replays its self-drawing reveal, a double-tap
spins it one full turn. Imports flet at module level, so it is loaded lazily by
`branding.interactive_mark` (the package itself stays cheap to import).
"""

import asyncio
import math
import weakref
from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from branding import Look, _look_loaded, _mounted_page, _page_marks, mark_look, page_look


@dataclass(frozen=True)
class MarkLook:
    """One look of the mark: its static image, its reveal frames and its spin frames. `look` says which page look it
    belongs to; None means the look is fixed and does not follow the page theme."""

    b64: str | None
    draw_frames: list | None
    spin_frames: list | None
    look: Look | None = None


@dataclass(frozen=True)
class MarkOptions:
    """How the mark behaves. `auto_draw` plays the reveal once on mount (login/register splash) instead of waiting
    for a first tap. `on_tap` fires alongside every tap, e.g. the home button's navigation."""

    auto_draw: bool = False
    on_tap: Callable | None = None


def build_interactive_mark(look: MarkLook, size: int, options: MarkOptions) -> object:
    """The gesture control for `look`, or a plain play icon when there is no image to show."""
    if not look.b64:
        return ft.GestureDetector(
            content=ft.Icon(ft.Icons.PLAY_CIRCLE, size=size), on_tap=options.on_tap, mouse_cursor=ft.MouseCursor.CLICK
        )
    return InteractiveMark(look, size, options)


class InteractiveMark(ft.GestureDetector):
    """Tap replays the self-drawing reveal; double-tap spins the mark one full turn. Until the first reveal the plain
    static mark shows; a reveal ends holding its last frame, which draws the same mark.

    The reveal is real raster content change (spiral tracing out frame by frame) so it has to be server-driven, one
    `img.src` swap per frame. The spin isn't: the ring layer is a plain circle, rotation-invariant, so turning the
    whole mark 360 degrees looks identical to the old approach. A client-side `rotate` transform gets Flutter to
    interpolate the turn at its own frame rate instead of pushing ~10 src swaps/sec over the socket.

    A `_playing` guard (shared by both gestures) drops a tap mid-spin or a double-tap mid-reveal rather than queueing
    or overlapping it with the one in flight. `gapless_playback` keeps the previous draw frame on screen while the next
    decodes, so a src swap never blanks the image for a beat.
    """

    def __init__(self, look: MarkLook, size: int, options: MarkOptions) -> None:
        # Matches the total runtime of the old 24-frame/100ms spin sequence, so the turn still takes as long as it
        # used to: only the smoothness changes, not the pacing.
        spin_ms = sum(duration for _, duration in look.spin_frames) if look.spin_frames else 0
        self._img = ft.Image(src=look.b64, width=size, height=size, fit=ft.BoxFit.CONTAIN, gapless_playback=True)
        self._spin_host = ft.Container(
            content=self._img,
            width=size,
            height=size,
            alignment=ft.Alignment.CENTER,
            rotate=0.0,
            animate_rotation=ft.Animation(spin_ms or 1, ft.AnimationCurve.EASE_IN_OUT),
        )
        super().__init__(
            content=self._spin_host,
            on_tap=lambda e: e.control.draw(),
            # Wiring on_double_tap at all makes Flutter hold every single tap for the double-tap timeout before firing
            # it, so it is only wired where spin is reachable.
            on_double_tap=(lambda e: e.control.spin()) if look.spin_frames else None,
            mouse_cursor=ft.MouseCursor.CLICK,
        )
        self._spin_host.on_animation_end = self._spin_done
        self._auto_draw = options.auto_draw
        self._on_tap = options.on_tap
        self._generation = 0
        self._playing = False
        self._spin_angle = 0.0
        # The look and frames the mark shows now; set_look swaps them on a theme switch.
        self._look = look.look
        self._draw_frames = look.draw_frames
        self._spin_frames = look.spin_frames

    def did_mount(self):
        page = _mounted_page(self)
        # A fixed-look mark (look None, e.g. the About previews) never follows the page theme: it is not registered.
        if page is not None and self._look is not None:
            _page_marks.setdefault(page, weakref.WeakSet()).add(self)
            self.look_changed(page_look(page))
        if self._auto_draw:
            self._start_draw()

    def look_changed(self, look: Look) -> None:
        """The page now shows `look`: show that look's mark (see sync_logo_theme). The frame files of a look not shown
        yet are read on a worker thread, never on the UI loop. A fixed-look mark ignores every change."""
        if self._look is None or look is self._look:
            return
        if _look_loaded(look):
            self.set_look(*mark_look(look))
            self._look = look
            return
        page = _mounted_page(self)
        if page is not None:
            page.run_thread(self._load_look, look, page)

    def _load_look(self, look: Look, page) -> None:
        parts = mark_look(look)  # worker thread: the slow disk read happens here
        if page_look(page) is look:  # not superseded by a switch back meanwhile
            self.set_look(*parts)
            self._look = look

    def set_look(self, b64: str, draw, spin) -> None:
        """Show another look's mark. A reveal in progress ends on the resting mark, and later taps and double-taps play
        the new look's frames."""
        self._generation += 1  # ends a reveal in flight, see _play_draw
        self._playing = False
        self._draw_frames = draw
        self._spin_frames = spin
        self._img.src = b64
        if _mounted_page(self) is not None:
            try:
                self._img.update()
            except RuntimeError:
                return  # session torn down meanwhile

    async def _play_draw(self, generation: int) -> None:
        self._playing = True
        try:
            frames = self._draw_frames
            last = len(frames) - 1
            for i, (src, duration_ms) in enumerate(frames):
                if generation != self._generation or _mounted_page(self) is None:
                    return  # superseded by a newer gesture, or unmounted mid-reveal
                self._img.src = src
                try:
                    self._img.update()
                except RuntimeError:
                    return  # session torn down mid-reveal, before will_unmount ran
                if i == last:
                    return
                await asyncio.sleep(duration_ms / 1000)
        finally:
            if generation == self._generation:
                self._playing = False

    def _start_draw(self) -> None:
        page = _mounted_page(self)
        if self._playing or not self._draw_frames or page is None:
            return
        self._generation += 1
        page.run_task(self._play_draw, self._generation)

    def draw(self, e: object | None = None) -> None:
        # A real tap: fire the caller's own handler (e.g. home_button's navigate) alongside the reveal. did_mount's
        # auto-play calls _start_draw directly instead of this: it isn't a tap, so it must not re-fire on_tap
        # (home_button's navigate would loop: mount -> navigate("/home") -> remount -> navigate again).
        if self._on_tap is not None:
            self._on_tap(e)
        self._start_draw()

    def spin(self, e: object | None = None) -> None:
        if self._playing or not self._spin_frames or _mounted_page(self) is None:
            return
        self._playing = True
        self._spin_angle += 2 * math.pi
        self._spin_host.rotate = ft.Rotate(self._spin_angle)
        self._spin_host.update()

    def _spin_done(self, e: object | None = None) -> None:
        self._playing = False
