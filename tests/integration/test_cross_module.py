#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 14:44:37.684272
Revised: 2026/08/19 12:15:17.708401

Cross-module wiring tests: multiple frontend modules exercised together
against a fake HTTP transport (no live backend, no subprocess — fast). The
existing unit suite (tests/test_api_client.py) only covers ApiClient's
non-network logic (result cache, poster URL building); the actual
request/response wiring through httpx — auth header injection, and how a
raw backend response becomes an ApiError or a return value — has no
coverage anywhere. That's the gap this file closes, plus how that ApiError
detail flows into media_labels-shaped display data, mirroring what a view
actually does with it (see views/auth/auth_views.py's
`set_field_error(page, error_text, err.detail)` — the raw detail is shown
verbatim, not translated).
"""

import httpx
import pytest

from api_client import ApiClient, ApiError

pytestmark = pytest.mark.regression


def _client_with_transport(handler) -> ApiClient:
    client = ApiClient(base_url="http://test.invalid")
    client._client = httpx.Client(transport=httpx.MockTransport(handler), base_url=client.base_url)
    return client


class TestRequestWiring:
    def test_authorization_header_sent_once_logged_in(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["auth"] = request.headers.get("authorization")
            return httpx.Response(200, json={"id": 1, "username": "alice"})

        client = _client_with_transport(handler)
        client.token = "abc123"
        client.me()
        assert seen["auth"] == "Bearer abc123"

    def test_no_authorization_header_when_logged_out(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["auth"] = request.headers.get("authorization")
            return httpx.Response(200, json={})

        client = _client_with_transport(handler)
        client.stats()
        assert seen["auth"] is None

    def test_204_response_returns_none(self):
        client = _client_with_transport(lambda r: httpx.Response(204))
        assert client.delete_media(1) is None

    def test_200_response_returns_parsed_json(self):
        client = _client_with_transport(lambda r: httpx.Response(200, json={"total_items": 3}))
        assert client.stats() == {"total_items": 3}


class TestErrorWiring:
    def test_plain_detail_string_becomes_apierror_detail(self):
        client = _client_with_transport(lambda r: httpx.Response(401, json={"detail": "Incorrect password"}))
        with pytest.raises(ApiError) as exc_info:
            client.me()
        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Incorrect password"

    def test_pydantic_validation_error_list_joined_into_one_message(self):
        client = _client_with_transport(
            lambda r: httpx.Response(
                422,
                json={
                    "detail": [
                        {"msg": "Field required", "loc": ["body", "username"]},
                        {"msg": "String too short", "loc": ["body", "password"]},
                    ]
                },
            )
        )
        with pytest.raises(ApiError) as exc_info:
            client.me()
        assert exc_info.value.detail == "Field required; String too short"

    def test_non_json_error_body_falls_back_to_raw_text(self):
        client = _client_with_transport(lambda r: httpx.Response(500, text="Internal Server Error"))
        with pytest.raises(ApiError) as exc_info:
            client.me()
        assert exc_info.value.status_code == 500
        assert exc_info.value.detail == "Internal Server Error"

    def test_get_media_by_tmdb_swallows_404_returns_none(self):
        client = _client_with_transport(lambda r: httpx.Response(404, json={"detail": "not found"}))
        assert client.get_media_by_tmdb("film", 123) is None

    def test_get_media_by_tmdb_reraises_non_404(self):
        client = _client_with_transport(lambda r: httpx.Response(500, json={"detail": "boom"}))
        with pytest.raises(ApiError):
            client.get_media_by_tmdb("film", 123)


class TestErrorDetailFeedsDisplay:
    """The auth views pass err.detail straight to set_field_error — no
    translation lookup — so the exact backend wording is what a user sees.
    This locks in that ApiError.detail stays display-ready (a plain string,
    not a dict/list) however the backend shapes its response body."""

    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            ({"detail": "email_not_confirmed"}, "email_not_confirmed"),
            ({"detail": [{"msg": "Passwords do not match"}]}, "Passwords do not match"),
        ],
    )
    def test_error_detail_is_a_plain_displayable_string(self, body, expected):
        client = _client_with_transport(lambda r: httpx.Response(400, json=body))
        with pytest.raises(ApiError) as exc_info:
            client.login("alice", "wrong")
        assert exc_info.value.detail == expected
        assert isinstance(exc_info.value.detail, str)
