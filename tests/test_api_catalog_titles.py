#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 14:08:32.553649
Revised: 2026/12/11 14:14:26.415104


The title lookups that go with the catalog (get_media_by_title, the shared
ratings batch) and the error mapping of the catalog routes: a 404 for an
unknown ISBN or a title not in the library is None or ApiError, a 5xx from the
catalog or its links source is raised for the caller to show. The HTTP client
is faked, so nothing leaves the test.
"""

from unittest.mock import MagicMock

import httpx
import pytest

from api_client import ApiClient, ApiError


def _client(response: httpx.Response) -> tuple[ApiClient, MagicMock]:
    api = ApiClient(base_url="http://test.invalid")
    request = MagicMock(return_value=response)
    api._client = MagicMock()
    api._client.request = request
    return api, request


def _json(payload, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=payload, request=httpx.Request("GET", "http://test.invalid"))


def _sent(request: MagicMock) -> tuple[str, str, dict]:
    args, kwargs = request.call_args
    return args[0], args[1], kwargs


def test_book_ratings_go_through_the_shared_batch_keyed_by_title_id():
    api, request = _client(_json({"3": {"average": 80, "count": 2}}))
    assert api.title_ratings_batch("book", [3]) == {"3": {"average": 80, "count": 2}}
    method, path, kwargs = _sent(request)
    assert (method, path) == ("POST", "/media/ratings/batch")
    assert kwargs["json"] == {"media_type": "book", "title_ids": [3]}


def test_get_media_by_title_sends_the_title_id_in_the_path():
    api, request = _client(_json({"title_id": 7}))
    assert api.get_media_by_title(7) == {"title_id": 7}
    assert _sent(request)[1] == "/media/by-title/7"


def test_get_media_by_title_returns_none_when_not_in_library():
    api, _ = _client(_json({"detail": "Not found"}, status=404))
    assert api.get_media_by_title(7) is None


def test_get_media_by_title_raises_other_errors():
    api, _ = _client(_json({"detail": "boom"}, status=500))
    with pytest.raises(ApiError):
        api.get_media_by_title(7)


def test_a_502_from_the_catalog_is_an_error_not_an_empty_list():
    api, _ = _client(_json({"detail": "The book catalog is unavailable"}, status=502))
    with pytest.raises(ApiError) as info:
        api.catalog_search("x", "book", "en")
    assert info.value.status_code == 502


def test_a_503_from_the_links_source_raises_for_the_caller_to_handle():
    api, _ = _client(_json({"detail": "Adaptations are unavailable right now"}, status=503))
    with pytest.raises(ApiError) as info:
        api.catalog_adaptations(3)
    assert info.value.status_code == 503


def test_an_unknown_isbn_raises_404():
    api, _ = _client(_json({"detail": "No book with that ISBN"}, status=404))
    with pytest.raises(ApiError) as info:
        api.catalog_isbn("9780000000002", "en")
    assert info.value.status_code == 404
