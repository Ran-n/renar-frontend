#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 14:42:04.817960
Revised: 2026/11/23 16:29:24.475616

ApiClient exercised against a real, running renar-backend (see
tests/integration/conftest.py) instead of a mocked transport — catches
contract drift (a renamed field, a changed status code, an added required
param) that unit tests mocking httpx can't, since both sides here are the
real request/response shapes.

TMDB-backed endpoints (search/trending/details) aren't covered: the test
backend runs with no TMDB_API_KEY, so those would just exercise the
"upstream unreachable" path, not real behaviour.
"""

import uuid

import pytest

from api_client import ApiError

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = pytest.mark.integration


class TestAuth:
    def test_register_then_login_returns_token(self, api_client, live_backend):
        username = register_and_login(api_client, live_backend)
        assert api_client.token is not None
        me = api_client.me()
        assert me["username"] == username
        assert me["email_confirmed"] is True

    def test_login_with_wrong_password_raises(self, api_client, live_backend):
        username = register_and_login(api_client, live_backend)
        api_client.logout()
        with pytest.raises(ApiError) as exc_info:
            api_client.login(username, "definitely-wrong")
        assert exc_info.value.status_code == 401

    def test_register_duplicate_username_raises(self, api_client, live_backend):
        username = register_and_login(api_client, live_backend)
        with pytest.raises(ApiError) as exc_info:
            api_client.register(
                username=username,
                email=f"{uuid.uuid4().hex}@example.com",
                password=TEST_PASSWORD,
                accepts_terms=True,
            )
        assert exc_info.value.status_code in (400, 409)

    def test_me_without_login_raises_401(self, api_client):
        with pytest.raises(ApiError) as exc_info:
            api_client.me()
        assert exc_info.value.status_code == 401

    def test_logout_clears_token_and_cache(self, logged_in_client):
        logged_in_client.cache_set_changed("some_key", [1, 2, 3])
        logged_in_client.logout()
        assert logged_in_client.token is None
        assert logged_in_client.cache_get("some_key") is None


class TestMedia:
    def test_new_account_has_empty_library(self, logged_in_client):
        assert logged_in_client.list_media() == []

    def test_create_then_list_then_get_media(self, logged_in_client):
        created = logged_in_client.create_media({
            "media_type": "film",
            "title": "Integration Test Film",
            "status": "want_to_watch",
        })
        assert created["id"] is not None
        assert created["title"] == "Integration Test Film"

        listed = logged_in_client.list_media()
        assert any(item["id"] == created["id"] for item in listed)

        fetched = logged_in_client.get_media(created["id"])
        assert fetched["title"] == "Integration Test Film"

    def test_create_duplicate_title_raises_409(self, logged_in_client):
        payload = {"media_type": "film", "title": "Duplicate Film", "tmdb_id": 424242, "status": "want_to_watch"}
        logged_in_client.create_media(payload)
        with pytest.raises(ApiError) as exc_info:
            logged_in_client.create_media(payload)
        assert exc_info.value.status_code == 409

    def test_update_media_changes_status(self, logged_in_client):
        created = logged_in_client.create_media({
            "media_type": "film",
            "title": "Status Change Film",
            "status": "want_to_watch",
        })
        updated = logged_in_client.update_media(created["id"], {"status": "completed"})
        assert updated["status"] == "completed"

    def test_delete_media_removes_it(self, logged_in_client):
        created = logged_in_client.create_media({
            "media_type": "film",
            "title": "Delete Me Film",
            "status": "want_to_watch",
        })
        logged_in_client.delete_media(created["id"])
        with pytest.raises(ApiError) as exc_info:
            logged_in_client.get_media(created["id"])
        assert exc_info.value.status_code == 404

    def test_get_media_by_tmdb_returns_none_when_absent(self, logged_in_client):
        assert logged_in_client.get_media_by_tmdb("film", 999999999) is None


class TestStats:
    def test_stats_reflect_library_contents(self, logged_in_client):
        before = logged_in_client.stats()
        logged_in_client.create_media({"media_type": "film", "title": "Stats Film", "status": "completed"})
        after = logged_in_client.stats()
        assert after["total_items"] == before["total_items"] + 1
