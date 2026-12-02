#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 13:53:27.604658
Revised: 2026/12/01 12:47:15.721581

Tests for web_disconnect.py: a browser leaving the web server mid-send, or
before registering. Drives Flet's own FletApp with a fake socket.
"""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import msgpack
import pytest
from flet.messaging.protocol import MessageAction
from flet_web.fastapi import flet_app
from flet_web.fastapi.flet_app import FletApp
from flet_web.fastapi.flet_app_manager import FletAppManager
from starlette.datastructures import URL
from starlette.websockets import WebSocketDisconnect

import web_disconnect

pytestmark = pytest.mark.regression

_REGISTER = b"\x00" + msgpack.packb([
    MessageAction.REGISTER_CLIENT.value,
    {"session_id": None, "page_name": "", "page": {"route": "/"}},
])


class FakeSocket:
    """A browser that says `messages` and leaves; sending to it raises
    `send_error` from the start, as if it had gone meanwhile."""

    client = SimpleNamespace(host="203.0.113.7")
    headers = {"user-agent": "test"}
    cookies: dict = {}
    url = URL("http://testserver/ws")
    scope = {"root_path": ""}

    def __init__(self, *messages, send_error=None):
        self.messages = list(messages)
        self.send_error = send_error
        self.sent = []

    async def accept(self):
        pass

    async def receive_bytes(self):
        await asyncio.sleep(0.05)  # the send loop runs meanwhile
        if not self.messages:
            raise WebSocketDisconnect(1001)
        return self.messages.pop(0)

    async def send_bytes(self, data):
        if self.send_error:
            raise self.send_error
        self.sent.append(data)


@pytest.fixture(autouse=True)
def installed():
    """Installed for one test only: what it replaces is put back."""
    names = (web_disconnect._SEND_LOOP, web_disconnect._RECEIVE_LOOP)
    own = {name: getattr(FletApp, name) for name in names}
    own_disconnect, own_delete = FletAppManager.disconnect_session, FletAppManager.delete_session
    web_disconnect.install()
    yield
    for name, loop in own.items():
        setattr(FletApp, name, loop)
    FletAppManager.disconnect_session = own_disconnect
    FletAppManager.delete_session = own_delete
    if hasattr(FletApp, web_disconnect._INSTALLED_FLAG):
        delattr(FletApp, web_disconnect._INSTALLED_FLAG)


@pytest.fixture
def disconnected(monkeypatch):
    """The sessions marked as disconnected."""
    ids = []

    async def mark(session_id, timeout):
        ids.append(session_id)

    monkeypatch.setattr(flet_app.app_manager, "disconnect_session", mark)
    return ids


def _visit(socket):
    async def visit():
        app = FletApp(
            loop=asyncio.get_running_loop(),
            executor=None,
            main=lambda page: None,
            before_main=None,
            session_timeout_seconds=1,
            oauth_state_timeout_seconds=1,
        )
        await asyncio.wait_for(app.handle(socket), timeout=10)
        return app

    return asyncio.run(visit())


@pytest.mark.parametrize("error", [WebSocketDisconnect(1006), RuntimeError("close message has been sent")])
def test_leaving_while_sent_something_still_ends_the_session(disconnected, caplog, error):
    with caplog.at_level("INFO"):
        app = _visit(FakeSocket(_REGISTER, b"", b"", send_error=error))
    assert len(disconnected) == 1 and "unregistered" not in disconnected[0]
    assert getattr(app, web_disconnect._QUEUE) is None
    assert caplog.text.count("the browser left while it was sent something") == 1


def test_an_ordinary_visit_is_answered_and_ended(disconnected):
    socket = FakeSocket(_REGISTER)
    _visit(socket)
    assert socket.sent
    assert len(disconnected) == 1


def test_leaving_before_registering_ends_the_connection(disconnected):
    socket = FakeSocket()
    app = _visit(socket)  # waited for ever
    assert getattr(app, web_disconnect._QUEUE) is None
    assert ["unregistered" in session_id for session_id in disconnected] == [True]


def test_any_other_failure_is_still_an_error(disconnected):
    with pytest.raises(ValueError, match="not the socket"):
        _visit(FakeSocket(_REGISTER, send_error=ValueError("not the socket")))


def test_installing_twice_changes_nothing():
    loop = getattr(FletApp, web_disconnect._RECEIVE_LOOP)
    web_disconnect.install()
    assert getattr(FletApp, web_disconnect._RECEIVE_LOOP) is loop


class FakeManager:
    """Flet's session registry, by key, and the deletion that releases one."""

    def __init__(self, sessions: dict):
        setattr(self, web_disconnect._SESSIONS, sessions)
        self.deleted: list[str] = []

    async def delete_session(self, key: str) -> None:
        self.deleted.append(key)
        getattr(self, web_disconnect._SESSIONS).pop(key)


def _closed_at(minute: int) -> datetime:
    return datetime(2026, 12, 1, 9, minute, tzinfo=UTC)


def test_the_closed_sessions_beyond_the_limit_are_released_oldest_first():
    manager = FakeManager({
        "oldest": SimpleNamespace(expires_at=_closed_at(1)),
        "middle": SimpleNamespace(expires_at=_closed_at(2)),
        "newest": SimpleNamespace(expires_at=_closed_at(3)),
        "connected": SimpleNamespace(expires_at=None),
    })
    released = asyncio.run(web_disconnect.evict_beyond(manager, 2))
    assert released == ["oldest"]
    assert manager.deleted == ["oldest"]
    assert set(getattr(manager, web_disconnect._SESSIONS)) == {"middle", "newest", "connected"}


def test_nothing_is_released_while_the_closed_sessions_fit_the_limit():
    manager = FakeManager({
        "a": SimpleNamespace(expires_at=_closed_at(1)),
        "connected": SimpleNamespace(expires_at=None),
    })
    assert asyncio.run(web_disconnect.evict_beyond(manager, 1)) == []
    assert manager.deleted == []


def test_a_disconnect_past_the_limit_releases_the_oldest_closed_session(monkeypatch):
    monkeypatch.setattr(web_disconnect, "MAX_RETAINED_SESSIONS", 2)
    closed = iter(range(1, 10))

    async def mark_disconnected(manager, session_id: str, timeout: int) -> None:
        getattr(manager, web_disconnect._SESSIONS)[session_id].expires_at = _closed_at(next(closed))

    disconnect = web_disconnect._keeping_the_most_recent(mark_disconnected)
    manager = FakeManager({key: SimpleNamespace(expires_at=None) for key in ("a", "b", "c")})
    for key in ("a", "b", "c"):
        asyncio.run(disconnect(manager, key, 300))
    assert manager.deleted == ["a"]
    assert set(getattr(manager, web_disconnect._SESSIONS)) == {"b", "c"}


def test_the_limit_is_eight_closed_sessions():
    assert web_disconnect.MAX_RETAINED_SESSIONS == 8
