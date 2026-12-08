#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 09:00:00.000000
Revised: 2026/12/09 09:00:00.000000

API requests follow redirects, and every hop is checked: a built copy refuses
a redirect to a plain-http address before it is sent (a POST body and a token
must not travel in the clear), while a source checkout may use http.
"""

from unittest.mock import patch

import httpx
import pytest

from renar_frontend import api_client
from renar_frontend.api_client import ApiClient, InsecureRedirectError


def _client_with(handler):
    client = ApiClient(base_url="https://api.renar.app", sends_clock=False)._new_client()
    client._transport = httpx.MockTransport(handler)
    return client


def _redirecting_to(location):
    sent = []

    def handler(request):
        sent.append(request)
        if request.url.host == "api.renar.app":
            return httpx.Response(307, headers={"Location": location})
        return httpx.Response(200, json={"ok": True})

    return handler, sent


@pytest.mark.parametrize("channel", ["apk", "windows", "web", "unknown"])
def test_a_built_copy_refuses_a_redirect_to_plain_http_before_sending_it(channel):
    handler, sent = _redirecting_to("http://mirror.example.org/api/profile")
    client = _client_with(handler)
    with patch.object(api_client, "build_channel", return_value=channel), pytest.raises(InsecureRedirectError):
        client.post("/auth/profile", json={"password": "hunter2"})
    assert all(request.url.scheme == "https" for request in sent)


def test_the_refusal_does_not_name_the_address(caplog):
    handler, _sent = _redirecting_to("http://mirror.example.org/api/profile?token=abc")
    client = _client_with(handler)
    with patch.object(api_client, "build_channel", return_value="windows"), pytest.raises(InsecureRedirectError) as err:
        client.post("/auth/profile", json={})
    assert "mirror.example.org" not in str(err.value) and "token=abc" not in str(err.value)


def test_a_source_checkout_may_follow_a_redirect_to_plain_http():
    handler, sent = _redirecting_to("http://192.168.0.50:8000/api/profile")
    client = _client_with(handler)
    with patch.object(api_client, "build_channel", return_value="source"):
        response = client.get("/auth/profile")
    assert response.status_code == 200
    assert sent[-1].url.scheme == "http"


def test_a_built_copy_follows_a_redirect_to_https():
    handler, _sent = _redirecting_to("https://api2.renar.app/api/profile")
    client = _client_with(handler)
    with patch.object(api_client, "build_channel", return_value="windows"):
        assert client.get("/auth/profile").status_code == 200


def test_the_redirect_refusal_is_not_retried_as_a_transport_error():
    assert not issubclass(InsecureRedirectError, httpx.TransportError)
