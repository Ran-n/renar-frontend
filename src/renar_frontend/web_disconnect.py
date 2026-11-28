#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 13:53:27.138731
Revised: 2026/11/25 13:53:27.138731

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
"""

import functools
import logging
from types import SimpleNamespace

from flet_web.fastapi.flet_app import FletApp
from starlette.websockets import WebSocketDisconnect

_log = logging.getLogger(__name__)

# FletApp's private members, by their mangled names.
_WEBSOCKET = "_FletApp__websocket"
_QUEUE = "_FletApp__send_queue"
_SESSION = "_FletApp__session"
_SEND_LOOP = "_FletApp__send_loop"
_RECEIVE_LOOP = "_FletApp__receive_loop"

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


def install() -> None:
    """Idempotent. Call it before the server starts."""
    if getattr(FletApp, _INSTALLED_FLAG, False):
        return
    receive_loop = getattr(FletApp, _RECEIVE_LOOP)
    getattr(FletApp, _SEND_LOOP)  # a Flet without it must fail here, not keep its own
    setattr(FletApp, _SEND_LOOP, _send_loop)
    setattr(FletApp, _RECEIVE_LOOP, _stopping_the_send_loop(receive_loop))
    setattr(FletApp, _INSTALLED_FLAG, True)
