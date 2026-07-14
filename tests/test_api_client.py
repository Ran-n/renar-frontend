#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:07:52.624156
Revised: 2026/07/12 17:20:40.832711

Tests for ApiClient's non-network logic: the per-view result cache with
change detection, prefetch deduplication, and TMDB URL resizing. No backend
needed — prefetch fetchers are stubbed with recorders.
"""

import base64
from types import SimpleNamespace

import api_client as api_client_module
from api_client import ApiClient, _tmdb_resize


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


# ---------- prefetch dedup ----------


def test_prefetch_posters_skips_cached_dupes_and_nones():
    api = make_client()
    api._poster_cache["http://img/cached.jpg"] = "b64"
    fetched: list[str] = []
    api.poster_b64 = lambda url, size=None: fetched.append(url)

    api.prefetch_posters(["http://img/a.jpg", "http://img/a.jpg", None, "http://img/cached.jpg", "http://img/b.jpg"])
    assert sorted(fetched) == ["http://img/a.jpg", "http://img/b.jpg"]


def test_prefetch_posters_dedupes_on_resized_url():
    api = make_client()
    fetched: list[str] = []
    api.poster_b64 = lambda url, size=None: fetched.append(url)

    # two size buckets of the same poster collapse to one w92 fetch
    api.prefetch_posters(
        ["https://image.tmdb.org/t/p/w342/x.jpg", "https://image.tmdb.org/t/p/w780/x.jpg"],
        size="w92",
    )
    assert fetched == ["https://image.tmdb.org/t/p/w92/x.jpg"]


def test_prefetch_images_skips_cached_dupes_and_nones():
    api = make_client()
    api._poster_cache["/images/cached"] = "b64"
    fetched: list[str] = []
    api.image_b64 = lambda path: fetched.append(path)

    api.prefetch_images(["/images/a", None, "/images/a", "/images/cached"])
    assert fetched == ["/images/a"]


def test_prefetch_with_nothing_missing_is_a_noop():
    api = make_client()
    api._poster_cache["/images/a"] = "b64"
    api.image_b64 = lambda path: (_ for _ in ()).throw(AssertionError("must not fetch"))
    api.prefetch_images(["/images/a", None])


# ---------- image fetching ----------


def test_image_fetch_uses_the_dedicated_image_client(monkeypatch, tmp_path):
    monkeypatch.setattr(api_client_module, "_DISK_CACHE", tmp_path / "cache")
    api = make_client()
    api._client = SimpleNamespace(
        get=lambda url: (_ for _ in ()).throw(AssertionError("images must not use the API connection pool"))
    )
    api._img_client = SimpleNamespace(get=lambda url: SimpleNamespace(status_code=200, content=b"img-bytes"))
    assert api.image_b64("/images/x") == base64.b64encode(b"img-bytes").decode()


def test_failed_image_fetch_is_negative_cached(monkeypatch, tmp_path):
    monkeypatch.setattr(api_client_module, "_DISK_CACHE", tmp_path / "cache")
    api = make_client()
    calls: list[str] = []

    def get(url):
        calls.append(url)
        return SimpleNamespace(status_code=404, content=b"")

    api._img_client = SimpleNamespace(get=get)
    assert api.image_b64("/images/gone") is None
    assert api.image_b64("/images/gone") is None  # served from the negative cache
    assert len(calls) == 1


def test_set_base_url_recreates_both_clients_and_clears_caches():
    api = make_client()
    old_client, old_img = api._client, api._img_client
    api._poster_cache["k"] = "b64"
    api.cache_set_changed("view", [1])
    api.set_base_url("http://other.invalid/")
    assert api.base_url == "http://other.invalid"
    assert api._client is not old_client
    assert api._img_client is not old_img
    assert api._poster_cache == {}
    assert api.cache_get("view") is None


# ---------- TMDB URL resizing ----------


def test_tmdb_resize_rewrites_size_bucket():
    assert _tmdb_resize("https://image.tmdb.org/t/p/w342/x.jpg", "w92") == "https://image.tmdb.org/t/p/w92/x.jpg"


def test_tmdb_resize_leaves_non_tmdb_urls_alone():
    assert _tmdb_resize("https://covers.openlibrary.org/b/id/1-M.jpg", "w92") == (
        "https://covers.openlibrary.org/b/id/1-M.jpg"
    )


def test_tmdb_resize_without_size_is_a_noop():
    assert _tmdb_resize("https://image.tmdb.org/t/p/w342/x.jpg", None) == "https://image.tmdb.org/t/p/w342/x.jpg"
