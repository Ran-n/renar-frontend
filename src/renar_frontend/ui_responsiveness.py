#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 17:09:17.485598
Revised: 2026/12/07 17:22:55.678289

Keep the UI's event loop responsive, and say so when it isn't.

Everything the app shows goes through one asyncio loop: taps and scrolls come
in on it, and every `update()` diffs controls on it. Whatever holds that loop
(a slow handler, a huge diff, an import) freezes the whole app for as long.

Two parts:

`install()` stops Flet's automatic update after continuous events. Flet runs a
whole-page update after every event handler that didn't call `update()`
itself. Scroll and drag events arrive many times a second, so a handler that
only records an offset re-diffed the entire page for each one. A handler for
one of these events that changes a control must update it itself.

`watch(loop)` starts a watchdog thread that notices when the loop stops taking
callbacks and logs how long it was held and what it was running. With
`RENAR_STALL_LOG` set, each stall is also appended to that file as a JSON
line, which is how tests/integration/test_e2e_responsiveness.py enforces a
budget.
"""

import asyncio
import contextvars
import functools
import json
import logging
import os
import sys
import threading
import time
import traceback
import weakref
from dataclasses import dataclass
from enum import Enum

from flet.controls.base_control import BaseControl
from flet.controls.context import context
from flet.messaging.session import Session

_log = logging.getLogger(__name__)

# Events that fire continuously while a gesture lasts.
CONTINUOUS_EVENTS = frozenset({
    "scroll",
    "hover",
    "pan_update",
    "horizontal_drag_update",
    "vertical_drag_update",
    "scale_update",
})

# A loop held this long is logged. A frame is 16 ms; a pause under a tenth of
# a second isn't felt as one, and logging those would bury the real ones.
STALL_LOG_MS = 250

# Holds that begin this soon after the watchdog starts are marked as startup:
# a cold process loads Flet and the first screen's code on the loop, under the
# splash, before there is anything to tap. They are still logged, but they are
# a start-up time matter, not the app freezing in use.
STARTUP_S = 15.0

_PING_INTERVAL_S = 0.1
_SAMPLE_INTERVAL_S = 0.05
_STACK_FRAMES = 24

STALL_LOG_ENV = "RENAR_STALL_LOG"

_INSTALLED_FLAG = "_renar_responsive"

_current_event: contextvars.ContextVar[str | None] = contextvars.ContextVar("renar_current_event", default=None)


def _patch(cls, name: str, wrap) -> None:
    method = getattr(cls, name)
    if getattr(method, _INSTALLED_FLAG, False):
        return
    wrapper = wrap(method)
    setattr(wrapper, _INSTALLED_FLAG, True)
    setattr(cls, name, wrapper)


def _wrap_trigger_event(method):
    @functools.wraps(method)
    async def trigger_event(self, event_name, *args, **kwargs):
        token = _current_event.set(event_name)
        try:
            return await method(self, event_name, *args, **kwargs)
        finally:
            _current_event.reset(token)

    return trigger_event


def _wrap_after_event(method):
    @functools.wraps(method)
    async def after_event(self, *args, **kwargs):
        if _current_event.get() in CONTINUOUS_EVENTS:
            context.disable_auto_update()  # this event's own state, not the app's
        return await method(self, *args, **kwargs)

    return after_event


def install() -> None:
    """Stop the automatic whole-page update after continuous events. Idempotent."""
    _patch(BaseControl, "_trigger_event", _wrap_trigger_event)
    _patch(Session, "after_event", _wrap_after_event)


# ---------- watchdog ----------

_watched: weakref.WeakSet[asyncio.AbstractEventLoop] = weakref.WeakSet()
_watched_lock = threading.Lock()


def _stack_of(thread_id: int) -> list[str]:
    frame = sys._current_frames().get(thread_id)
    if frame is None:
        return []
    # The import machinery's own frames say nothing about who asked for the
    # import, and a deep one would fill the whole report with them.
    frames = [f for f in traceback.extract_stack(frame) if not f.filename.startswith("<frozen importlib")]
    return [f"{os.path.basename(f.filename)}:{f.lineno}:{f.name}" for f in frames[-_STACK_FRAMES:]]


# Innermost frame of a loop that is waiting for work, per platform selector.
_IDLE_FRAMES = (":select", ":_poll")


def _idle(stack: list[str]) -> bool:
    """Whether the loop was sampled waiting for work, not running any.

    A loop that is idle yet slow to answer is not being held by the app: the
    machine is too busy to schedule its thread (seen with the CPU pinned at
    99% by other programs, as waits of seconds inside the selector).
    """
    return bool(stack) and stack[-1].endswith(_IDLE_FRAMES)


class Phase(Enum):
    """When a hold happened: inside the startup window, or once the app was running."""

    STARTUP = "startup"
    RUNNING = "running"


@dataclass(frozen=True)
class Stall:
    """One hold of the UI loop: how long it lasted (`ms`), the frames it was in (`stack`) and its `phase`."""

    ms: float
    stack: list[str]
    phase: Phase


def _report(stall: Stall) -> None:
    startup = stall.phase is Phase.STARTUP
    _log.warning(
        "UI loop held for %.0f ms%s in: %s",
        stall.ms,
        " during startup" if startup else "",
        " > ".join(stall.stack) or "unknown",
    )
    path = os.environ.get(STALL_LOG_ENV)
    if not path:
        return
    try:
        entry = {"ms": round(stall.ms), "stack": stall.stack, "at": time.time(), "startup": startup}
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError:
        _log.warning("could not write the stall log %s", path, exc_info=True)


# Size reason: over the limits until BACKLOG B67 splits it.
def _sample_until_answered(
    loop: asyncio.AbstractEventLoop, answered: threading.Event, loop_thread_id: int, sent: float
) -> tuple[list[str], int] | None:
    """Samples the loop's frames while it has not answered the ping. Returns the frames of the hold (taken once it is
    long enough to matter) and how many samples were taken; None when the loop closed meanwhile."""
    stack: list[str] = []
    samples = 0
    while not answered.wait(_SAMPLE_INTERVAL_S):
        if loop.is_closed() or not loop.is_running():
            return None
        samples += 1
        if not stack and (time.monotonic() - sent) * 1000 >= STALL_LOG_MS / 2:
            stack = _stack_of(loop_thread_id)
    return stack, samples


def _watch_loop(loop: asyncio.AbstractEventLoop, loop_thread_id: int) -> None:
    started = time.monotonic()
    while not loop.is_closed():
        answered = threading.Event()
        sent = time.monotonic()
        try:
            loop.call_soon_threadsafe(answered.set)
        except RuntimeError:
            return  # the loop closed between the check and the call
        sampled = _sample_until_answered(loop, answered, loop_thread_id, sent)
        if sampled is None:
            return
        stack, samples = sampled
        stall_ms = (time.monotonic() - sent) * 1000
        # This thread sampled every 50 ms while it waited. Far fewer samples
        # than the wait allows means the whole process was suspended (the
        # phone slept, the app was in the background), not the loop held.
        suspended = samples < stall_ms / 1000 / _SAMPLE_INTERVAL_S / 2
        if stall_ms >= STALL_LOG_MS and not suspended and not _idle(stack):
            phase = Phase.STARTUP if sent - started < STARTUP_S else Phase.RUNNING
            _report(Stall(stall_ms, stack, phase))
        time.sleep(_PING_INTERVAL_S)


def watch(loop: asyncio.AbstractEventLoop) -> bool:
    """Start watching `loop` for stalls. Call it from the loop's own thread.

    Returns False when that loop is already watched. The watchdog is a daemon
    thread and ends with the loop, so it never holds up shutdown.
    """
    with _watched_lock:
        if loop in _watched:
            return False
        _watched.add(loop)
    threading.Thread(
        target=_watch_loop,
        args=(loop, threading.get_ident()),
        name="ui-stall-watchdog",
        daemon=True,
    ).start()
    return True
