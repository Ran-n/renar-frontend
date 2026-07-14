#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:01:47.841369
Revised: 2026/07/12 17:22:33.509187

AbuseGuardMiddleware for the frontend's web server: a scaled-down mirror of
xoutaim-backend's guard (honeypots + flood/soft-limit throttling), plus the
push/preload of permabans and strikes to/from the backend's persisted state
over /svc/bans and /svc/strikes.
"""

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import anti_abuse
from anti_abuse import AbuseGuardMiddleware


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


def test_flood_gets_banned():
    client = make_client()
    codes = [client.get("/").status_code for _ in range(41)]
    assert codes[-1] == 429
    # banned now: same IP refused even on a fresh request
    assert client.get("/").status_code == 429


def test_flood_strike_reported_to_backend_when_secret_set(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "BACKEND_URL", "http://backend.test")
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"permanent": False, "banned_until": 9999999999.0}

    def _post(*a, **kw):
        calls.append((a, kw))
        return FakeResponse()

    monkeypatch.setattr(anti_abuse.httpx, "post", _post)
    client = make_client()
    for _ in range(41):
        client.get("/")
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[0] == "http://backend.test/svc/strikes"
    assert kwargs["json"]["ip"] == "1.2.3.4"
    assert client.get("/").status_code == 429  # still banned, per the returned banned_until


def test_flood_strike_permanent_promotes_to_permaban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"permanent": True, "banned_until": None}

    monkeypatch.setattr(anti_abuse.httpx, "post", lambda *a, **kw: FakeResponse())
    client = make_client()
    for _ in range(41):
        client.get("/")
    assert client.get("/").status_code == 403  # permaban, not just a temp ban


def test_flood_strike_backend_unreachable_falls_back_to_local_ban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse.httpx, "post", _raise)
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
    monkeypatch.setattr(anti_abuse.httpx, "post", lambda *a, **kw: calls.append((a, kw)))
    client = make_client()
    client.get("/.env")
    assert calls == []  # no secret configured: nothing to share with the backend


def test_honeypot_ban_reported_to_backend_when_secret_set(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")
    monkeypatch.setattr(anti_abuse, "BACKEND_URL", "http://backend.test")
    calls = []
    monkeypatch.setattr(anti_abuse.httpx, "post", lambda *a, **kw: calls.append((a, kw)))
    client = make_client()
    client.get("/.env")
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[0] == "http://backend.test/svc/bans"
    assert kwargs["json"]["ip"] == "1.2.3.4"
    assert "/.env" in kwargs["json"]["reason"]
    assert kwargs["headers"]["X-Internal-Secret"] == "shh"


def test_backend_unreachable_does_not_break_local_ban(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse.httpx, "post", _raise)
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
    monkeypatch.setattr(anti_abuse.httpx, "get", lambda *a, **kw: FakeResponse())

    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware)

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
    monkeypatch.setattr(anti_abuse.httpx, "get", lambda *a, **kw: FakeResponse())

    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware)

    @app.get("/")
    def home():
        return {"ok": True}

    client = TestClient(app, client=("8.8.8.8", 1))
    assert client.get("/").status_code == 429  # still under its preloaded temp ban


def test_preload_failure_starts_with_empty_ban_list(monkeypatch):
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "shh")

    def _raise(*a, **kw):
        raise anti_abuse.httpx.ConnectError("refused")

    monkeypatch.setattr(anti_abuse.httpx, "get", _raise)
    client = make_client()
    assert client.get("/").status_code == 200
