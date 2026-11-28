#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/10 22:29:06.847342
Revised: 2026/11/25 10:52:57.900729

Run Flet's session writes on the session's own event loop, whatever thread asks.

Flet 0.85 assumes every `update()` happens on the event loop, but this app
calls `page.update()` / `control.update()` from worker threads all the time
(`page.run_thread`, `threading.Timer`, `run_action`). Every update ends in
`Session.patch_control`, which diffs the control tree, rewrites the session's
control index and queues the patch on an `asyncio.Queue` — none of it
thread-safe. Two updates at once (a tap's handler on the loop plus a view's
background load, or two loads after quick navigation) corrupt the index and
the loop's ready queue: taps stop doing anything, screens stay half drawn, the
app freezes or crashes. Browsing quickly on Android hit this every time.

`install()` wraps the three session methods that write to the client
(`patch_control`, `schedule_update`, `error`). On the loop thread they run as
before. From any other thread the call is handed to the loop and the caller
waits for it, so the diff and the queue only ever see one thread and the code
after `update()` still runs once the update is applied.
"""

import asyncio
import concurrent.futures
import functools
import logging

from flet.messaging.session import Session

_log = logging.getLogger(__name__)

# How often a waiting worker checks that the loop is still alive. A loop that
# stops (app shutting down) never runs the queued call, and a worker blocked on
# it forever would also block the interpreter's exit, which joins the executor.
_POLL_S = 1.0

_INSTALLED_FLAG = "_renar_thread_safe"


def _session_loop(session: Session) -> asyncio.AbstractEventLoop | None:
    conn = session.connection
    return conn.loop if conn is not None else None


def _on_loop(loop: asyncio.AbstractEventLoop) -> bool:
    try:
        return asyncio.get_running_loop() is loop
    except RuntimeError:
        return False


def run_on_loop(loop: asyncio.AbstractEventLoop, fn, *args, **kwargs):
    """Call `fn` on `loop` from another thread and return its result.

    Exceptions raised by `fn` are re-raised here. Raises RuntimeError when the
    loop is closed or stops before running the call.
    """
    future: concurrent.futures.Future = concurrent.futures.Future()

    def run():
        if not future.set_running_or_notify_cancel():
            return
        try:
            future.set_result(fn(*args, **kwargs))
        except BaseException as exc:
            future.set_exception(exc)

    loop.call_soon_threadsafe(run)  # RuntimeError if the loop is closed
    return wait_for(future, loop)


def wait_for(future: concurrent.futures.Future, loop: asyncio.AbstractEventLoop | None):
    """The result of `future`, which `loop` has to run. Raises RuntimeError if
    the loop stops first (None: not known, waits for as long as it takes)."""
    while True:
        try:
            return future.result(timeout=_POLL_S)
        except concurrent.futures.TimeoutError:
            if future.done():
                # the call's own TimeoutError, or it ended right after this wait
                return future.result()
            if loop is not None and (loop.is_closed() or not loop.is_running()):
                future.cancel()
                raise RuntimeError("the event loop stopped before running the call") from None


def _loop_bound(method):
    @functools.wraps(method)
    def wrapper(self: Session, *args, **kwargs):
        loop = _session_loop(self)
        if loop is None or _on_loop(loop):
            return method(self, *args, **kwargs)
        return run_on_loop(loop, method, self, *args, **kwargs)

    setattr(wrapper, _INSTALLED_FLAG, True)
    return wrapper


def install() -> None:
    """Make Flet session writes thread-safe. Idempotent."""
    for name in ("patch_control", "schedule_update", "error"):
        method = getattr(Session, name)
        if getattr(method, _INSTALLED_FLAG, False):
            continue
        setattr(Session, name, _loop_bound(method))
    _log.debug("flet session writes now run on the session loop")
