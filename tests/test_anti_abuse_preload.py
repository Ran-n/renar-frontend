#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.737910
Revised: 2026/12/14 18:21:11.737910

The guard's ban list is fetched before the web server starts, not when the middleware is built: Starlette builds it on
the first request, on the event loop, where a slow backend would stall every visitor. The middleware takes the list it
is given, and an unreachable backend still starts the server with no shared bans.
"""

from unittest.mock import MagicMock, patch

import httpx
import pytest

import anti_abuse
from anti_abuse import AbuseGuardMiddleware

pytestmark = pytest.mark.regression


def _inner(scope, receive, send):
    return None


def test_building_the_middleware_never_fetches_the_ban_list(monkeypatch):
    def _no_fetch():
        raise AssertionError("the middleware must not fetch the ban list itself")

    monkeypatch.setattr(anti_abuse, "load_shared_state", _no_fetch)
    guard = AbuseGuardMiddleware(_inner, state=({"203.0.113.1"}, {"203.0.113.2": 9999999999.0}))
    assert guard.permabanned == {"203.0.113.1"}
    assert guard.banned_until == {"203.0.113.2": 9999999999.0}


def test_no_state_means_no_known_bans_and_no_fetch(monkeypatch):
    monkeypatch.setattr(anti_abuse, "load_shared_state", MagicMock(side_effect=AssertionError("no fetch")))
    guard = AbuseGuardMiddleware(_inner)
    assert guard.permabanned == set()
    assert guard.banned_until == {}


def test_the_middleware_keeps_its_own_copy_of_the_state():
    permabanned, banned_until = {"203.0.113.3"}, {}
    guard = AbuseGuardMiddleware(_inner, state=(permabanned, banned_until))
    permabanned.add("203.0.113.4")
    assert guard.permabanned == {"203.0.113.3"}


def test_an_unreachable_backend_gives_an_empty_state_and_the_server_still_starts(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _unreachable(*_a, **_k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse, "_backend_request", _unreachable)
    assert anti_abuse.load_shared_state() == (set(), {})
    guard = AbuseGuardMiddleware(_inner, state=anti_abuse.load_shared_state())
    assert guard.permabanned == set()


def test_the_web_server_loads_the_state_before_uvicorn_starts(monkeypatch):
    import serve_web

    order: list[str] = []
    state = ({"203.0.113.5"}, {})
    app = MagicMock()
    app.add_middleware.side_effect = lambda *_a, **_k: order.append("middleware")
    monkeypatch.setattr(serve_web, "load_shared_state", lambda: order.append("load") or state)
    with (
        patch.object(serve_web.ft, "run", return_value=app),
        patch.object(serve_web.uvicorn, "run", side_effect=lambda *_a, **_k: order.append("uvicorn")),
        patch.object(serve_web.threading, "Thread"),
        patch.object(serve_web.async_logging, "is_running", return_value=False),
    ):
        serve_web.run()

    assert order[0] == "load"
    assert order[-1] == "uvicorn"
    assert "middleware" in order
    app.add_middleware.assert_any_call(AbuseGuardMiddleware, state=state)
