#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 14:42:04.817960
Revised: 2026/12/20 17:57:08.936903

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
from datetime import datetime, timedelta, timezone

import pytest

from api_client import ApiError
from api_params import DiaryQuery, EpisodeKey, MediaQuery, Registration, WatchPlaceKey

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
                Registration(
                    username=username,
                    email=f"{uuid.uuid4().hex}@example.com",
                    password=TEST_PASSWORD,
                    accepts_terms=True,
                )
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
        assert logged_in_client.list_media(MediaQuery()) == []

    def test_create_then_list_then_get_media(self, logged_in_client):
        created = logged_in_client.create_media({
            "media_type": "film",
            "title": "Integration Test Film",
            "status": "want_to_watch",
        })
        assert created["id"] is not None
        assert created["title"] == "Integration Test Film"

        listed = logged_in_client.list_media(MediaQuery())
        assert any(item["id"] == created["id"] for item in listed)

        fetched = logged_in_client.get_media(created["id"])
        assert fetched["title"] == "Integration Test Film"

    def test_create_duplicate_title_raises_409(self, live_backend_fake_catalog):
        # a title id must be one the catalog gave (an unknown one is a 404), so this runs on the fake catalog
        from api_client import ApiClient

        client = ApiClient(base_url=live_backend_fake_catalog)
        try:
            register_and_login(client, live_backend_fake_catalog)
            film = client.catalog_search("Pride", "film")[0]
            payload = {"media_type": "film", "title": film["title"], "title_id": film["title_id"]}
            client.create_media({**payload, "status": "want_to_watch"})
            with pytest.raises(ApiError) as exc_info:
                client.create_media({**payload, "status": "want_to_watch"})
            assert exc_info.value.status_code == 409
        finally:
            client.logout()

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

    def test_get_media_by_title_returns_none_when_absent(self, logged_in_client):
        assert logged_in_client.get_media_by_title(999999999) is None


class TestLibraryPageCap:
    def test_a_free_account_asking_for_240_pages_through_its_whole_library(self, logged_in_client):
        """The server caps a free account at 60 per page and says so in
        X-Page-Size; paging by that size still yields every entry once."""
        titles = {f"Cap Film {i:03d}" for i in range(65)}
        for title in sorted(titles):
            logged_in_client.create_media({"media_type": "film", "title": title, "status": "want_to_watch"})

        seen, offset, sizes = [], 0, []
        while True:
            entries, allowed = logged_in_client.list_media_page(MediaQuery(limit=240, offset=offset))
            seen += [e["title"] for e in entries]
            sizes.append((len(entries), allowed))
            offset += len(entries)
            if len(entries) < allowed:
                break

        assert sizes == [(60, 60), (5, 60)]
        assert sorted(seen) == sorted(titles)


class TestCommentPages:
    def test_all_120_comments_of_a_thread_can_be_paged_to(self, logged_in_client):
        """The thread holds 100 top-level comments a page; the app asks for
        the next from where the last ended until a page is short."""
        from api_client import COMMENT_PAGE_SIZE  # tests/conftest.py puts the app on sys.path
        from api_params import ThreadRef

        thread = ThreadRef("film", None, f"Paging Film {uuid.uuid4().hex[:8]}")
        for i in range(120):
            logged_in_client.post_comment(thread, f"comment {i:03d}")

        seen, offset = [], 0
        while True:
            page = logged_in_client.comments(thread, offset=offset)
            seen += [cm["text"] for cm in page]
            offset += len(page)
            if len(page) < COMMENT_PAGE_SIZE:
                break

        assert sorted(seen) == [f"comment {i:03d}" for i in range(120)]


class TestStats:
    def test_stats_reflect_library_contents(self, logged_in_client):
        before = logged_in_client.stats()
        logged_in_client.create_media({"media_type": "film", "title": "Stats Film", "status": "completed"})
        after = logged_in_client.stats()
        assert after["total_items"] == before["total_items"] + 1


class TestWatchClock:
    """Item 51: the app's X-UTC-Offset reaches the watch the server stores."""

    def _show(self, client) -> int:
        show = client.create_media({
            "media_type": "tv_show",
            "title": f"Clock {uuid.uuid4().hex[:8]}",
            "status": "watching",
            "total_episodes": 10,
        })
        return show["id"]

    def test_the_app_s_offset_is_stored_with_a_watch(self, logged_in_client, monkeypatch):
        monkeypatch.setattr("api_client.local_utc_offset_minutes", lambda: 120)
        logged_in_client.sends_clock = True
        item_id = self._show(logged_in_client)
        logged_in_client.set_episode(EpisodeKey(item_id, 1, 1))
        assert logged_in_client.list_episodes(item_id)["watched"][0]["utc_offset_minutes"] == 120
        assert logged_in_client.diary()[0]["utc_offset_minutes"] == 120

    def test_a_client_without_a_clock_stores_none(self, logged_in_client):
        """The web app sends no clock: the watch keeps no offset, as before item 59."""
        item_id = self._show(logged_in_client)
        logged_in_client.set_episode(EpisodeKey(item_id, 1, 1))
        assert logged_in_client.list_episodes(item_id)["watched"][0]["utc_offset_minutes"] is None

    def test_stats_accept_the_device_s_offset(self, logged_in_client):
        item_id = self._show(logged_in_client)
        logged_in_client.set_episode(EpisodeKey(item_id, 1, 1))
        for offset in (-720, 0, 345, 840):
            assert logged_in_client.stats(utc_offset=offset)["episodes_last_7_days"] == 1

    def test_a_film_dated_to_2015_is_listed_there_in_the_diary(self, logged_in_client):
        """Item 52: set_watch_date and set_watch_event_date reach the server's diary."""
        film = logged_in_client.create_media({
            "media_type": "film",
            "title": f"Dated {uuid.uuid4().hex[:8]}",
            "status": "completed",
        })
        moment = datetime(2015, 6, 1, 21, 30, tzinfo=timezone(timedelta(hours=2)))
        logged_in_client.set_watch_date(film["id"], moment)
        row = next(e for e in logged_in_client.diary(DiaryQuery(kind="film")) if e["item_id"] == film["id"])
        assert (datetime.fromisoformat(row["watched_at"]), row["utc_offset_minutes"]) == (moment, 120)

        event = logged_in_client.list_rewatch_events(film["id"])[0]
        logged_in_client.set_watch_event_date(film["id"], event["id"], moment.replace(year=2016))
        newest = logged_in_client.list_rewatch_events(film["id"])[0]
        assert datetime.fromisoformat(newest["watched_at"]) == moment.replace(year=2016)


class TestWatchPlace:
    """Item 53: a place set through ApiClient comes back, is copied to the next episode marked, and clears."""

    def test_the_next_episode_marked_keeps_the_place(self, logged_in_client):
        client = logged_in_client
        show = client.create_media({
            "media_type": "tv_show",
            "title": f"Place {uuid.uuid4().hex[:8]}",
            "status": "watching",
        })
        client.set_episode(EpisodeKey(show["id"], 1, 1))
        client.set_watch_place(show["id"], WatchPlaceKey("tv"), 1, 1)
        client.set_episode(EpisodeKey(show["id"], 1, 2))
        watched = {w["episode"]: w["screen"] for w in client.list_episodes(show["id"])["watched"]}
        assert watched == {1: "tv", 2: "tv"}

        client.set_watch_place(show["id"], WatchPlaceKey(), 1, 2)
        watched = {w["episode"]: w["screen"] for w in client.list_episodes(show["id"])["watched"]}
        assert watched == {1: "tv", 2: None}

    def test_a_film_s_place_and_one_watch_through_s(self, logged_in_client):
        client = logged_in_client
        film = client.create_media({
            "media_type": "film",
            "title": f"Place {uuid.uuid4().hex[:8]}",
            "status": "completed",
        })
        client.set_watch_place(film["id"], WatchPlaceKey("cinema"))
        event = client.list_rewatch_events(film["id"])[0]
        assert event["screen"] == "cinema"
        client.set_watch_event_place(film["id"], event["id"], WatchPlaceKey("phone"))
        assert client.list_rewatch_events(film["id"])[0]["screen"] == "phone"
