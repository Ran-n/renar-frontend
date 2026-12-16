#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/14 18:21:16.007873

AbuseGuardMiddleware on websocket scopes. The Flet session travels over a
websocket, which Starlette's BaseHTTPMiddleware never passed through, so the
guard used to skip it. A banned address must now be refused before the
socket is accepted, and an address in good standing must keep working.
"""

import time

import pytest
from fastapi import FastAPI, WebSocket
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import anti_abuse
from anti_abuse import AbuseGuardMiddleware

pytestmark = pytest.mark.regression


@pytest.fixture(autouse=True)
def guard(monkeypatch):
    monkeypatch.setattr(anti_abuse, "ENABLED", True)
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "")
    monkeypatch.setattr(anti_abuse, "load_shared_state", lambda: (set(), {}))


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware, state=anti_abuse.load_shared_state())

    @app.websocket("/ws")
    async def echo(socket: WebSocket):
        await socket.accept()
        await socket.send_text(await socket.receive_text())
        await socket.close()

    return app


def test_a_permanently_banned_address_cannot_open_a_websocket(monkeypatch):
    monkeypatch.setattr(anti_abuse, "load_shared_state", lambda: ({"9.9.9.9"}, {}))
    client = TestClient(_app(), client=("9.9.9.9", 1))
    with pytest.raises(WebSocketDisconnect) as refused, client.websocket_connect("/ws"):
        pass
    assert refused.value.code == 1008


def test_a_temporarily_banned_address_cannot_open_a_websocket(monkeypatch):
    until = time.time() + 600
    monkeypatch.setattr(anti_abuse, "load_shared_state", lambda: (set(), {"8.8.8.8": until}))
    client = TestClient(_app(), client=("8.8.8.8", 1))
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws"):
        pass


def test_an_address_in_good_standing_keeps_its_websocket():
    client = TestClient(_app(), client=("1.2.3.4", 1))
    with client.websocket_connect("/ws") as socket:
        socket.send_text("hello")
        assert socket.receive_text() == "hello"


def test_a_disabled_guard_lets_a_banned_websocket_through(monkeypatch):
    monkeypatch.setattr(anti_abuse, "ENABLED", False)
    monkeypatch.setattr(anti_abuse, "load_shared_state", lambda: ({"9.9.9.9"}, {}))
    client = TestClient(_app(), client=("9.9.9.9", 1))
    with client.websocket_connect("/ws") as socket:
        socket.send_text("hi")
        assert socket.receive_text() == "hi"
