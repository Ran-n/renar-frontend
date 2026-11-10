#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:07:52.624156
Revised: 2026/11/10 09:48:06.238026

Tests for ApiClient's non-network logic: the per-view result cache with
change detection, poster/image URL building, and TMDB URL resizing. No
backend needed.
"""

import logging

import httpx
import pytest

from api_client import ApiClient, _tmdb_resize, log_api_failure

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


def test_poster_src_routes_tmdb_urls_through_same_origin_proxy():
    api = make_client()
    assert api.poster_src("https://image.tmdb.org/t/p/w342/x.jpg") == "http://test.invalid/tmdb/image/w342/x.jpg"


def test_poster_src_resizes_before_building_the_proxy_url():
    api = make_client()
    assert api.poster_src("https://image.tmdb.org/t/p/w342/x.jpg", size="w92") == (
        "http://test.invalid/tmdb/image/w92/x.jpg"
    )


def test_poster_src_prefixes_relative_backend_paths():
    api = make_client()
    assert api.poster_src("/images/abc123") == "http://test.invalid/images/abc123"


def test_poster_src_leaves_other_absolute_urls_alone():
    api = make_client()
    assert api.poster_src("https://covers.openlibrary.org/b/id/1-M.jpg") == (
        "https://covers.openlibrary.org/b/id/1-M.jpg"
    )


def test_poster_src_none_for_no_url():
    assert make_client().poster_src(None) is None


def test_image_src_prefixes_relative_backend_paths():
    api = make_client()
    assert api.image_src("/images/abc123") == "http://test.invalid/images/abc123"


def test_image_src_none_for_no_path():
    assert make_client().image_src(None) is None


# ---------- TMDB URL resizing ----------


def test_tmdb_resize_rewrites_size_bucket():
    assert _tmdb_resize("https://image.tmdb.org/t/p/w342/x.jpg", "w92") == "https://image.tmdb.org/t/p/w92/x.jpg"


def test_tmdb_resize_leaves_non_tmdb_urls_alone():
    assert _tmdb_resize("https://covers.openlibrary.org/b/id/1-M.jpg", "w92") == (
        "https://covers.openlibrary.org/b/id/1-M.jpg"
    )


def test_tmdb_resize_without_size_is_a_noop():
    assert _tmdb_resize("https://image.tmdb.org/t/p/w342/x.jpg", None) == "https://image.tmdb.org/t/p/w342/x.jpg"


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
