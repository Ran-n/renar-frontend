#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:01:47.841369
Revised: 2026/12/14 18:22:04.238679

AbuseGuardMiddleware for the frontend's web server: a scaled-down mirror of
renar-backend's guard (honeypots + flood/soft-limit throttling), plus
sharing permabans and strikes with the backend's persisted state over
/svc/bans and /svc/strikes (preloaded at startup, then re-pulled on a long
interval — see _sync_once/_sync_loop).
"""

import asyncio
import time
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import anti_abuse
from anti_abuse import AbuseGuardMiddleware

pytestmark = pytest.mark.regression


def make_client(client_addr: tuple[str, int] = ("1.2.3.4", 12345)) -> TestClient:
    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware)

    @app.get("/")
    def home():
        return {"ok": True}

    return TestClient(app, client=client_addr)


@pytest.fixture(autouse=True)
def guard_settings(monkeypatch):
    """Small limits so tests don't need thousands of requests."""
    monkeypatch.setattr(anti_abuse, "ENABLED", True)
    monkeypatch.setattr(anti_abuse, "RATE_LIMIT_PER_MINUTE", 20)
    monkeypatch.setattr(anti_abuse, "FLOOD_BAN_PER_MINUTE", 40)
    monkeypatch.setattr(anti_abuse, "BAN_MINUTES", 60)
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "")


def test_normal_traffic_passes():
    client = make_client()
    assert all(client.get("/").status_code == 200 for _ in range(15))


def test_soft_rate_limit_throttles_without_ban():
    client = make_client()
    codes = [client.get("/").status_code for _ in range(25)]
    assert codes[:20] == [200] * 20
    assert set(codes[20:]) == {429}


def _post_recorder(calls: list):
    """Records the POST calls to the backend; the preload GET gets an empty ban list."""

    def record(*a, **kw):
        if a[0] == "POST":
            calls.append((a, kw))
            return None
        return _FakeBansResponse([], {})

    return record


def test_flood_gets_banned():
    client = make_client()
    codes = [client.get("/").status_code for _ in range(41)]
    assert codes[-1] == 429
    # banned now: same IP refused even on a fresh request
    assert client.get("/").status_code == 429


def test_flood_strike_reported_to_backend_when_secret_set(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "BACKEND_URL", "https://backend.test")
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"permanent": False, "banned_until": 9999999999.0}

    def _post(*a, **kw):
        if a[0] == "GET":
            return _FakeBansResponse([], {})
        calls.append((a, kw))
        return FakeResponse()

    monkeypatch.setattr(anti_abuse, "_backend_request", _post)
    client = make_client()
    for _ in range(41):
        client.get("/")
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[1] == "https://backend.test/svc/strikes"
    assert kwargs["json"]["ip"] == "1.2.3.4"
    assert client.get("/").status_code == 429  # still banned, per the returned banned_until


def test_flood_strike_permanent_promotes_to_permaban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"permanent": True, "banned_until": None}

    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: FakeResponse())
    client = make_client()
    for _ in range(41):
        client.get("/")
    assert client.get("/").status_code == 403  # permaban, not just a temp ban


def test_flood_strike_backend_unreachable_falls_back_to_local_ban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse, "_backend_request", _raise)
    client = make_client()
    codes = [client.get("/").status_code for _ in range(41)]
    assert codes[-1] == 429
    assert client.get("/").status_code == 429  # still banned locally


def test_exempt_ip_never_limited():
    client = make_client(client_addr=("127.0.0.1", 123))
    assert all(client.get("/").status_code == 200 for _ in range(100))


def test_honeypot_instant_permanent_ban():
    client = make_client()
    r = client.get("/.env")
    assert r.status_code == 404  # trap looks like any other missing path
    assert client.get("/").status_code == 403


def test_honeypot_prefix_instant_ban():
    client = make_client()
    assert client.get("/wp-admin/setup-config.php").status_code == 404
    assert client.get("/").status_code == 403


def test_honeypot_ban_without_secret_stays_local_only(monkeypatch):
    calls = []
    monkeypatch.setattr(anti_abuse, "_backend_request", _post_recorder(calls))
    client = make_client()
    client.get("/.env")
    assert calls == []  # no secret configured: nothing to share with the backend


def test_honeypot_ban_reported_to_backend_when_secret_set(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "BACKEND_URL", "https://backend.test")
    calls = []
    monkeypatch.setattr(anti_abuse, "_backend_request", _post_recorder(calls))
    client = make_client()
    client.get("/.env")
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[1] == "https://backend.test/svc/bans"
    assert kwargs["json"]["ip"] == "1.2.3.4"
    assert "/.env" in kwargs["json"]["reason"]
    assert kwargs["headers"]["X-Internal-Secret"] == "shh"


def test_backend_unreachable_does_not_break_local_ban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse, "_backend_request", _raise)
    client = make_client()
    client.get("/.env")
    assert client.get("/").status_code == 403  # still banned locally


def test_preloads_shared_bans_on_startup(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"ips": ["9.9.9.9"], "temp_bans": {}}

    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: FakeResponse())

    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware, state=anti_abuse.load_shared_state())

    @app.get("/")
    def home():
        return {"ok": True}

    client = TestClient(app, client=("9.9.9.9", 1))
    assert client.get("/").status_code == 403


def test_preloads_active_temp_bans_on_startup(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"ips": [], "temp_bans": {"8.8.8.8": 9999999999.0}}

    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: FakeResponse())

    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware, state=anti_abuse.load_shared_state())

    @app.get("/")
    def home():
        return {"ok": True}

    client = TestClient(app, client=("8.8.8.8", 1))
    assert client.get("/").status_code == 429  # still under its preloaded temp ban


def test_preload_failure_starts_with_empty_ban_list(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse, "_backend_request", _raise)
    client = make_client()
    assert client.get("/").status_code == 200


class _FakeBansResponse:
    def __init__(self, ips, temp_bans):
        self._body = {"ips": ips, "temp_bans": temp_bans}

    def raise_for_status(self):
        pass

    def json(self):
        return self._body


def test_periodic_sync_picks_up_a_backend_only_permaban(monkeypatch):
    """A ban recorded only on the backend (e.g. its own honeypot/admin
    bait) *after* this process already started is picked up on the next
    periodic sync, without a restart here."""
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: _FakeBansResponse([], {}))
    middleware = AbuseGuardMiddleware(app=lambda *a, **kw: None)
    assert "203.0.113.30" not in middleware.permabanned  # not banned yet as of startup

    # the backend bans it sometime after this process's startup preload
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: _FakeBansResponse(["203.0.113.30"], {}))
    asyncio.run(middleware._sync_once())

    assert "203.0.113.30" in middleware.permabanned


def test_periodic_sync_never_shortens_a_known_temp_ban(monkeypatch):
    """A stale periodic snapshot must only ever extend a temp ban this
    process already knows about, never shorten it."""
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: _FakeBansResponse([], {}))
    middleware = AbuseGuardMiddleware(app=lambda *a, **kw: None)
    middleware.banned_until["203.0.113.31"] = 9999999999.0  # fresher, longer, known locally

    stale = {"203.0.113.31": 100.0}  # backend's snapshot is older/shorter
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: _FakeBansResponse([], stale))
    asyncio.run(middleware._sync_once())

    assert middleware.banned_until["203.0.113.31"] == 9999999999.0


def test_periodic_sync_extends_an_unknown_temp_ban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: _FakeBansResponse([], {}))
    middleware = AbuseGuardMiddleware(app=lambda *a, **kw: None)

    fresh = {"203.0.113.32": 9999999999.0}
    monkeypatch.setattr(anti_abuse, "_backend_request", lambda *a, **kw: _FakeBansResponse([], fresh))
    asyncio.run(middleware._sync_once())

    assert middleware.banned_until["203.0.113.32"] == 9999999999.0


def test_periodic_sync_failure_leaves_existing_state_untouched(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse, "_backend_request", _raise)

    middleware = AbuseGuardMiddleware(app=lambda *a, **kw: None)
    middleware.permabanned = {"203.0.113.33"}
    asyncio.run(middleware._sync_once())

    assert middleware.permabanned == {"203.0.113.33"}


# ---------- web renderer ----------


def test_the_web_app_never_uses_the_renderer_that_locks_up():
    import serve_web

    with (
        patch.object(serve_web.ft, "run", return_value=MagicMock()) as run,
        patch.object(serve_web.uvicorn, "run"),
        patch.object(serve_web.threading, "Thread"),
    ):
        serve_web.run()
    assert run.call_args.kwargs["web_renderer"] is ft.WebRenderer.CANVAS_KIT


# ---------- CrossOriginIsolationMiddleware ----------


def test_cross_origin_isolation_middleware_sets_coop_and_coep_headers():
    from serve_web import CrossOriginIsolationMiddleware

    app = FastAPI()
    app.add_middleware(CrossOriginIsolationMiddleware)

    @app.get("/")
    def home():
        return {"ok": True}

    client = TestClient(app)
    r = client.get("/")
    assert r.headers["cross-origin-opener-policy"] == "same-origin"
    assert r.headers["cross-origin-embedder-policy"] == "credentialless"


def test_cross_origin_isolation_middleware_does_not_block_any_response():
    from serve_web import CrossOriginIsolationMiddleware

    app = FastAPI()
    app.add_middleware(CrossOriginIsolationMiddleware)

    @app.get("/resource")
    def resource():
        return {"data": "hello"}

    client = TestClient(app)
    r = client.get("/resource")
    assert r.status_code == 200
    assert r.json() == {"data": "hello"}


def test_one_flood_reports_one_strike_however_many_requests_arrive(monkeypatch):
    # every request that arrived while the first one's strike was being
    # reported used to report another: one flood became a permanent ban
    strikes = []

    def slow_report(ip, reason):
        strikes.append(ip)
        time.sleep(0.2)
        return {"permanent": False, "banned_until": time.time() + 60}

    monkeypatch.setattr(anti_abuse, "_report_strike", slow_report)

    async def flood():
        guard = AbuseGuardMiddleware(MagicMock())
        for _ in range(40):
            await guard._refusal("9.9.9.9", "/")
        return await asyncio.gather(*(guard._refusal("9.9.9.9", "/") for _ in range(10)))

    answers = asyncio.run(flood())
    assert strikes == ["9.9.9.9"]
    assert {a.status_code for a in answers} == {429}


def test_idle_visitors_and_ended_bans_are_forgotten():
    guard = AbuseGuardMiddleware(MagicMock())
    guard.hits["203.0.113.1"].append(1000.0)
    guard.hits["203.0.113.2"].append(1055.0)
    guard.banned_until = {"203.0.113.3": 1050.0, "203.0.113.4": 2000.0}
    guard._forget_idle(1061.0)
    assert set(guard.hits) == {"203.0.113.2"}
    assert guard.banned_until == {"203.0.113.4": 2000.0}


def test_a_permaban_the_backend_refuses_is_logged(monkeypatch, caplog):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "wrong")
    request = anti_abuse.httpx.Request("POST", "http://backend/svc/bans")
    monkeypatch.setattr(
        anti_abuse, "_backend_request", lambda *a, **kw: anti_abuse.httpx.Response(403, request=request)
    )
    anti_abuse._report_permaban("203.0.113.5", "honeypot")
    assert "could not report permaban for 203.0.113.5" in caplog.text


@pytest.mark.parametrize("ip", ["unknown", "", "1.2.3.4.5", "example.com"])
def test_a_client_address_that_is_not_an_ip_is_never_sent_to_the_backend(monkeypatch, caplog, ip):
    """The backend refuses a non-IP address with a 422: an unknown client stays
    banned here only, and the reason is logged at INFO (not swallowed)."""
    import logging

    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    calls = []
    monkeypatch.setattr(anti_abuse, "_backend_request", _post_recorder(calls))
    with caplog.at_level(logging.INFO, logger=anti_abuse.__name__):
        anti_abuse._report_permaban(ip, "honeypot")
        assert anti_abuse._report_strike(ip, "flood") is None
    assert calls == []
    assert "not shared with backend: the client address is not an IP" in caplog.text


@pytest.mark.parametrize("ip", ["203.0.113.9", "2001:db8::1"])
def test_a_valid_ip_address_is_still_shared(monkeypatch, ip):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    calls = []
    monkeypatch.setattr(anti_abuse, "_backend_request", _post_recorder(calls))
    anti_abuse._report_permaban(ip, "honeypot")
    assert len(calls) == 1 and calls[0][1]["json"]["ip"] == ip


@pytest.mark.parametrize("value", [None, "", "   "])
def test_an_unset_or_blank_guard_switch_is_on(monkeypatch, value):
    name = "RENAR_TEST_GUARD_SWITCH"
    if value is None:
        monkeypatch.delenv(name, raising=False)
    else:
        monkeypatch.setenv(name, value)
    assert anti_abuse._env_switch_on(name) is True


@pytest.mark.parametrize(
    ("value", "on"), [("1", True), ("yes", True), ("off", False), ("0", False), ("No", False), ("false", False)]
)
def test_a_set_guard_switch_is_off_only_for_a_false_word(monkeypatch, value, on):
    monkeypatch.setenv("RENAR_TEST_GUARD_SWITCH", value)
    assert anti_abuse._env_switch_on("RENAR_TEST_GUARD_SWITCH") is on


@pytest.mark.parametrize("value", ["ture", "enabled", "disabled"])
def test_a_guard_switch_typo_keeps_it_on_with_a_warning(monkeypatch, caplog, value):
    monkeypatch.setenv("RENAR_TEST_GUARD_SWITCH", value)
    with caplog.at_level("WARNING", logger="anti_abuse"):
        assert anti_abuse._env_switch_on("RENAR_TEST_GUARD_SWITCH") is True
    assert "keeping it on" in caplog.text
