#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:22:13.051975
Revised: 2026/12/09 00:54:16.811425

The session's open connection to the backend's `GET /events` stream.

Server-Sent Events over plain httpx rather than a WebSocket: the `websockets`
package has no prebuilt wheels for this app's Android/iOS build targets, while
httpx is already a dependency and streams a chunked response the same way.

One stream per sign-in: `start()` after it, `stop()` at sign-out, so no stream
keeps listening for an account that left, and the next one gets its own.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx

from api_client import ApiClient, _tls_context, new_async_http_client

_log = logging.getLogger(__name__)

# The server sends a heartbeat every 25 s: this long without a byte means the
# connection is dead (a phone that slept, a network change) and nothing else
# would ever notice.
_READ_TIMEOUT_S = 60.0
_TIMEOUT = httpx.Timeout(connect=10, read=_READ_TIMEOUT_S, write=10, pool=10)
_BACKOFF_FIRST_S = 2.0
_BACKOFF_MAX_S = 60.0
_EVENT_PREFIX = "event:"


class SignedOutError(Exception):
    """The server no longer accepts the session's token."""


class EventsListener:
    """Keeps the stream open and hands each event's type to `handle_event`."""

    def __init__(self, api: ApiClient, handle_event: Callable[[str], Awaitable[None]]):
        self._api = api
        self._handle_event = handle_event
        self._task = None
        self._backoff = _BACKOFF_FIRST_S

    def start(self, run_task: Callable) -> None:
        """Listen in the background, unless it already does."""
        if self._api.token is not None and (self._task is None or self._task.done()):
            self._task = run_task(self._run)

    def stop(self) -> None:
        """Close the stream. Callable from any thread."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()

    async def _run(self) -> None:
        self._backoff = _BACKOFF_FIRST_S
        while self._api.token is not None:
            try:
                await self._listen()
                _log.info("the events stream ended, reconnecting in %.0fs", self._backoff)
            except SignedOutError:
                _log.info("the events stream refused this session: not reconnecting")
                return
            except httpx.TransportError as err:
                _log.info("events stream disconnected (%r), reconnecting in %.0fs", err, self._backoff)
            except Exception:
                _log.exception("events stream failed, reconnecting in %.0fs", self._backoff)
            await asyncio.sleep(self._backoff)
            self._backoff = min(self._backoff * 2, _BACKOFF_MAX_S)

    def _new_client(self) -> httpx.AsyncClient:
        """The stream's client, on the process's one TLS context: a client made without `verify` builds and loads
        a context of its own for every connection, and each one's certificate store stays in memory until it goes."""
        return new_async_http_client(base_url=self._api.base_url, timeout=_TIMEOUT, verify=_tls_context())

    async def _listen(self) -> None:
        """One connection, until it ends."""
        # a client loads the certificate store when it is made: not on the loop
        client = await asyncio.to_thread(self._new_client)
        headers = {"Authorization": f"Bearer {self._api.token}"}
        async with client, client.stream("GET", "/events", headers=headers) as resp:
            if resp.status_code == httpx.codes.UNAUTHORIZED:
                raise SignedOutError
            if resp.status_code != httpx.codes.OK:
                _log.warning("could not open the events stream: HTTP %s", resp.status_code)
                return
            self._backoff = _BACKOFF_FIRST_S
            await self._dispatch(resp.aiter_lines())

    async def _dispatch(self, lines: AsyncIterator[str]) -> None:
        async for line in lines:
            if not line.startswith(_EVENT_PREFIX):
                continue  # blank separator lines and ": heartbeat" comments
            event_type = line.removeprefix(_EVENT_PREFIX).strip()
            try:
                await self._handle_event(event_type)
            except Exception:
                # the app's own failure, not the connection's: keep listening
                _log.exception("could not handle the server event %s", event_type)
