#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:07:52.624156
Revised: 2026/12/14 00:16:36.367056

Tests for ApiClient's non-network logic: the per-view result cache with
change detection, poster/image URL building, and TMDB URL resizing. No
backend needed.
"""

import logging
from concurrent.futures import Future
from unittest.mock import MagicMock

import httpx
import pytest

from api_client import ApiClient, ApiError, StaleSessionError, log_api_failure, log_unread_failures

pytestmark = pytest.mark.regression


def make_client() -> ApiClient:
    return ApiClient(base_url="http://test.invalid")


# ---------- result cache ----------


def test_cache_set_changed_true_on_first_store():
    api = make_client()
    assert api.cache_set_changed("k", [1, 2]) is True
    assert api.cache_get("k") == [1, 2]


def test_cache_set_changed_false_on_identical_value():
    api = make_client()
    api.cache_set_changed("k", [{"id": 1}])
    assert api.cache_set_changed("k", [{"id": 1}]) is False


def test_cache_set_changed_true_on_different_value():
    api = make_client()
    api.cache_set_changed("k", [{"id": 1}])
    assert api.cache_set_changed("k", [{"id": 1, "rating": 9}]) is True
    assert api.cache_get("k") == [{"id": 1, "rating": 9}]


def test_cache_get_returns_none_when_missing():
    assert make_client().cache_get("nope") is None


def test_logout_clears_result_cache():
    api = make_client()
    api.cache_set_changed("k", "v")
    api.logout()
    assert api.cache_get("k") is None


def test_set_base_url_recreates_client_and_clears_result_cache():
    api = make_client()
    old_client = api._client
    api.cache_set_changed("view", [1])
    api.set_base_url("http://other.invalid/")
    assert api.base_url == "http://other.invalid"
    assert api._client is not old_client
    assert api.cache_get("view") is None


# ---------- poster/image URL building ----------


def test_poster_src_prefixes_a_catalog_picture_path():
    api = make_client()
    assert api.poster_src("/images/titles/7/poster?size=w342") == "http://test.invalid/images/titles/7/poster?size=w342"


def test_poster_src_sets_the_size_of_a_title_poster_or_backdrop():
    api = make_client()
    assert api.poster_src("/images/titles/7/poster?size=w342", size="w154") == (
        "http://test.invalid/images/titles/7/poster?size=w154"
    )
    assert api.poster_src("/images/titles/7/backdrop?size=w780", size="w300") == (
        "http://test.invalid/images/titles/7/backdrop?size=w300"
    )


def test_poster_src_keeps_the_size_of_a_person_or_still_picture():
    api = make_client()
    assert api.poster_src("/images/people/9?size=w185", size="w92") == "http://test.invalid/images/people/9?size=w185"
    assert api.poster_src("/images/titles/7/seasons/1/episodes/2/still?size=w300", size="w92") == (
        "http://test.invalid/images/titles/7/seasons/1/episodes/2/still?size=w300"
    )


def test_poster_src_leaves_other_absolute_urls_alone():
    api = make_client()
    assert api.poster_src("https://cdn.example.test/x.jpg", size="w92") == "https://cdn.example.test/x.jpg"


def test_poster_src_none_for_no_url():
    assert make_client().poster_src(None) is None


def test_image_src_prefixes_relative_backend_paths():
    api = make_client()
    assert api.image_src("/images/abc123") == "http://test.invalid/images/abc123"


def test_image_src_none_for_no_path():
    assert make_client().image_src(None) is None


# ---------- log_api_failure ----------


def test_log_api_failure_skips_traceback_for_transport_errors(caplog):
    try:
        raise httpx.ConnectError("connection refused")
    except Exception:
        with caplog.at_level(logging.WARNING):
            log_api_failure(logging.getLogger("test"), "could not reach backend")
    assert len(caplog.records) == 1
    assert caplog.records[0].exc_info is None
    assert "could not reach backend" in caplog.records[0].message


def test_log_api_failure_keeps_traceback_for_unexpected_errors(caplog):
    try:
        raise ValueError("boom")
    except Exception:
        with caplog.at_level(logging.WARNING):
            log_api_failure(logging.getLogger("test"), "unexpected failure")
    assert len(caplog.records) == 1
    assert caplog.records[0].exc_info is not None


def test_log_api_failure_formats_args_before_the_exception():
    try:
        raise httpx.ConnectError("refused")
    except Exception:
        logger = logging.getLogger("test")
        messages = []
        logger.warning = lambda msg, *a: messages.append(msg % a)
        log_api_failure(logger, "could not report permaban for %s to backend", "1.2.3.4")
    assert messages == ["could not report permaban for 1.2.3.4 to backend — server unreachable: refused"]


class TestSubmitAll:
    def test_returns_each_calls_result_in_order(self):
        from api_client import submit_all

        futures = submit_all(lambda: 1, lambda: "two")
        assert [f.result(timeout=2) for f in futures] == [1, "two"]

    def test_calls_run_concurrently(self, overlap):
        from api_client import submit_all

        first, second = submit_all(overlap.waiting("a"), overlap.starting("b"))
        assert (first.result(timeout=5), second.result(timeout=5)) == ("a", "b")
        assert overlap.overlapped == [True]

    def test_exception_is_reraised_by_its_own_future_only(self):
        from api_client import submit_all

        def boom():
            raise ValueError("nope")

        bad, good = submit_all(boom, lambda: 42)
        with pytest.raises(ValueError, match="nope"):
            bad.result(timeout=2)
        assert good.result(timeout=2) == 42

    def test_user_id_is_declared_on_the_class_for_spec_mocks(self):
        assert "user_id" in dir(ApiClient)
        assert ApiClient.user_id is None


def test_connect_timeout_is_shorter_than_read_timeout():
    client = ApiClient("http://example.invalid")
    try:
        timeout = client._client.timeout
        assert timeout.connect == 5
        assert timeout.read == 15
    finally:
        client._client.close()


# ---------- answers of an ended session ----------


def _answer(status: int, body: object) -> MagicMock:
    resp = MagicMock(status_code=status, text="")
    resp.json.return_value = body
    return resp


def test_an_answer_that_lands_after_sign_out_is_dropped():
    # it used to refill the result cache the sign-out had just emptied, and
    # the next account's first paint showed the previous one's library
    api = make_client()
    api.token = "a"

    def sign_out_meanwhile(*args, **kwargs):
        api.logout()
        return _answer(200, [{"title": "A's film"}])

    api._client.request = sign_out_meanwhile
    with pytest.raises(StaleSessionError):
        api.list_media()


def _replaces_the_token(api, answers):
    """Answers in turn; the first request sees the token replaced meanwhile."""
    sent = []

    def request(*args, headers, **kwargs):
        sent.append(headers["Authorization"])
        api.token = "b"
        return answers[len(sent) - 1]

    api._client.request = request
    return sent


def test_a_request_caught_by_a_token_change_is_sent_again():
    """Regression: a load on its way while the password changed was dropped as
    another session's, and its screen kept loading."""
    api = make_client()
    api.token = "a"
    sent = _replaces_the_token(api, [_answer(401, {"detail": "expired"}), _answer(200, {"id": 3})])
    assert api.me() == {"id": 3}
    assert sent == ["Bearer a", "Bearer b"]


def test_it_is_sent_again_only_once():
    api = make_client()
    api.token = "a"
    sent = _replaces_the_token(api, [_answer(401, {"detail": "expired"})] * 3)
    with pytest.raises(ApiError) as exc_info:
        api.me()
    assert exc_info.value.status_code == 401 and not isinstance(exc_info.value, StaleSessionError)
    assert len(sent) == 2


@pytest.mark.parametrize("end", [lambda api: api.logout(), lambda api: setattr(api, "token", None)])
def test_a_401_of_an_ended_session_is_not_sent_again(end):
    api = make_client()
    api.token = "a"
    sent = []

    def ended_meanwhile(*args, **kwargs):
        sent.append(1)
        end(api)
        return _answer(401, {"detail": "expired"})

    api._client.request = ended_meanwhile
    with pytest.raises(StaleSessionError) as exc_info:
        api.me()
    assert exc_info.value.status_code != 401
    assert sent == [1]


def test_signing_in_over_a_leftover_token_ends_what_was_asked_with_it():
    """One kept because the server was unreachable at start, of another account."""
    api = make_client()
    api.token, api.user_id = "a", 3
    api.cache_set_changed("profile", "A's")

    def signed_in_meanwhile(method, path, **kwargs):
        if path == "/auth/login":
            return _answer(200, {"access_token": "b"})
        api.login("bob", "pw")
        return _answer(200, {"id": 3})

    api._client.request = signed_in_meanwhile
    with pytest.raises(StaleSessionError):
        api.me()
    assert (api.token, api.user_id, api.cache_get("profile")) == ("b", None, None)


def test_a_plain_sign_in_ends_nothing():
    api = make_client()

    def signed_in_meanwhile(method, path, **kwargs):
        if path == "/auth/login":
            return _answer(200, {"access_token": "b"})
        api.login("bob", "pw")
        return _answer(200, {"version": "1"})

    api._client.request = signed_in_meanwhile
    assert api.server_info() == {"version": "1"}


def test_a_sign_out_while_it_is_sent_again_is_stale():
    api = make_client()
    api.token = "a"
    answers = iter([_answer(401, {"detail": "expired"}), _answer(200, {"id": 3})])
    sent = []

    def request(*args, **kwargs):
        sent.append(1)
        if len(sent) == 1:
            api.token = "b"
        else:
            api.logout()
        return next(answers)

    api._client.request = request
    with pytest.raises(StaleSessionError):
        api.list_media()


def test_a_401_of_the_current_token_is_a_401():
    api = make_client()
    api.token = "a"
    api._client.request = lambda *a, **kw: _answer(401, {"detail": "expired"})
    with pytest.raises(ApiError) as exc_info:
        api.me()
    assert exc_info.value.status_code == 401 and not isinstance(exc_info.value, StaleSessionError)


@pytest.mark.parametrize("call", [lambda a: a.import_data(b"x", "f.zip"), lambda a: a.download_export()])
def test_uploads_and_downloads_are_dropped_after_sign_out_too(call):
    api = make_client()
    api.token = "a"

    def sign_out_meanwhile(*args, **kwargs):
        api.logout()
        return _answer(200, {})

    api._client.request = sign_out_meanwhile
    with pytest.raises(StaleSessionError):
        call(api)


def test_an_import_counts_as_this_sessions_own_write():
    api = make_client()
    api._client.request = lambda *a, **kw: _answer(200, {})
    api.import_data(b"x", "f.zip")
    assert api.wrote_recently()


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"detail": [{"msg": "too short"}, "plain"]}, "too short"),
        (
            {"detail": [{"loc": ["body", "password"], "msg": "Value error, Password must be at most 72 bytes"}]},
            ("password: Password must be at most 72 bytes"),
        ),
        ({"detail": ["plain"]}, "plain"),
        ({"detail": []}, ""),
        ({"detail": "no"}, "no"),
        ([1], ""),
        ({}, ""),
    ],
)
def test_error_detail_of_any_shape(body, expected):
    api = make_client()
    api._client.request = lambda *a, **kw: MagicMock(status_code=422, text="raw", json=lambda: body)
    with pytest.raises(ApiError) as exc_info:
        api.me()
    assert exc_info.value.detail == expected


def test_stale_session_is_logged_in_one_line(caplog):
    with caplog.at_level(logging.INFO):
        try:
            raise StaleSessionError
        except StaleSessionError:
            log_api_failure(logging.getLogger("t"), "could not load %s", "home")
    assert "could not load home" in caplog.text and "Traceback" not in caplog.text


# ---------- result cache bound ----------


def test_the_cache_drops_its_least_recently_used_entry_past_its_size():
    api = make_client()
    for index in range(32):
        api.cache_set_changed(f"view-{index}", [index])
    api.cache_set_changed("view-32", [32])  # the 33rd: the oldest one goes
    assert api.cache_get("view-0") is None
    assert api.cache_get("view-1") == [1]
    assert api.cache_get("view-32") == [32]
    assert len(api._result_cache) == 32


def test_reading_an_entry_keeps_it_from_being_dropped():
    api = make_client()
    for index in range(32):
        api.cache_set_changed(f"view-{index}", [index])
    api.cache_get("view-0")  # now the most recently used
    api.cache_set_changed("view-32", [32])
    assert api.cache_get("view-0") == [0]
    assert api.cache_get("view-1") is None


# ---------- the device's clock (item 51) ----------


def _sent_headers(api: ApiClient) -> dict:
    request = MagicMock(return_value=httpx.Response(200, json={}))
    api._client.request = request
    api.me()
    return request.call_args.kwargs["headers"]


def test_an_app_sends_its_utc_offset_signed_out_too(monkeypatch):
    monkeypatch.setattr("api_client.local_utc_offset_minutes", lambda: 120)
    api = ApiClient(base_url="http://test.invalid", sends_clock=True)
    assert _sent_headers(api) == {"X-UTC-Offset": "120"}
    api.token = "tok"
    assert _sent_headers(api) == {"Authorization": "Bearer tok", "X-UTC-Offset": "120"}


def test_the_web_app_sends_no_utc_offset(monkeypatch):
    """serve_web.py runs the app in a server process, whose clock isn't the visitor's."""
    monkeypatch.setattr("api_client.local_utc_offset_minutes", lambda: 120)
    api = ApiClient(base_url="http://test.invalid")
    api.token = "tok"
    assert _sent_headers(api) == {"Authorization": "Bearer tok"}
    assert api.client_utc_offset() is None


def test_the_offset_is_read_again_for_each_request(monkeypatch):
    """Daylight saving: an offset is never kept from one request to the next."""
    offsets = iter([60, 120])
    monkeypatch.setattr("api_client.local_utc_offset_minutes", lambda: next(offsets))
    api = ApiClient(base_url="http://test.invalid", sends_clock=True)
    assert _sent_headers(api)["X-UTC-Offset"] == "60"
    assert _sent_headers(api)["X-UTC-Offset"] == "120"


def test_a_device_that_can_t_tell_sends_no_header(monkeypatch):
    monkeypatch.setattr("api_client.local_utc_offset_minutes", lambda: None)
    api = ApiClient(base_url="http://test.invalid", sends_clock=True)
    assert _sent_headers(api) == {}


def test_sends_clock_is_declared_on_the_class_for_spec_mocks():
    assert MagicMock(spec=ApiClient).sends_clock is not None
    assert ApiClient.sends_clock is False


class TestUnreadFailures:
    def test_each_failed_future_is_logged_once_at_debug_and_a_good_one_is_not(self, caplog):
        good: Future = Future()
        good.set_result(1)
        bad: Future = Future()
        bad.set_exception(RuntimeError("late"))
        log = logging.getLogger("tests.unread_failures")
        with caplog.at_level(logging.DEBUG, logger=log.name):
            log_unread_failures(log, good, bad, None)
        records = [r for r in caplog.records if r.name == log.name]
        assert len(records) == 1
        assert records[0].levelno == logging.DEBUG
        assert str(records[0].exc_info[1]) == "late"
