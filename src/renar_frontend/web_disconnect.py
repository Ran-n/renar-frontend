#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 13:53:27.138731
Revised: 2026/12/13 22:29:25.364113

Let a browser leave the web server at any moment.

Flet 1.1's `FletApp` ends a connection in two steps: the receive loop sees the
browser go and tells the send loop to stop, then the session is marked as
disconnected, to be resumed or dropped later. Two departures break that:

- While something is being sent. The send loop raises, the session is never
  marked, and it stays in memory for good (the browser coming back gets a new
  one instead of its own).
- Before registering (a port scanner, a tab closed at once). Nobody tells the
  send loop to stop, and the connection's task waits for good.

`install()` makes both end like any other.

A session that ends this way is kept for a reconnect, for FLET_SESSION_TIMEOUT. Each kept session holds its page, its
controls and its API client, so the closed tabs of a busy server add up: `install()` also keeps at most
`MAX_RETAINED_SESSIONS` of them, releasing the oldest at once (design-decisions.md, "Web server memory per
visitor").
"""

import functools
import logging
from types import SimpleNamespace

from flet_web.fastapi.flet_app import FletApp
from flet_web.fastapi.flet_app_manager import FletAppManager
from starlette.websockets import WebSocketDisconnect

from session_exit import end_session

_log = logging.getLogger(__name__)

# FletApp's private members, by their mangled names.
_WEBSOCKET = "_FletApp__websocket"
_QUEUE = "_FletApp__send_queue"
_SESSION = "_FletApp__session"
_SEND_LOOP = "_FletApp__send_loop"
_RECEIVE_LOOP = "_FletApp__receive_loop"
# FletAppManager's private registry of sessions, by key.
_SESSIONS = "_FletAppManager__sessions"

# Disconnected sessions kept for a reconnect, at most: the most recently closed ones. Older ones are released at once.
MAX_RETAINED_SESSIONS = 8

_INSTALLED_FLAG = "_renar_web_disconnect"

# No session has this id, so there is none to mark as disconnected.
_UNREGISTERED = SimpleNamespace(id="unregistered")


async def _send_loop(app) -> None:
    """FletApp's own, except that it outlives the browser: what is queued
    until the receive loop stops it has nobody to go to."""
    websocket, queue = getattr(app, _WEBSOCKET), getattr(app, _QUEUE)
    connected = True
    while (message := await queue.get()) is not None:
        if not connected:
            continue
        try:
            await websocket.send_bytes(message)
        except (WebSocketDisconnect, RuntimeError) as exc:  # what starlette raises once it is closed
            connected = False
            _log.info("the browser left while it was sent something (%s)", type(exc).__name__)
    setattr(app, _WEBSOCKET, None)
    setattr(app, _QUEUE, None)


def _stopping_the_send_loop(receive_loop):
    @functools.wraps(receive_loop)
    async def wrapper(app) -> None:
        await receive_loop(app)
        if getattr(app, _SESSION) is None:
            setattr(app, _SESSION, _UNREGISTERED)
            await getattr(app, _QUEUE).put(None)

    return wrapper


async def evict_beyond(manager, limit: int) -> list[str]:
    """Release the oldest disconnected sessions of `manager` beyond `limit`; returns the released keys.

    A disconnected session has an `expires_at`, set when it disconnected; a connected one has none. Every disconnect
    uses the same timeout, so the earliest `expires_at` is the longest closed.
    """
    sessions = getattr(manager, _SESSIONS)
    disconnected = sorted(
        (session.expires_at, key) for key, session in sessions.items() if session.expires_at is not None
    )
    released = [key for _, key in disconnected[: max(0, len(disconnected) - limit)]]
    for key in released:
        _log.info("closed session released: more than %d closed sessions are not kept", limit)
        await manager.delete_session(key)
    return released


def _ending_the_tasks_of(delete_session):
    """Deleting a session cancels the tasks its page still runs: no reconnect can reach them any more.

    Flet deletes a session in two cases, the expiry it runs itself and `evict_beyond`, and its close event does not
    reach the page for a session that is gone, so this wrapper is the one place that ends them.
    """

    @functools.wraps(delete_session)
    async def wrapper(manager, session_id: str) -> None:
        session = getattr(manager, _SESSIONS).get(session_id)
        await delete_session(manager, session_id)
        if session is not None:
            end_session(session)

    return wrapper


def _keeping_the_most_recent(disconnect_session):
    @functools.wraps(disconnect_session)
    async def wrapper(manager, session_id: str, session_timeout_seconds: int) -> None:
        await disconnect_session(manager, session_id, session_timeout_seconds)
        await evict_beyond(manager, MAX_RETAINED_SESSIONS)

    return wrapper


def install() -> None:
    """Idempotent. Call it before the server starts."""
    if getattr(FletApp, _INSTALLED_FLAG, False):
        return
    receive_loop = getattr(FletApp, _RECEIVE_LOOP)
    getattr(FletApp, _SEND_LOOP)  # a Flet without it must fail here, not keep its own
    setattr(FletApp, _SEND_LOOP, _send_loop)
    setattr(FletApp, _RECEIVE_LOOP, _stopping_the_send_loop(receive_loop))
    FletAppManager.disconnect_session = _keeping_the_most_recent(FletAppManager.disconnect_session)
    FletAppManager.delete_session = _ending_the_tasks_of(FletAppManager.delete_session)
    setattr(FletApp, _INSTALLED_FLAG, True)
