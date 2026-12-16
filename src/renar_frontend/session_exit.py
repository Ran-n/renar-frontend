#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:50:00.000000
Revised: 2026/12/14 02:10:34.812606

What ends a session, and what a desktop window close ends.

Flet 1.1 reports three moments of a web session: the browser tab leaves
(`on_disconnect`), the session expires (`on_close`, about an hour later), and
the session comes back (`on_connect`). Each end releases what the session
holds: its events stream, and its client's pooled connections and cached
results (`ApiClient.close`). A web session that is deleted also cancels the
tasks its page still runs and releases its client (`web_disconnect`, `end_session`); a tab that
only closed keeps them, for a reconnect. A desktop window close also cancels a running
update download, which would otherwise be killed mid-write. Flet 1.1 has no
event for an Android activity being destroyed, so Android is not covered.
"""

import asyncio
import functools
import logging
import weakref

import flet as ft

import app_update
import window_memory
from api_client import ApiClient
from events_stream import EventsListener
from update.runtime import desktop

_log = logging.getLogger(__name__)

# `page.window` is a desktop-only control: on Android or iOS there is no window to close.
_DESKTOP = (ft.PagePlatform.WINDOWS, ft.PagePlatform.MACOS, ft.PagePlatform.LINUX)
_GEOMETRY_EVENTS = (ft.WindowEventType.RESIZED, ft.WindowEventType.MOVED)
# a window's size and position are written once it has been still this long (seconds), not on every event
GEOMETRY_QUIET_SECONDS = 0.5

# The futures of each session's `run_task` calls that are still running (see track_page_tasks). Keyed by the
# session, held until it is deleted: a page can be collected while its loop task runs on, so the page is no key.
_session_tasks: dict[object, set] = {}
# The sessions already deleted: a task a remount starts for one of them is cancelled at once.
_ended_sessions: weakref.WeakSet = weakref.WeakSet()
# What each live web session releases when it is deleted (see wire_session_exit), by session until then.
_releasers: dict[object, object] = {}
_TRACKED = "_renar_tracks_tasks"


def release_session(api: ApiClient, events: EventsListener, reason: str) -> None:
    """Stop the session's events stream, close its connections and drop its cached results.

    Logs one INFO line, named by `reason`.
    """
    events.stop()
    api.close()
    _log.info("%s: connections, events stream and cached results released", reason)


def track_page_tasks() -> None:
    """Record the task each `Page.run_task()` starts, so a deleted session can cancel the ones still running.

    Idempotent. Web only (see serve_web.run): desktop and mobile sessions do not expire this way.
    """
    if getattr(ft.Page.run_task, _TRACKED, False):
        return
    original = ft.Page.run_task

    @functools.wraps(original)
    def run_task(page: ft.Page, handler, *args, **kwargs):
        future = original(page, handler, *args, **kwargs)
        session = page.session
        if session in _ended_sessions:
            future.cancel()
            return future
        tasks = _session_tasks.setdefault(session, set())
        tasks.add(future)
        future.add_done_callback(tasks.discard)  # the set holds no page: the callback takes only the set
        return future

    setattr(run_task, _TRACKED, True)
    ft.Page.run_task = run_task


def end_session(session) -> int:
    """Release what a deleted session holds for good; returns how many of its tasks were still running.

    Called when Flet deletes the session, so no reconnect can reach it again. Its tasks are cancelled (Flet drops
    every update to a disconnected session, so a task that loops on the screen, a pulsing logo, would otherwise run
    for ever), then its events stream and client are released and its page's views are cleared: the page is kept
    alive by its controls' callbacks and the context of its tasks, and no one will show those controls again.
    """
    _ended_sessions.add(session)
    tasks = _session_tasks.pop(session, set())
    running = list(tasks)  # cancel() runs each one's done callback, which removes it from `tasks`
    for future in running:
        future.cancel()
    releaser = _releasers.pop(session, None)
    if releaser is not None:
        releaser()
    return len(running)


def _release_deleted_session(page: ft.Page, api: ApiClient, events: EventsListener) -> None:
    release_session(api, events, "web session deleted")
    page.views.clear()


def wire_session_exit(page: ft.Page, api: ApiClient, events: EventsListener) -> None:
    """Hook the session's ends onto `page`. A desktop window's close is handled here too."""
    if page.web:
        _releasers[page.session] = functools.partial(_release_deleted_session, page, api, events)

    def tab_closed(e: ft.ControlEvent) -> None:
        release_session(api, events, "browser tab closed")

    def expired(e: ft.ControlEvent) -> None:
        release_session(api, events, "web session expired")

    def reconnected(e: ft.ControlEvent) -> None:
        api.reopen()
        events.start(page.run_task)  # does nothing unless signed in and not already listening

    page.on_disconnect = tab_closed
    page.on_close = expired
    page.on_connect = reconnected
    if not page.web and page.platform in _DESKTOP:
        page.window.prevent_close = True
        page.window.on_event = _window_handler(page, api, events)


async def _quiet_period() -> None:
    """Wait until the window has been still for a while: a drag sends many move and resize events."""
    await asyncio.sleep(GEOMETRY_QUIET_SECONDS)


async def _stop_updaters() -> None:
    """At window close, off the UI loop: running downloads stop, then a pending desktop restart starts (its helper).
    Each updater runs even when the other failed, and each failure is logged."""
    controller = app_update.controller()
    if controller is not None:
        try:
            await asyncio.to_thread(controller.cancel)  # cancel() waits for the download thread to end
        except Exception:
            _log.exception("stopping the app update at window close failed")
    desktop_updater = desktop()
    if desktop_updater is not None:
        try:
            await asyncio.to_thread(desktop_updater.on_app_exit)
        except Exception:
            _log.exception("starting the pending desktop update at window close failed")


async def _close_steps(page: ft.Page, api: ApiClient, events: EventsListener) -> None:
    """The steps of a window close. Each runs even when an earlier one failed, and each failure is logged: a failed
    release must not skip stopping the updaters."""
    try:
        await window_memory.remember(page)  # the last geometry, written before the window goes
    except Exception:
        _log.exception("saving the window geometry at close failed")
    try:
        release_session(api, events, "window closed")
    except Exception:
        _log.exception("releasing the session at window close failed")
    try:
        await _stop_updaters()
    except Exception:
        _log.exception("stopping the updaters at window close failed")


def _window_handler(page: ft.Page, api: ApiClient, events: EventsListener):
    # the save the last move or resize scheduled; a newer event replaces it
    pending: list[asyncio.Task] = []

    def cancel_pending() -> None:
        while pending:
            pending.pop().cancel()

    async def save_when_still() -> None:
        await _quiet_period()
        await window_memory.remember(page)

    async def window_event(e: ft.WindowEvent) -> None:
        if e.type in _GEOMETRY_EVENTS:
            cancel_pending()
            pending.append(asyncio.create_task(save_when_still()))
            return
        if e.type != ft.WindowEventType.CLOSE:
            return
        try:
            cancel_pending()
            await _close_steps(page, api, events)
        finally:
            await page.window.destroy()

    return window_event
