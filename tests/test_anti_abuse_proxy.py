#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:09:25.394922
Revised: 2026/12/16 01:27:35.768673

The abuse guard's client address behind a proxy (`forwarded_client.client_ip`): a direct loopback connection is
exempt, a proxied one counts against the visitor the proxy named, and a forwarding header from a peer that is not a
trusted proxy is ignored. Limits are the small ones of test_anti_abuse.py.
"""

import logging
import time

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import anti_abuse
import forwarded_client
from anti_abuse import AbuseGuardMiddleware

pytestmark = pytest.mark.regression


@pytest.fixture(autouse=True)
def guard_settings(monkeypatch):
    monkeypatch.setattr(anti_abuse, "ENABLED", True)
    monkeypatch.setattr(anti_abuse, "RATE_LIMIT_PER_MINUTE", 20)
    monkeypatch.setattr(anti_abuse, "FLOOD_BAN_PER_MINUTE", 40)
    monkeypatch.setattr(anti_abuse, "BAN_MINUTES", 60)
    monkeypatch.setattr(anti_abuse, "INTERNAL_SECRET", "")


def make_client(client_addr: tuple[str, int]) -> TestClient:
    app = FastAPI()
    app.add_middleware(AbuseGuardMiddleware)

    @app.get("/")
    def home():
        return {"ok": True}

    return TestClient(app, client=client_addr)


@pytest.fixture(autouse=True)
def default_trusted_proxies(monkeypatch):
    """The default list (loopback only), whatever this machine's environment says."""
    monkeypatch.setattr(forwarded_client, "TRUSTED_PROXIES", forwarded_client.parse_trusted_proxies("127.0.0.1,::1"))


def _proxied(client: TestClient, cf_ip: str) -> int:
    return client.get("/", headers={"CF-Connecting-IP": cf_ip}).status_code


def test_a_direct_loopback_request_is_exempt():
    client = make_client(("127.0.0.1", 1111))
    assert all(client.get("/").status_code == 200 for _ in range(45))


def test_a_proxied_request_from_loopback_is_counted_against_the_visitor():
    client = make_client(("127.0.0.1", 1111))
    codes = [_proxied(client, "8.8.8.8") for _ in range(41)]
    assert codes[-1] == 429  # the visitor is not the exempt loopback address, so the flood is counted and banned
    assert _proxied(client, "8.8.8.8") == 429  # banned now
    assert _proxied(client, "9.9.9.9") == 200  # another visitor behind the same proxy is not banned


def test_a_spoofed_header_from_an_untrusted_peer_is_ignored():
    client = make_client(("1.2.3.4", 2222))
    codes = [_proxied(client, "127.0.0.1") for _ in range(41)]
    assert codes[-1] == 429  # counted as 1.2.3.4; claiming loopback gains nothing


def _scope(peer: str | None, headers=()) -> dict:
    """An ASGI http scope; header names are lowercase, as the server gives them."""
    scope: dict = {"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in headers]}
    if peer is not None:
        scope["client"] = (peer, 1)
    return scope


def test_an_untrusted_peer_is_its_own_address_whatever_it_sends():
    scope = _scope("1.2.3.4", [("CF-Connecting-IP", "127.0.0.1"), ("X-Forwarded-For", "127.0.0.1")])
    assert forwarded_client.client_ip(scope) == "1.2.3.4"


def test_a_trusted_peer_names_the_visitor_by_cf_connecting_ip():
    assert forwarded_client.client_ip(_scope("127.0.0.1", [("CF-Connecting-IP", "8.8.8.8")])) == "8.8.8.8"


def test_without_cf_the_right_most_untrusted_forwarded_entry_names_the_visitor(monkeypatch):
    monkeypatch.setattr(
        forwarded_client, "TRUSTED_PROXIES", forwarded_client.parse_trusted_proxies("127.0.0.1,::1,198.51.100.0/24")
    )
    scope = _scope("127.0.0.1", [("X-Forwarded-For", "203.0.113.5, 198.51.100.9")])
    assert forwarded_client.client_ip(scope) == "203.0.113.5"


def test_a_chain_of_trusted_hops_falls_back_to_the_left_most_entry(monkeypatch):
    monkeypatch.setattr(
        forwarded_client, "TRUSTED_PROXIES", forwarded_client.parse_trusted_proxies("127.0.0.1,198.51.100.0/24")
    )
    scope = _scope("127.0.0.1", [("X-Forwarded-For", "198.51.100.9, 198.51.100.8")])
    assert forwarded_client.client_ip(scope) == "198.51.100.9"


def test_an_invalid_cf_header_from_a_trusted_peer_falls_back_to_the_peer():
    assert forwarded_client.client_ip(_scope("127.0.0.1", [("CF-Connecting-IP", "not-an-ip")])) == "127.0.0.1"


def test_an_ipv4_mapped_loopback_peer_is_a_trusted_proxy():
    assert forwarded_client.client_ip(_scope("::ffff:127.0.0.1", [("CF-Connecting-IP", "8.8.8.8")])) == "8.8.8.8"


def test_a_scope_without_a_client_is_unknown():
    assert forwarded_client.client_ip(_scope(None)) == "unknown"


def test_trusted_proxies_take_addresses_and_ranges_and_skip_a_bad_entry(caplog):
    with caplog.at_level(logging.ERROR, logger="anti_abuse"):
        networks = forwarded_client.parse_trusted_proxies(" 127.0.0.1 , bogus,198.51.100.0/24, ")
    assert [str(network) for network in networks] == ["127.0.0.1/32", "198.51.100.0/24"]
    assert "bogus" in caplog.text


def test_a_blank_trusted_proxies_value_trusts_no_proxy():
    assert forwarded_client.parse_trusted_proxies("  ") == ()


def test_a_right_most_forwarded_entry_that_is_not_an_ip_is_one_counted_key_never_the_exempt_peer(caplog):
    forwarded_client.unusable_logged.clear()  # the warning is logged once per run: start this test from a clean state
    scope = _scope("127.0.0.1", [("X-Forwarded-For", "203.0.113.5, 198.51.100.2:443")])
    with caplog.at_level(logging.WARNING, logger="anti_abuse"):
        assert forwarded_client.client_ip(scope) == forwarded_client.UNUSABLE_FORWARDED
        assert forwarded_client.client_ip(_scope("127.0.0.1", [("X-Forwarded-For", "10.9.9.9:1")])) == (
            forwarded_client.UNUSABLE_FORWARDED
        )
    assert forwarded_client.UNUSABLE_FORWARDED not in anti_abuse.EXEMPT_IPS
    assert caplog.text.count("is not an IP") == 1


_UNUSABLE_HEADERS = {"X-Forwarded-For": "203.0.113.5, 198.51.100.2:443"}


def test_a_honeypot_hit_by_a_visitor_with_no_usable_address_does_not_ban_the_others_who_share_the_key():
    client = make_client(("127.0.0.1", 1111))
    assert client.get("/.env", headers=_UNUSABLE_HEADERS).status_code == 404  # the trap still looks like a missing path
    assert client.get("/", headers=_UNUSABLE_HEADERS).status_code == 200  # another such visitor is not 403


def test_the_shared_key_of_visitors_with_no_usable_address_is_throttled_and_never_flood_banned():
    client = make_client(("127.0.0.1", 1111))
    codes = [client.get("/", headers=_UNUSABLE_HEADERS).status_code for _ in range(45)]
    assert codes[:20] == [200] * 20
    assert set(codes[20:]) == {429}  # past the flood limit it is only throttled, never a 403
    assert client.get("/", headers=_UNUSABLE_HEADERS).status_code == 429


def test_a_ban_loaded_for_the_shared_key_is_never_enforced():
    guard = AbuseGuardMiddleware(lambda scope, receive, send: None)
    guard.permabanned.add(forwarded_client.UNUSABLE_FORWARDED)
    guard.banned_until[forwarded_client.UNUSABLE_FORWARDED] = time.time() + 3600
    assert guard._standing_ban(forwarded_client.UNUSABLE_FORWARDED, time.time()) is None
