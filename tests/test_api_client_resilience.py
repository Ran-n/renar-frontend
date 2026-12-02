#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 22:29:48.035603

ApiClient's failure handling, with the HTTP layer faked by httpx.MockTransport:
a non-JSON error body never becomes the message, the result cache is bounded,
a repointed connection pool closes only after its last request, idempotent
GETs are retried on transport errors (writes are not), and attachment file
names are read from Content-Disposition the way RFC 6266 says.
"""

import logging

import httpx
import pytest

import api_client
from api_client import ApiClient, ApiError, _attachment_filename


def client_with(handler) -> ApiClient:
    api = ApiClient(base_url="http://test.invalid")
    api._client.close()
    api._client = httpx.Client(base_url="http://test.invalid", transport=httpx.MockTransport(handler))
    return api


def reply(status: int, *, text: str | None = None, json_body=None, headers=None) -> httpx.Response:
    if json_body is not None:
        return httpx.Response(status, json=json_body, headers=headers)
    return httpx.Response(status, text=text or "", headers=headers)


# ---------- error answers ----------


def test_html_error_page_gives_no_message_to_the_ui():
    api = client_with(lambda request: reply(502, text="<html><body>Bad Gateway</body></html>"))
    with pytest.raises(ApiError) as caught:
        api.stats()
    assert caught.value.status_code == 502
    assert caught.value.detail == ""


def test_json_detail_is_the_message():
    api = client_with(lambda request: reply(400, json_body={"detail": "Bad request here"}))
    with pytest.raises(ApiError) as caught:
        api.stats()
    assert caught.value.detail == "Bad request here"


def test_validation_list_detail_is_joined_into_one_message():
    body = {"detail": [{"msg": "field required"}, {"msg": "value is not a valid email"}]}
    api = client_with(lambda request: reply(422, json_body=body))
    with pytest.raises(ApiError) as caught:
        api.stats()
    assert caught.value.detail == "field required; value is not a valid email"


def test_raw_body_is_logged_truncated(caplog):
    api = client_with(lambda request: reply(500, text="x" * 1000))
    with caplog.at_level(logging.DEBUG, logger="api_client"), pytest.raises(ApiError):
        api.stats()
    warnings = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert any("carries no JSON detail" in message and "HTTP 500" in message for message in warnings)
    # the body can echo what the user typed: it never reaches WARNING
    assert not any("xxxx" in message for message in warnings)
    body = next(
        r.getMessage() for r in caplog.records if r.levelno == logging.DEBUG and "error answer body" in r.getMessage()
    )
    assert "x" * 200 in body
    assert "x" * 201 not in body


def test_a_json_body_without_detail_is_not_shown_either():
    api = client_with(lambda request: reply(500, json_body={"error": "internal"}))
    with pytest.raises(ApiError) as caught:
        api.stats()
    assert caught.value.detail == ""


# ---------- attachment file names ----------


def test_plain_filename_parameter():
    assert _attachment_filename('attachment; filename="renar-export-2026.7z"') == "renar-export-2026.7z"


def test_encoded_filename_star_is_decoded():
    header = "attachment; filename*=UTF-8''export%20%C3%A9.7z"
    assert _attachment_filename(header) == "export é.7z"


def test_encoded_filename_star_wins_over_plain_filename():
    header = "attachment; filename=\"plain.7z\"; filename*=UTF-8''fancy%20name.7z"
    assert _attachment_filename(header) == "fancy name.7z"


def test_a_server_path_is_reduced_to_its_base_name():
    assert _attachment_filename('attachment; filename="../../etc/x.7z"') == "x.7z"


def test_missing_filename_falls_back_to_the_default():
    assert _attachment_filename("attachment") == "renar-export.7z"
    assert _attachment_filename("") == "renar-export.7z"


def test_download_export_uses_the_header_name():
    header = "attachment; filename*=UTF-8''export%20%C3%A9.7z"
    api = client_with(lambda request: reply(200, text="archive", headers={"content-disposition": header}))
    name, content = api.download_export()
    assert name == "export é.7z"
    assert content == b"archive"


# ---------- bounded result cache ----------


def test_result_cache_keeps_only_the_most_recent_entries():
    api = ApiClient(base_url="http://test.invalid")
    for n in range(api_client._RESULT_CACHE_SIZE + 8):
        api.cache_set_changed(f"search:{n}", n)
    assert len(api._result_cache) == api_client._RESULT_CACHE_SIZE
    assert api.cache_get("search:0") is None
    assert api.cache_get(f"search:{api_client._RESULT_CACHE_SIZE + 7}") == api_client._RESULT_CACHE_SIZE + 7


def test_reading_an_entry_keeps_it_from_being_evicted():
    api = ApiClient(base_url="http://test.invalid")
    for n in range(api_client._RESULT_CACHE_SIZE):
        api.cache_set_changed(f"k{n}", n)
    api.cache_get("k0")  # now the most recently used
    api.cache_set_changed("new", "x")
    assert api.cache_get("k0") == 0
    assert api.cache_get("k1") is None


# ---------- repointing the pool ----------


def test_set_base_url_closes_an_idle_pool_at_once():
    api = ApiClient(base_url="http://test.invalid")
    old = api._client
    api.set_base_url("http://other.invalid/")
    assert old.is_closed
    assert api.base_url == "http://other.invalid"
    assert api._client is not old


def test_set_base_url_waits_for_a_request_in_flight_on_the_old_pool():
    api = ApiClient(base_url="http://test.invalid")
    old = api._client
    with api._lease() as leased:
        assert leased is old
        api.set_base_url("http://other.invalid")
        assert not old.is_closed  # still carrying the request in flight
        assert api._client is not old  # new requests already use the new pool
    assert old.is_closed


def test_requests_after_a_repoint_go_to_the_new_address():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return reply(200, json_body={})

    api = client_with(handler)
    api._new_client = lambda: httpx.Client(base_url=api.base_url, transport=httpx.MockTransport(handler))
    api.set_base_url("http://new.invalid")
    api.stats()
    assert seen == ["new.invalid"]


# ---------- retry of idempotent GETs ----------


@pytest.fixture
def no_wait(monkeypatch):
    monkeypatch.setattr(api_client, "_GET_RETRY_DELAYS_S", (0.0, 0.0))
    monkeypatch.setattr(api_client.time, "sleep", lambda seconds: None)


def test_get_is_sent_again_after_a_transport_error(no_wait):
    calls = []

    def handler(request):
        calls.append(request.method)
        if len(calls) == 1:
            raise httpx.ConnectError("connection reset")
        return reply(200, json_body={"ok": True})

    api = client_with(handler)
    assert api.stats() == {"ok": True}
    assert calls == ["GET", "GET"]


def test_get_gives_up_after_its_retries(no_wait):
    calls = []

    def handler(request):
        calls.append(request.method)
        raise httpx.ConnectError("refused")

    api = client_with(handler)
    with pytest.raises(httpx.ConnectError):
        api.stats()
    assert len(calls) == 1 + len(api_client._GET_RETRY_DELAYS_S)


def test_a_write_is_never_sent_twice(no_wait):
    calls = []

    def handler(request):
        calls.append(request.method)
        raise httpx.ConnectError("refused")

    api = client_with(handler)
    with pytest.raises(httpx.ConnectError):
        api.create_list("Favourites")
    assert calls == ["POST"]


def test_each_retry_is_logged(no_wait, caplog):
    calls = []

    def handler(request):
        calls.append(request.method)
        if len(calls) < 2:
            raise httpx.ReadTimeout("slow")
        return reply(200, json_body={})

    api = client_with(handler)
    with caplog.at_level(logging.INFO, logger="api_client"):
        api.stats()
    assert any("failed in transport" in record.getMessage() for record in caplog.records)
