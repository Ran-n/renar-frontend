#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/23 18:36:07.123176

Endpoint-level tests for ApiClient: HTTP method/URL/body, response parsing,
and ApiError propagation. Complements test_api_client.py which covers the
cache, URL building, and log_api_failure helpers.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

import api_client
from api_client import BLOCKED_PAGE_SIZE, LIST_PAGE_SIZE, WRONG_AUTHENTICATOR_CODE, ApiClient, ApiError
from api_params import (
    BulkEpisodes,
    DiaryQuery,
    EpisodeKey,
    EpisodeWrite,
    MediaQuery,
    PremiumStyle,
    ProfileUpdate,
    Registration,
    ThreadRef,
    TurnstileMode,
    WatchPlaceKey,
)

pytestmark = pytest.mark.regression


# ---------- shared helpers ----------


def make_client(token: str | None = None) -> ApiClient:
    api = ApiClient(base_url="http://test.invalid")
    api.token = token
    return api


# Size reason: over the limits until BACKLOG B63 splits it.
def stub(api: ApiClient, status_code: int = 200, body=None, text: str = "err"):
    """Swap api._client.request with a stub returning a preset response.

    Returns (mock_request, mock_response) so callers can assert call args.
    """
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.text = text
    if body is not None:
        mock_resp.json.return_value = body
    else:
        mock_resp.json.side_effect = ValueError("no body")
    mock_req = MagicMock(return_value=mock_resp)
    api._client.request = mock_req
    return mock_req, mock_resp


# Size reason: over the limits until BACKLOG B63 splits it.
def stub_post(api: ApiClient, status_code: int = 200, body=None, text: str = "err"):
    """`stub` for an upload (import_data)."""
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.text = text
    if body is not None:
        mock_resp.json.return_value = body
    else:
        mock_resp.json.side_effect = ValueError("no body")
    mock_post = MagicMock(return_value=mock_resp)
    api._client.request = mock_post
    return mock_post, mock_resp


# Size reason: over the limits until BACKLOG B63 splits it.
def stub_get(api: ApiClient, status_code: int = 200, body=None, text: str = "err", content: bytes = b"data"):
    """`stub` for a raw download (download_export)."""
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.text = text
    mock_resp.content = content
    if body is not None:
        mock_resp.json.return_value = body
    else:
        mock_resp.json.side_effect = ValueError("no body")
    mock_get = MagicMock(return_value=mock_resp)
    api._client.request = mock_get
    return mock_get, mock_resp


# ---------- _handle internals ----------


class TestHandle:
    def test_200_returns_json(self):
        api = make_client()
        mock_req, mock_resp = stub(api, 200, {"id": 1})
        result = api._request("GET", "/foo")
        assert result == {"id": 1}

    def test_204_returns_none(self):
        api = make_client()
        mock_req, mock_resp = stub(api, 204)
        result = api._request("GET", "/foo")
        assert result is None

    def test_400_with_json_detail_raises_api_error(self):
        api = make_client()
        stub(api, 400, {"detail": "bad input"})
        with pytest.raises(ApiError) as exc_info:
            api._request("GET", "/foo")
        assert exc_info.value.status_code == 400
        assert "bad input" in exc_info.value.detail

    def test_400_with_list_detail_keeps_the_first_problem_and_its_field(self):
        api = make_client()
        stub(api, 422, {"detail": [{"loc": ["body", "username"], "msg": "field required"}, {"msg": "too short"}]})
        with pytest.raises(ApiError) as exc_info:
            api._request("GET", "/foo")
        assert exc_info.value.detail == "username: field required"

    def test_500_with_non_json_body_gives_no_detail(self):
        api = make_client()
        stub(api, 500, body=None, text="Internal Server Error")
        with pytest.raises(ApiError) as exc_info:
            api._request("GET", "/foo")
        assert exc_info.value.status_code == 500
        assert exc_info.value.detail == ""

    def test_headers_include_bearer_token_when_set(self):
        api = make_client(token="tok123")
        mock_req, _ = stub(api, 200, {})
        api._request("GET", "/foo")
        _, kwargs = mock_req.call_args
        assert kwargs["headers"] == {"Authorization": "Bearer tok123"}

    def test_headers_empty_when_no_token(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {})
        api._request("GET", "/foo")
        _, kwargs = mock_req.call_args
        assert kwargs["headers"] == {}


# ---------- cache_invalidate ----------


class TestCacheInvalidate:
    def test_invalidate_drops_cached_key(self):
        api = make_client()
        api.cache_set_changed("k", "v")
        api.cache_invalidate("k")
        assert api.cache_get("k") is None

    def test_invalidate_missing_key_is_noop(self):
        api = make_client()
        api.cache_invalidate("nonexistent")  # must not raise


# ---------- auth ----------


class TestRegister:
    def test_sends_required_fields(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"id": 1})
        api.register(Registration("alice", "a@b.com", "pass"))
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"username": "alice", "email": "a@b.com", "password": "pass", "accepts_terms": False}

    def test_carries_the_terms_consent(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"id": 1})
        api.register(Registration("alice", "a@b.com", "pass", accepts_terms=True))
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["accepts_terms"] is True

    def test_includes_invite_code_when_given(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"id": 1})
        api.register(Registration("alice", "a@b.com", "pass", invite_code="INV1"))
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["invite_code"] == "INV1"

    def test_includes_turnstile_token_when_given(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"id": 1})
        api.register(Registration("alice", "a@b.com", "pass", turnstile_token="cftoken"))
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["turnstile_token"] == "cftoken"

    def test_raises_api_error_on_conflict(self):
        api = make_client()
        stub(api, 409, {"detail": "username taken"})
        with pytest.raises(ApiError) as exc_info:
            api.register(Registration("alice", "a@b.com", "pass"))
        assert exc_info.value.status_code == 409


class TestRegistrationStatus:
    def test_returns_dict(self):
        api = make_client()
        stub(api, 200, {"registration_open": True, "invite_only": False})
        result = api.registration_status()
        assert result["registration_open"] is True

    def test_uses_get(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"registration_open": True})
        api.registration_status()
        assert mock_req.call_args[0][0] == "GET"
        assert "/auth/registration-status" in mock_req.call_args[0][1]


class TestUsernameAvailable:
    def test_asks_by_get_with_the_name_as_a_query(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"available": True, "reason": None, "message": None})
        assert api.username_available("Alice")["available"] is True
        args, kwargs = mock_req.call_args
        assert args[:2] == ("GET", "/auth/username-available")
        assert kwargs["params"] == {"username": "Alice"}

    def test_sends_no_token_when_signed_out(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"available": False, "reason": "taken"})
        api.username_available("alice")
        assert "Authorization" not in (mock_req.call_args.kwargs.get("headers") or {})

    def test_raises_api_error_on_429(self):
        api = make_client()
        stub(api, 429, {"detail": "Too many requests"})
        with pytest.raises(ApiError) as exc_info:
            api.username_available("alice")
        assert exc_info.value.status_code == 429


class TestTurnstileWidgetUrl:
    def test_builds_url_without_standalone(self):
        api = make_client()
        url = api.turnstile_widget_url("sess1", "dark")
        assert "/auth/turnstile-widget/sess1" in url
        assert "theme=dark" in url
        assert "standalone" not in url

    def test_appends_standalone_flag(self):
        api = make_client()
        url = api.turnstile_widget_url("sess1", "light", mode=TurnstileMode.STANDALONE)
        assert "standalone=1" in url


class TestCreateTurnstileSession:
    def test_returns_session_dict(self):
        api = make_client()
        stub(api, 200, {"session_id": "abc", "site_key": "key"})
        result = api.create_turnstile_session()
        assert result["session_id"] == "abc"


class TestTurnstileToken:
    def test_returns_token_when_present(self):
        api = make_client()
        stub(api, 200, {"token": "cftoken"})
        assert api.turnstile_token("sess1") == "cftoken"

    def test_returns_none_when_not_yet_set(self):
        api = make_client()
        stub(api, 200, {"token": None})
        assert api.turnstile_token("sess1") is None


class TestLogin:
    def test_stores_access_token(self):
        api = make_client()
        stub(api, 200, {"access_token": "tok"})
        api.login("alice", "pass")
        assert api.token == "tok"

    def test_sends_form_data(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"access_token": "tok"})
        api.login("alice", "pass")
        _, kwargs = mock_req.call_args
        assert kwargs["data"] == {"username": "alice", "password": "pass"}

    def test_raises_api_error_on_bad_credentials(self):
        api = make_client()
        stub(api, 401, {"detail": "Incorrect username or password"})
        with pytest.raises(ApiError):
            api.login("alice", "wrong")


class TestConfirmEmail:
    def test_returns_status_dict(self):
        api = make_client()
        stub(api, 200, {"status": "confirmed"})
        result = api.confirm_email("alice", "pass", "123456")
        assert result["status"] == "confirmed"

    def test_sends_correct_json(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"status": "confirmed"})
        api.confirm_email("alice", "pass", "123456")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"username": "alice", "password": "pass", "code": "123456"}


class TestChangeUnconfirmedEmail:
    def test_returns_normalized_email(self):
        api = make_client()
        stub(api, 200, {"email": "alice@example.com"})
        result = api.change_unconfirmed_email("alice", "pass", "alice@example.com")
        assert result["email"] == "alice@example.com"

    def test_without_a_code_none_is_sent(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"email": "a@example.com"})
        api.change_unconfirmed_email("alice", "pass", "a@example.com")
        assert mock_req.call_args.kwargs["json"] == {"username": "alice", "password": "pass", "email": "a@example.com"}

    def test_an_authenticator_code_goes_with_the_credentials(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"email": "a@example.com"})
        api.change_unconfirmed_email("alice", "pass", "a@example.com", code="123456")
        assert mock_req.call_args.kwargs["json"]["code"] == "123456"

    def test_a_missing_or_wrong_code_is_the_servers_401(self):
        api = make_client()
        stub(api, 401, {"detail": WRONG_AUTHENTICATOR_CODE})
        with pytest.raises(ApiError) as caught:
            api.change_unconfirmed_email("alice", "pass", "a@example.com")
        assert (caught.value.status_code, caught.value.detail) == (401, WRONG_AUTHENTICATOR_CODE)


class TestResendConfirmation:
    def test_sends_credentials(self):
        api = make_client()
        mock_req, _ = stub(api, 204)
        api.resend_confirmation("alice", "pass")
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["username"] == "alice"


class TestConfirmEmailSession:
    def test_sends_code(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"status": "confirmed"})
        api.confirm_email_session("654321")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"code": "654321"}


class TestResendConfirmationSession:
    def test_posts_to_correct_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.resend_confirmation_session()
        assert mock_req.call_args[0][1] == "/auth/resend-confirmation-session"


class TestChangeUnconfirmedEmailSession:
    def test_sends_email_in_json(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"email": "new@example.com"})
        api.change_unconfirmed_email_session("new@example.com")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"email": "new@example.com"}


class TestLogout:
    def test_clears_token_and_user_id(self):
        api = make_client(token="tok")
        api.user_id = 7
        stub(api, 204)
        api.logout()
        assert api.token is None
        assert api.user_id is None

    def test_calls_on_logout_callback(self):
        api = make_client(token="tok")
        called = []
        api.on_logout = lambda: called.append(True)
        api.logout()
        assert called == [True]


class TestMe:
    def test_returns_profile_and_sets_user_id(self):
        api = make_client(token="tok")
        stub(api, 200, {"id": 42, "username": "alice"})
        result = api.me()
        assert result["id"] == 42
        assert api.user_id == 42


class TestServerInfo:
    def test_returns_info_dict(self):
        api = make_client()
        stub(api, 200, {"version": "1.0.0"})
        result = api.server_info()
        assert result["version"] == "1.0.0"

    def test_uses_root_path(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"version": "1.0.0"})
        api.server_info()
        assert mock_req.call_args[0][1] == "/"


class TestUpdateProfile:
    def test_sends_only_provided_fields(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"username": "bob"})
        api.update_profile(ProfileUpdate(username="bob", language="es"))
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"username": "bob", "language": "es"}

    def test_sends_all_fields_when_all_provided(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.update_profile(
            ProfileUpdate(
                username="bob",
                email="b@c.com",
                language="fr",
                avatar_b64="aaa",
                background_b64="bbb",
                avatar_crop={"x": 0},
                background_crop={"y": 0},
                theme="dark",
                show_original_titles=True,
                home_hero_enabled=False,
                home_on_launch=True,
                home_progress_style="compact",
                episode_label_style="number",
                has_seen_welcome=True,
            )
        )
        _, kwargs = mock_req.call_args
        payload = kwargs["json"]
        assert payload["theme"] == "dark"
        assert payload["show_original_titles"] is True
        assert payload["has_seen_welcome"] is True

    def test_empty_call_sends_empty_payload(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.update_profile(ProfileUpdate())
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {}


class TestChangePassword:
    def test_updates_stored_token(self):
        api = make_client(token="old")
        stub(api, 200, {"access_token": "new"})
        api.change_password("old_pass", "new_pass")
        assert api.token == "new"

    def test_sends_correct_json(self):
        api = make_client(token="old")
        mock_req, _ = stub(api, 200, {"access_token": "new"})
        api.change_password("old_pass", "new_pass")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"current_password": "old_pass", "new_password": "new_pass"}


class TestAccountDeletion:
    def test_request_deletion_sends_delete(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.request_account_deletion()
        assert mock_req.call_args[0][0] == "DELETE"
        assert mock_req.call_args[0][1] == "/auth/me"

    def test_cancel_deletion_returns_dict(self):
        api = make_client(token="tok")
        stub(api, 200, {"status": "active"})
        result = api.cancel_account_deletion()
        assert result["status"] == "active"


# ---------- media ----------


class TestListMedia:
    def test_no_filters_sends_empty_params(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.list_media(MediaQuery())
        _, kwargs = mock_req.call_args
        assert kwargs.get("params", {}) == {}

    def test_all_filters_included(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.list_media(
            MediaQuery(
                media_type="movie",
                status_filter="watching",
                search="blade",
                lang="en",
                favorites_only=True,
                order_by="title",
                limit=10,
                offset=20,
            )
        )
        _, kwargs = mock_req.call_args
        p = kwargs["params"]
        assert p["media_type"] == "movie"
        assert p["favorites_only"] == "true"
        assert p["limit"] == 10
        assert p["offset"] == 20

    def test_offset_zero_omitted(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.list_media(MediaQuery(offset=0))
        _, kwargs = mock_req.call_args
        assert "offset" not in kwargs.get("params", {})

    def test_returns_list(self):
        api = make_client(token="tok")
        stub(api, 200, [{"id": 1}])
        result = api.list_media(MediaQuery())
        assert result == [{"id": 1}]


class TestListMediaPage:
    """The library's paging call: entries plus the size the server allowed."""

    def _page(self, headers: dict, limit: int | None):
        api = make_client(token="tok")
        mock_req, mock_resp = stub(api, 200, [{"id": 1}])
        mock_resp.headers = headers
        return api.list_media_page(MediaQuery(limit=limit, offset=60)), mock_req

    def test_reads_the_allowed_size_from_the_header(self):
        (entries, allowed), mock_req = self._page({"X-Page-Size": "60"}, limit=240)
        assert entries == [{"id": 1}]
        assert allowed == 60
        assert mock_req.call_args.kwargs["params"] == {"limit": 240, "offset": 60}

    def test_an_older_server_without_the_header_allowed_what_was_asked(self):
        (_entries, allowed), _ = self._page({}, limit=240)
        assert allowed == 240

    def test_without_a_limit_or_header_the_server_default_applies(self):
        (_entries, allowed), _ = self._page({}, limit=None)
        assert allowed == 60

    def test_an_unreadable_header_falls_back_to_the_asked_size_and_logs(self, caplog):
        (_entries, allowed), _ = self._page({"X-Page-Size": "lots"}, limit=120)
        assert allowed == 120
        assert "unreadable X-Page-Size" in caplog.text

    def test_an_error_answer_raises_api_error(self):
        api = make_client(token="tok")
        stub(api, 500, {"detail": "boom"})
        with pytest.raises(ApiError):
            api.list_media_page(MediaQuery(limit=60))


class TestListMediaKeys:
    def test_returns_list(self):
        api = make_client(token="tok")
        stub(api, 200, [{"id": 1, "title": "Blade"}])
        assert api.list_media_keys() == [{"id": 1, "title": "Blade"}]


class TestStats:
    def test_returns_dict(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"total": 5})
        assert api.stats() == {"total": 5}
        assert mock_req.call_args.kwargs["params"] is None  # the server counts in UTC days

    def test_sends_the_utc_offset_it_is_given(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"total": 5})
        api.stats(utc_offset=-300)
        assert mock_req.call_args.args[:2] == ("GET", "/stats")
        assert mock_req.call_args.kwargs["params"] == {"utc_offset": -300}


class TestStatsRanking:
    def test_without_metric_sends_no_params(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"items": []})
        api.stats_ranking()
        _, kwargs = mock_req.call_args
        assert kwargs.get("params") is None

    def test_with_metric_sends_param(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"items": []})
        api.stats_ranking("hours_watched")
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"metric": "hours_watched"}


class TestStatsRankingMetrics:
    def test_returns_list(self):
        api = make_client(token="tok")
        stub(api, 200, [{"key": "hours_watched"}])
        assert api.stats_ranking_metrics() == [{"key": "hours_watched"}]


class TestUpcoming:
    def test_no_filters_sends_only_the_page(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.upcoming()
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"limit": 500}

    def test_a_library_longer_than_a_page_is_read_whole(self, monkeypatch):
        api = make_client(token="tok")
        library = [{"item_id": n} for n in range(1100)]
        asked = []

        def answer(_method, _path, params):
            asked.append(params)
            start = params.get("offset", 0)
            return library[start : start + params["limit"]]

        monkeypatch.setattr(api, "_request", answer)
        assert api.upcoming(status_filter="watching") == library
        assert [params.get("offset", 0) for params in asked] == [0, 500, 1000]
        assert all(params["status_filter"] == "watching" for params in asked)

    def test_a_server_that_answers_everything_at_once_is_asked_once(self):
        api = make_client(token="tok")
        library = [{"item_id": n} for n in range(700)]
        mock_req, _ = stub(api, 200, library)
        assert api.upcoming() == library
        mock_req.assert_called_once()

    def test_with_filters_sends_params(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.upcoming(status_filter="watching", media_type="tv")
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"status_filter": "watching", "media_type": "tv", "limit": 500}


class TestUpcomingHistory:
    def test_always_sends_limit(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.upcoming_history()
        _, kwargs = mock_req.call_args
        assert kwargs["params"]["limit"] == 20

    def test_optional_params_included_when_given(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.upcoming_history(status_filter="completed", media_type="movie", before="2026-01-01", limit=5)
        _, kwargs = mock_req.call_args
        p = kwargs["params"]
        assert p["status_filter"] == "completed"
        assert p["before"] == "2026-01-01"
        assert p["limit"] == 5


# ---------- import ----------


class TestImportSources:
    def test_returns_list(self):
        api = make_client(token="tok")
        stub(api, 200, [{"kind": "letterboxd", "label": "Letterboxd"}])
        assert api.import_sources()[0]["kind"] == "letterboxd"


class TestImportData:
    def test_posts_file_and_returns_dict(self):
        api = make_client(token="tok")
        mock_post, _ = stub_post(api, 200, {"imported": 10})
        result = api.import_data(b"file bytes", "export.csv", "letterboxd")
        assert result == {"imported": 10}
        assert mock_post.called

    def test_raises_api_error_on_rejection(self):
        api = make_client(token="tok")
        stub_post(api, 422, {"detail": "format mismatch"})
        with pytest.raises(ApiError) as exc_info:
            api.import_data(b"x", "f.csv", "letterboxd")
        assert exc_info.value.status_code == 422

    def test_omits_data_field_when_no_claimed_kind(self):
        api = make_client(token="tok")
        mock_post, _ = stub_post(api, 200, {"imported": 0})
        api.import_data(b"x", "f.csv")
        _, kwargs = mock_post.call_args
        assert kwargs.get("data") is None


class TestImportStatus:
    def test_returns_status_dict(self):
        api = make_client(token="tok")
        stub(api, 200, {"status": "idle"})
        assert api.import_status()["status"] == "idle"


# ---------- export ----------


class TestRequestExport:
    def test_posts_and_returns_dict(self):
        api = make_client(token="tok")
        stub(api, 200, {"job_id": "abc"})
        result = api.request_export()
        assert result["job_id"] == "abc"


class TestExportStatus:
    def test_returns_status(self):
        api = make_client(token="tok")
        stub(api, 200, {"status": "ready"})
        assert api.export_status()["status"] == "ready"


class TestDownloadExport:
    def test_returns_filename_and_bytes(self):
        api = make_client(token="tok")
        mock_get, mock_resp = stub_get(api, 200, content=b"archive")
        mock_resp.headers = {"content-disposition": 'attachment; filename="renar-export-2026.7z"'}
        filename, data = api.download_export()
        assert filename == "renar-export-2026.7z"
        assert data == b"archive"

    def test_falls_back_to_default_filename_when_no_header(self):
        api = make_client(token="tok")
        mock_get, mock_resp = stub_get(api, 200, content=b"x")
        mock_resp.headers = {}
        filename, _ = api.download_export()
        assert filename == "renar-export.7z"

    def test_raises_api_error_on_4xx(self):
        api = make_client(token="tok")
        mock_get, mock_resp = stub_get(api, 404, body={"detail": "no export"})
        mock_resp.headers = {}
        with pytest.raises(ApiError) as exc_info:
            api.download_export()
        assert exc_info.value.status_code == 404


# ---------- catalog supplementary ----------


class TestCatalogSeason:
    def test_sends_the_language_and_the_season_in_the_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.catalog_season(12345, 2, "de")
        _, path, kwargs = mock_req.call_args.args[0], mock_req.call_args.args[1], mock_req.call_args.kwargs
        assert path == "/catalog/12345/seasons/2"
        assert kwargs["params"] == {"language": "de"}


# ---------- episodes ----------


class TestListEpisodes:
    def test_returns_dict_for_item(self):
        api = make_client(token="tok")
        stub(api, 200, {"seasons": []})
        result = api.list_episodes(7)
        assert result == {"seasons": []}

    def test_uses_item_id_in_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.list_episodes(99)
        assert "/media/99/episodes" in mock_req.call_args[0][1]


class TestSetEpisode:
    def test_sends_watched_and_rating(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"watched": True})
        api.set_episode(EpisodeKey(1, 2, 3), EpisodeWrite(watched=True, rating=8))
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"watched": True, "rating": 8}
        assert "/media/1/episodes/2/3" in mock_req.call_args[0][1]


class TestBulkEpisodes:
    def test_sends_season_episodes_watched(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.bulk_episodes(BulkEpisodes(1, 2, [1, 2, 3]))
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"season": 2, "episodes": [1, 2, 3], "watched": True}


class TestRewatch:
    def test_posts_to_rewatch_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"rewatch_count": 1})
        api.rewatch(5, season=1, episode=2)
        assert mock_req.call_args[0][0] == "POST"
        assert "/media/5/rewatch" in mock_req.call_args[0][1]


class TestUndoRewatch:
    def test_deletes_rewatch(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"rewatch_count": 0})
        api.undo_rewatch(5)
        assert mock_req.call_args[0][0] == "DELETE"


class TestListRewatchEvents:
    def test_no_params_when_no_season_episode(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.list_rewatch_events(5)
        _, kwargs = mock_req.call_args
        assert kwargs.get("params", {}) == {}

    def test_includes_season_and_episode_when_given(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.list_rewatch_events(5, season=1, episode=3)
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"season": 1, "episode": 3}


class TestDeleteRewatchEvent:
    def test_deletes_at_correct_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.delete_rewatch_event(5, 99)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/media/5/rewatch-events/99" in mock_req.call_args[0][1]


class TestRateWatchEvent:
    def test_patches_with_rating(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.rate_watch_event(5, 99, 8)
        assert mock_req.call_args[0][0] == "PATCH"
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"rating": 8}

    def test_clears_rating_with_none(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.rate_watch_event(5, 99, None)
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"rating": None}


class TestTitleRatings:
    def test_uses_catalog_id_when_given(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"average": 8.0})
        api.title_ratings("movie", 42, "Blade Runner")
        _, kwargs = mock_req.call_args
        assert "title_id" in kwargs["params"]
        assert "title" not in kwargs["params"]

    def test_uses_title_when_no_title_id(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"average": 7.0})
        api.title_ratings("movie", None, "Blade Runner")
        _, kwargs = mock_req.call_args
        assert kwargs["params"]["title"] == "Blade Runner"
        assert "title_id" not in kwargs["params"]


class TestTitleRatingsBatch:
    def test_posts_with_title_ids(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"100": {"average": 8.0}})
        result = api.title_ratings_batch("movie", [100, 200])
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"media_type": "movie", "title_ids": [100, 200]}
        assert "100" in result


class TestEpisodeRatings:
    def test_sends_params(self):
        api = make_client()
        mock_req, _ = stub(api, 200, {"average": 7.5})
        api.episode_ratings(12345, 1, 3)
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"title_id": 12345, "season": 1, "episode": 3}


# ---------- social ----------


class TestSearchUsers:
    def test_sends_query(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.search_users("alice")
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"q": "alice"}


class TestGetUser:
    def test_fetches_by_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 3})
        result = api.get_user(3)
        assert "/users/3" in mock_req.call_args[0][1]
        assert result["id"] == 3


class TestFollowUnfollow:
    def test_follow_posts(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.follow(5)
        assert mock_req.call_args[0][0] == "POST"
        assert "/users/5/follow" in mock_req.call_args[0][1]

    def test_unfollow_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.unfollow(5)
        assert mock_req.call_args[0][0] == "DELETE"


class TestBlocks:
    def test_block_user_posts(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        assert api.block_user(5) is None
        assert mock_req.call_args[0][0] == "POST"
        assert mock_req.call_args[0][1].endswith("/users/5/block")

    def test_unblock_user_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        assert api.unblock_user(5) is None
        assert mock_req.call_args[0][0] == "DELETE"
        assert mock_req.call_args[0][1].endswith("/users/5/block")

    def test_blocked_users_lists(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [{"id": 5, "username": "bob"}])
        assert api.blocked_users() == [{"id": 5, "username": "bob"}]
        assert mock_req.call_args[0][0] == "GET"
        assert mock_req.call_args[0][1].endswith("/users/blocked")

    def test_blocked_users_sends_the_page_size_and_offset(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.blocked_users()
        assert mock_req.call_args.kwargs["params"] == {"limit": BLOCKED_PAGE_SIZE}
        api.blocked_users(offset=60)
        assert mock_req.call_args.kwargs["params"] == {"limit": BLOCKED_PAGE_SIZE, "offset": 60}

    def test_block_error_raises_api_error(self):
        api = make_client(token="tok")
        stub(api, 404, {"detail": "User not found"})
        with pytest.raises(ApiError) as err:
            api.block_user(9999)
        assert err.value.status_code == 404
        assert err.value.detail == "User not found"


class TestReports:
    @pytest.mark.parametrize(
        ("method_name", "http_method", "path"),
        [
            ("report_user", "POST", "/users/5/report"),
            ("unreport_user", "DELETE", "/users/5/report"),
            ("report_review", "POST", "/media/reviews/5/report"),
            ("unreport_review", "DELETE", "/media/reviews/5/report"),
        ],
    )
    def test_report_methods_hit_their_paths(self, method_name, http_method, path):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        assert getattr(api, method_name)(5) is None
        assert mock_req.call_args[0][0] == http_method
        assert mock_req.call_args[0][1].endswith(path)


class TestFollowing:
    def test_no_pagination_sends_empty_params(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.following(3)
        _, kwargs = mock_req.call_args
        assert kwargs.get("params", {}) == {}

    def test_pagination_params_included(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.following(3, limit=10, offset=20)
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"limit": 10, "offset": 20}


class TestFollowers:
    def test_no_pagination_sends_empty_params(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.followers(3)
        _, kwargs = mock_req.call_args
        assert kwargs.get("params", {}) == {}

    def test_with_limit_only(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.followers(3, limit=5)
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"limit": 5}


class TestUserMedia:
    def test_fetches_users_media(self):
        api = make_client(token="tok")
        stub(api, 200, [{"id": 1}])
        result = api.user_media(3)
        assert result == [{"id": 1}]


class TestFeed:
    def test_returns_list(self):
        api = make_client(token="tok")
        stub(api, 200, [{"type": "watched"}])
        assert api.feed() == [{"type": "watched"}]


# ---------- premium ----------


class TestPremiumPalette:
    def test_extracts_colors_list(self):
        api = make_client(token="tok")
        stub(api, 200, {"colors": ["#ff0000", "#00ff00"]})
        result = api.premium_palette()
        assert result == ["#ff0000", "#00ff00"]


class TestUpdatePremiumStyle:
    def test_empty_call_sends_empty_payload(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.update_premium_style(PremiumStyle())
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {}

    def test_only_provided_fields_included(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.update_premium_style(PremiumStyle(ring_color="#ff0000", name_color=None))
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"ring_color": "#ff0000", "name_color": None}

    def test_all_fields_when_all_set(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.update_premium_style(
            PremiumStyle(
                ring_color="#f00",
                name_color="#0f0",
                home_season_color="#00f",
                home_series_color="#fff",
                countdown_colors={"urgent": "#f00"},
                status_colors={"watching": "#0f0"},
            )
        )
        _, kwargs = mock_req.call_args
        p = kwargs["json"]
        assert p["ring_color"] == "#f00"
        assert p["countdown_colors"] == {"urgent": "#f00"}
        assert p["status_colors"] == {"watching": "#0f0"}


class TestVerificationRequests:
    def test_request_verification_posts(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"status": "pending"})
        result = api.request_verification()
        assert mock_req.call_args[0][0] == "POST"
        assert result["status"] == "pending"

    def test_withdraw_verification_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.withdraw_verification_request()
        assert mock_req.call_args[0][0] == "DELETE"


# ---------- custom images ----------


class TestCustomPoster:
    def test_catalog_artwork_sends_the_poster_kind(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.catalog_artwork(42, "poster")
        _, kwargs = mock_req.call_args
        assert mock_req.call_args.args[1] == "/catalog/42/artwork"
        assert kwargs["params"] == {"kind": "poster"}

    def test_set_custom_poster_with_b64(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_custom_poster(1, image_b64="aabb")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"image_b64": "aabb"}

    def test_set_custom_poster_with_an_artwork_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_custom_poster(1, artwork_id="abc123")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"artwork_id": "abc123"}

    def test_clear_custom_poster_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.clear_custom_poster(1)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/media/1/poster" in mock_req.call_args[0][1]


class TestCustomBackdrop:
    def test_catalog_artwork_sends_the_backdrop_kind(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.catalog_artwork(42, "backdrop")
        _, kwargs = mock_req.call_args
        assert kwargs["params"] == {"kind": "backdrop"}

    def test_set_custom_backdrop_with_b64(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_custom_backdrop(1, image_b64="aabb")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"image_b64": "aabb"}

    def test_clear_custom_backdrop_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.clear_custom_backdrop(1)
        assert mock_req.call_args[0][0] == "DELETE"


class TestCustomEpisodeStill:
    def test_episode_stills_send_season_and_episode_in_the_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.catalog_episode_stills(12345, 1, 3)
        assert mock_req.call_args.args[1] == "/catalog/12345/seasons/1/episodes/3/stills"

    def test_set_custom_episode_still_with_b64(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_custom_episode_still(EpisodeKey(1, 2, 3), image_b64="aabb")
        assert "/media/1/episodes/2/3/still" in mock_req.call_args[0][1]
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"image_b64": "aabb"}

    def test_clear_custom_episode_still_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.clear_custom_episode_still(1, 2, 3)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/media/1/episodes/2/3/still" in mock_req.call_args[0][1]


# ---------- comments ----------


class TestPagedListsSendTheOffset:
    """Comments, notifications, the feed and another user's library name their
    page size, and their `offset`, which the first page leaves out."""

    @pytest.mark.parametrize(
        ("call", "path", "size"),
        [
            (lambda api, off: api.comments(ThreadRef("movie", 42, "Heat"), offset=off), "/comments", 100),
            (lambda api, off: api.notifications(offset=off), "/notifications", 50),
            (lambda api, off: api.feed(offset=off), "/feed", 50),
            (lambda api, off: api.user_media(3, offset=off), "/users/3/media", 100),
        ],
        ids=["comments", "notifications", "feed", "user_media"],
    )
    def test_offset_is_sent_and_left_out_for_the_first_page(self, call, path, size):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        call(api, 100)
        assert mock_req.call_args.args[1] == path
        assert mock_req.call_args.kwargs["params"]["offset"] == 100
        call(api, 0)
        params = mock_req.call_args.kwargs["params"]
        assert "offset" not in params and params["limit"] == size


class TestComments:
    def test_fetches_with_title_id(self):
        api = make_client()
        mock_req, _ = stub(api, 200, [])
        api.comments(ThreadRef("movie", 42, "Blade Runner"))
        _, kwargs = mock_req.call_args
        assert "title_id" in kwargs["params"]
        assert "title" not in kwargs["params"]

    def test_fetches_with_title_when_no_title_id(self):
        api = make_client()
        mock_req, _ = stub(api, 200, [])
        api.comments(ThreadRef("movie", None, "Blade Runner"))
        _, kwargs = mock_req.call_args
        assert kwargs["params"]["title"] == "Blade Runner"

    def test_includes_season_and_episode(self):
        api = make_client()
        mock_req, _ = stub(api, 200, [])
        api.comments(ThreadRef("tv", 42, "Breaking Bad", season=1, episode=2))
        _, kwargs = mock_req.call_args
        assert kwargs["params"]["season"] == 1
        assert kwargs["params"]["episode"] == 2

    def test_sort_defaults_to_newest_first_and_is_passed_through(self):
        api = make_client()
        mock_req, _ = stub(api, 200, [])
        api.comments(ThreadRef("movie", 42, "Blade Runner"))
        assert mock_req.call_args[1]["params"]["sort"] == "desc"
        api.comments(ThreadRef("movie", 42, "Blade Runner"), sort="asc")
        assert mock_req.call_args[1]["params"]["sort"] == "asc"


class TestPostComment:
    def test_sends_payload_with_title_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 1})
        api.post_comment(ThreadRef("movie", 42, "Blade Runner"), "great film")
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["title_id"] == 42
        assert kwargs["json"]["text"] == "great film"

    def test_uses_title_when_no_title_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 1})
        api.post_comment(ThreadRef("movie", None, "Blade Runner"), "great film")
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["title"] == "Blade Runner"
        assert "title_id" not in kwargs["json"]


class TestCommentActions:
    def test_delete_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.delete_comment(10)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/comments/10" in mock_req.call_args[0][1]

    def test_like_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.like_comment(10)
        assert mock_req.call_args[0][0] == "POST"
        assert "/comments/10/like" in mock_req.call_args[0][1]

    def test_unlike_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.unlike_comment(10)
        assert mock_req.call_args[0][0] == "DELETE"

    def test_dislike_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.dislike_comment(10)
        assert mock_req.call_args[0][0] == "POST"
        assert "/comments/10/dislike" in mock_req.call_args[0][1]

    def test_undislike_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.undislike_comment(10)
        assert mock_req.call_args[0][0] == "DELETE"

    def test_report_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.report_comment(10)
        assert "/comments/10/report" in mock_req.call_args[0][1]

    def test_unreport_comment(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.unreport_comment(10)
        assert mock_req.call_args[0][0] == "DELETE"


# ---------- lists ----------


def _serve_lists(api: ApiClient, total: int) -> MagicMock:
    """Stubs the HTTP client as a server holding `total` lists: each GET answers the `limit` lists from `offset`."""

    def request(method, path, **kwargs):
        params = kwargs.get("params") or {}
        start = params.get("offset", 0)
        resp = MagicMock(status_code=200, text="err")
        resp.json.return_value = [{"id": n} for n in range(total)][start : start + params["limit"]]
        return resp

    mock_req = MagicMock(side_effect=request)
    api._client.request = mock_req
    return mock_req


class TestLists:
    def test_lists_returns_list(self):
        api = make_client(token="tok")
        stub(api, 200, [{"id": 1, "name": "Watchlist"}])
        assert api.lists() == [{"id": 1, "name": "Watchlist"}]

    def test_lists_sends_the_page_size_and_leaves_the_offset_out_of_the_first_page(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.lists()
        assert mock_req.call_args.args[1] == "/lists"
        assert mock_req.call_args.kwargs["params"] == {"limit": LIST_PAGE_SIZE}
        api.lists(limit=20, offset=40)
        assert mock_req.call_args.kwargs["params"] == {"limit": 20, "offset": 40}

    def test_all_lists_asks_each_page_from_where_the_last_ended(self):
        api = make_client(token="tok")
        total = 2 * LIST_PAGE_SIZE + 5
        mock_req = _serve_lists(api, total)
        assert [entry["id"] for entry in api.all_lists()] == list(range(total))
        offsets = [call.kwargs["params"].get("offset", 0) for call in mock_req.call_args_list]
        assert offsets == [0, LIST_PAGE_SIZE, 2 * LIST_PAGE_SIZE]

    def test_all_lists_asks_one_more_page_when_the_count_is_a_whole_number_of_pages(self):
        api = make_client(token="tok")
        mock_req = _serve_lists(api, LIST_PAGE_SIZE)
        assert len(api.all_lists()) == LIST_PAGE_SIZE
        offsets = [call.kwargs["params"].get("offset", 0) for call in mock_req.call_args_list]
        assert offsets == [0, LIST_PAGE_SIZE]

    def test_all_lists_with_no_lists_asks_once(self):
        api = make_client(token="tok")
        mock_req = _serve_lists(api, 0)
        assert api.all_lists() == []
        assert mock_req.call_count == 1

    def test_create_list_sends_name(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 2, "name": "Favorites"})
        result = api.create_list("Favorites")
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"name": "Favorites"}
        assert result["name"] == "Favorites"

    def test_get_list_fetches_by_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 3, "name": "Horror"})
        api.get_list(3)
        assert "/lists/3" in mock_req.call_args[0][1]

    def test_rename_list_patches_name(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 3, "name": "Thriller"})
        api.rename_list(3, "Thriller")
        assert mock_req.call_args[0][0] == "PATCH"
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"name": "Thriller"}

    def test_delete_list_sends_delete(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.delete_list(3)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/lists/3" in mock_req.call_args[0][1]

    def test_add_list_item_with_title_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 10})
        api.add_list_item(3, "movie", 42, "Blade Runner")
        _, kwargs = mock_req.call_args
        assert kwargs["json"]["title_id"] == 42
        assert kwargs["json"]["media_type"] == "movie"

    def test_add_list_item_without_title_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 10})
        api.add_list_item(3, "movie", None, "Blade Runner")
        _, kwargs = mock_req.call_args
        assert "title_id" not in kwargs["json"]
        assert kwargs["json"]["title"] == "Blade Runner"

    def test_remove_list_item_deletes(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.remove_list_item(3, 10)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/lists/3/items/10" in mock_req.call_args[0][1]

    def test_reorder_list_items_sends_item_ids(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.reorder_list_items(3, [5, 3, 1])
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"item_ids": [5, 3, 1]}


# ---------- reviews ----------


class TestReviews:
    def test_fetches_with_title_id(self):
        api = make_client()
        mock_req, _ = stub(api, 200, [])
        api.reviews("movie", 42, "Blade Runner")
        _, kwargs = mock_req.call_args
        assert "title_id" in kwargs["params"]

    def test_fetches_with_title_when_no_title_id(self):
        api = make_client()
        mock_req, _ = stub(api, 200, [])
        api.reviews("movie", None, "Blade Runner")
        _, kwargs = mock_req.call_args
        assert kwargs["params"]["title"] == "Blade Runner"

    def test_create_review_sends_text_and_rating(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 1})
        api.create_review(ThreadRef("movie", 42, "Blade Runner"), "Amazing", 10)
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"text": "Amazing", "rating": 10}

    def test_update_review_patches_text_and_rating(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 1})
        api.update_review(1, "Edited", 9)
        assert mock_req.call_args[0][0] == "PATCH"
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"text": "Edited", "rating": 9}

    def test_delete_review_sends_delete(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.delete_review(1)
        assert mock_req.call_args[0][0] == "DELETE"

    def test_review_reactions_hit_their_endpoints(self):
        """like/unlike/dislike/undislike map to POST/DELETE on
        /media/reviews/{id}/like and /dislike."""
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        for call, method, path in (
            (api.like_review, "POST", "/media/reviews/7/like"),
            (api.unlike_review, "DELETE", "/media/reviews/7/like"),
            (api.dislike_review, "POST", "/media/reviews/7/dislike"),
            (api.undislike_review, "DELETE", "/media/reviews/7/dislike"),
        ):
            call(7)
            args = mock_req.call_args[0]
            assert args[0] == method
            assert args[1].endswith(path)


# ---------- notifications ----------


class TestNotifications:
    def test_fetches_all_by_default(self):
        api = make_client(token="tok")
        stub(api, 200, [])
        api.notifications()

    def test_unread_count_extracts_count(self):
        api = make_client(token="tok")
        stub(api, 200, {"count": 3})
        assert api.unread_count() == 3

    def test_mark_read_posts_to_correct_path(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.mark_notification_read(7)
        assert "/notifications/7/read" in mock_req.call_args[0][1]

    def test_mark_all_read(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.mark_all_notifications_read()
        assert "/notifications/read_all" in mock_req.call_args[0][1]

    def test_delete_notification(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.delete_notification(7)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/notifications/7" in mock_req.call_args[0][1]

    def test_delete_all_notifications(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.delete_all_notifications()
        assert mock_req.call_args[0][0] == "DELETE"
        assert mock_req.call_args[0][1] == "/notifications"


# ---------- media CRUD ----------


class TestMediaCrud:
    def test_create_media_posts_payload(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 1})
        result = api.create_media({"title": "Blade Runner", "media_type": "movie"})
        assert mock_req.call_args[0][0] == "POST"
        assert result["id"] == 1

    def test_get_media_fetches_by_id(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 5})
        result = api.get_media(5)
        assert "/media/5" in mock_req.call_args[0][1]
        assert result["id"] == 5

    def test_update_media_patches_payload(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"id": 5})
        api.update_media(5, {"status": "completed"})
        assert mock_req.call_args[0][0] == "PATCH"
        _, kwargs = mock_req.call_args
        assert kwargs["json"] == {"status": "completed"}

    def test_delete_media_sends_delete(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        api.delete_media(5)
        assert mock_req.call_args[0][0] == "DELETE"
        assert "/media/5" in mock_req.call_args[0][1]


# ---------- diary ----------


class TestDiary:
    def test_defaults_send_only_paging(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        assert api.diary(DiaryQuery()) == []
        args, kwargs = mock_req.call_args
        assert args[0] == "GET"
        assert args[1].endswith("/diary")
        assert kwargs["params"] == {"page": 1, "page_size": 50}

    def test_filters_use_the_backend_parameter_names(self):
        """kind/since/until go out as type/from/to, dates as ISO days."""
        from datetime import date

        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.diary(
            DiaryQuery(page=3, page_size=20, kind="film", since=date(2026, 5, 1), until=date(2026, 5, 31), lang="gl")
        )
        assert mock_req.call_args[1]["params"] == {
            "page": 3,
            "page_size": 20,
            "type": "film",
            "from": "2026-05-01",
            "to": "2026-05-31",
            "lang": "gl",
        }

    @pytest.mark.parametrize("offset", [-180, 0, 120])
    def test_utc_offset_is_sent_when_given_even_at_zero(self, offset):
        """0 is a real offset (UTC), not "unset": it still goes out."""
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.diary(DiaryQuery(utc_offset=offset))
        assert mock_req.call_args[1]["params"] == {"page": 1, "page_size": 50, "utc_offset": offset}

    def test_end_of_range_offset_goes_out_under_its_own_name(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.diary(DiaryQuery(utc_offset=120, utc_offset_to=60))
        assert mock_req.call_args[1]["params"] == {"page": 1, "page_size": 50, "utc_offset": 120, "utc_offset_to": 60}


# ---------- season ratings ----------


class TestSeasonRatings:
    def test_set_season_rating_puts_the_grade(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"season": 2, "rating": 88})
        assert api.set_season_rating(5, 2, 88) == {"season": 2, "rating": 88}
        args, kwargs = mock_req.call_args
        assert args[0] == "PUT"
        assert args[1].endswith("/media/5/seasons/2/rating")
        assert kwargs["json"] == {"rating": 88}

    def test_clear_season_rating_sends_delete(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 204)
        assert api.clear_season_rating(5, 2) is None
        args, _kwargs = mock_req.call_args
        assert args[0] == "DELETE"
        assert args[1].endswith("/media/5/seasons/2/rating")


class TestShowEpisodeRatings:
    def test_one_request_for_the_whole_show(self):
        api = make_client(token="tok")
        rows = [{"season": 1, "episode": 1, "average": 80, "count": 2}]
        mock_req, _ = stub(api, 200, rows)
        assert api.show_episode_ratings(202) == rows
        args, kwargs = mock_req.call_args
        assert args[0] == "GET"
        assert args[1].endswith("/media/episode-ratings/show")
        assert kwargs["params"] == {"title_id": 202}


class TestWroteRecently:
    def test_fresh_client_has_not_written(self):
        assert make_client("t").wrote_recently() is False

    def test_read_does_not_count(self):
        api = make_client("t")
        stub(api, body={})
        api._request("GET", "/media")
        assert api.wrote_recently() is False

    def test_true_right_after_a_write(self):
        api = make_client("t")
        stub(api, body={})
        api._request("PATCH", "/media/1", json={})
        assert api.wrote_recently() is True

    def test_true_while_the_write_is_in_flight(self):
        api = make_client("t")
        seen = []
        mock_req, mock_resp = stub(api, body={})

        def request(*args, **kwargs):
            seen.append(api.wrote_recently())
            return mock_resp

        mock_req.side_effect = request
        api._request("POST", "/media", json={})
        assert seen == [True]

    def test_failed_write_still_counts(self):
        # the server may have applied (and announced) it before the error
        api = make_client("t")
        stub(api, status_code=500)
        with pytest.raises(ApiError):
            api._request("DELETE", "/media/1")
        assert api.wrote_recently() is True

    def test_false_once_the_window_has_passed(self):
        api = make_client("t")
        stub(api, body={})
        api._request("PATCH", "/media/1", json={})
        api._last_write_done -= api_client._OWN_ECHO_WINDOW_S + 0.1
        assert api.wrote_recently() is False


class TestWatchDates:
    """Item 52: PATCH /media/{id}/watch-date and /rewatch-events/{id}/date."""

    MOMENT = datetime(2015, 3, 2, 22, 15, tzinfo=timezone(timedelta(minutes=-300)))

    def test_dates_an_episode_s_first_watch(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"rewatch_count": 0})
        assert api.set_watch_date(5, self.MOMENT, season=1, episode=2) == {"rewatch_count": 0}
        assert mock_req.call_args.args[:2] == ("PATCH", "/media/5/watch-date")
        assert mock_req.call_args.kwargs["json"] == {
            "watched_at": "2015-03-02T22:15:00-05:00",
            "utc_offset_minutes": -300,
            "season": 1,
            "episode": 2,
        }

    def test_dates_a_film_without_season_or_episode(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_watch_date(5, self.MOMENT)
        assert mock_req.call_args.kwargs["json"] == {
            "watched_at": "2015-03-02T22:15:00-05:00",
            "utc_offset_minutes": -300,
        }

    def test_dates_one_watch_through(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_watch_event_date(5, 99, self.MOMENT)
        assert mock_req.call_args.args[:2] == ("PATCH", "/media/5/rewatch-events/99/date")
        assert mock_req.call_args.kwargs["json"] == {
            "watched_at": "2015-03-02T22:15:00-05:00",
            "utc_offset_minutes": -300,
        }

    @pytest.mark.parametrize("call", ["set_watch_date", "set_watch_event_date"])
    def test_a_new_date_drops_home_and_stats(self, call):
        api = make_client(token="tok")
        for key in ("home", "stats", "other"):
            api.cache_set_changed(key, [1])
        stub(api, 200, {})
        args = (5, self.MOMENT) if call == "set_watch_date" else (5, 99, self.MOMENT)
        getattr(api, call)(*args)
        assert (api.cache_get("home"), api.cache_get("stats"), api.cache_get("other")) == (None, None, [1])

    def test_a_refusal_keeps_the_caches(self):
        api = make_client(token="tok")
        api.cache_set_changed("home", [1])
        stub(api, 422, {"detail": "watched_at is before 1900"})
        with pytest.raises(ApiError) as info:
            api.set_watch_date(5, self.MOMENT)
        assert info.value.status_code == 422
        assert api.cache_get("home") == [1]

    def test_a_moment_without_a_zone_is_refused_before_sending(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        with pytest.raises(ValueError, match="time zone"):
            api.set_watch_date(5, datetime(2015, 3, 2, 22, 15))
        mock_req.assert_not_called()


class TestWatchPlaces:
    """Item 53: GET /streaming/providers, PUT /media/{id}/watch-place and /rewatch-events/{id}/place."""

    def test_lists_the_streaming_services(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [{"id": 8, "name": "Netflix", "logo_url": None}])
        answer = api.streaming_providers()
        assert answer.services == [{"id": 8, "name": "Netflix", "logo_url": None}] and answer.complete
        assert mock_req.call_args.args[:2] == ("GET", "/streaming/providers")
        assert mock_req.call_args.kwargs.get("params") is None

    def test_a_list_from_the_stored_copy_is_marked_not_complete(self):
        api = make_client(token="tok")
        _mock_req, resp = stub(api, 200, [{"id": 8, "name": "Netflix", "logo_url": None}])
        resp.headers = {"X-Catalog-Partial": "1"}
        assert api.streaming_providers().complete is False

    def test_names_the_device_s_countries(self):
        api = make_client(token="tok")
        api.countries = ("ES", "US")
        mock_req, _ = stub(api, 200, [])
        api.streaming_providers()
        assert mock_req.call_args.kwargs["params"] == {"country": ["ES", "US"]}

    def test_sets_an_episode_s_service(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {"rewatch_count": 0})
        api.set_watch_place(5, WatchPlaceKey("tv", 8), season=1, episode=2)
        assert mock_req.call_args.args[:2] == ("PUT", "/media/5/watch-place")
        assert mock_req.call_args.kwargs["json"] == {"screen": "tv", "provider_id": 8, "season": 1, "episode": 2}

    def test_sets_a_film_s_place_without_season_or_episode(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_watch_place(5, WatchPlaceKey("cinema"))
        assert mock_req.call_args.kwargs["json"] == {"screen": "cinema", "provider_id": None}

    def test_clears_one_watch_through_s_place(self):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, {})
        api.set_watch_event_place(5, 99, WatchPlaceKey())
        assert mock_req.call_args.args[:2] == ("PUT", "/media/5/rewatch-events/99/place")
        assert mock_req.call_args.kwargs["json"] == {"screen": None, "provider_id": None}

    def test_a_refusal_is_an_api_error(self):
        api = make_client(token="tok")
        stub(api, 422, {"detail": "Unknown streaming service"})
        with pytest.raises(ApiError) as info:
            api.set_watch_place(5, WatchPlaceKey(None, 8))
        assert info.value.status_code == 422


class TestLangOnMediaAndDiary:
    """Every UI locale's code is one the backend's pattern accepts (en, gl, pt, es, eo) on both lang-taking GETs."""

    @pytest.mark.parametrize("code", ["en", "gl", "pt", "es", "eo"])
    def test_each_locale_is_sent_as_its_own_code(self, code):
        api = make_client(token="tok")
        mock_req, _ = stub(api, 200, [])
        api.list_media(MediaQuery(lang=code))
        assert mock_req.call_args.kwargs["params"]["lang"] == code
        api.diary(DiaryQuery(lang=code))
        assert mock_req.call_args.kwargs["params"]["lang"] == code
