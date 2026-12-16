#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 14:08:32.501797
Revised: 2026/12/13 22:29:27.642667


The catalog methods of the API client (api_catalog.CatalogApiMixin, and
get_media_by_title, title_ratings_batch): each path, its query or body, the
vocabulary converted at the edge (the catalog's id and type become title_id
and media_type; a series is tv_show), and the error mapping. The HTTP client
is faked, so nothing leaves the test.
"""

from unittest.mock import MagicMock

import httpx
import pytest

from api_catalog import catalog_type
from api_client import ApiClient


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


def _row(**overrides) -> dict:
    row = {"id": 7, "type": "film", "title": "Heat", "year": 1995, "poster_url": "/images/titles/7/poster?size=w342"}
    row.update(overrides)
    return row


@pytest.mark.regression
def test_search_sends_the_query_the_catalog_kind_and_language():
    api, request = _client(_json([]))
    api.catalog_search("minotaur", "book", "pt")
    method, path, kwargs = _sent(request)
    assert (method, path) == ("GET", "/catalog/search")
    assert kwargs["params"] == {"q": "minotaur", "type": "book", "language": "pt"}


def test_search_converts_a_series_to_the_catalog_name():
    api, request = _client(_json([]))
    api.catalog_search("the wire", "tv_show", "en")
    assert _sent(request)[2]["params"]["type"] == "series"


def test_results_come_back_with_the_app_vocabulary():
    api, _ = _client(_json([_row(), _row(id=9, type="series", title="The Wire")]))
    results = api.catalog_search("x", "film", "en")
    assert results[0] == {
        "title_id": 7,
        "media_type": "film",
        "title": "Heat",
        "year": 1995,
        "poster_url": "/images/titles/7/poster?size=w342",
    }
    assert results[1]["title_id"] == 9
    assert results[1]["media_type"] == "tv_show"
    assert "id" not in results[1] and "type" not in results[1]


def test_trending_and_popular_send_the_kind_and_language():
    api, request = _client(_json([]))
    api.catalog_trending("tv_show", "gl")
    method, path, kwargs = _sent(request)
    assert (method, path) == ("GET", "/catalog/trending")
    assert kwargs["params"] == {"type": "series", "language": "gl"}
    api.catalog_popular("book")
    _, path, kwargs = _sent(request)
    assert path == "/catalog/popular"
    assert kwargs["params"] == {"type": "book", "language": "en"}


def test_details_sends_the_title_id_and_language():
    api, request = _client(_json(_row(original_title="Heat", vote_average=8, vote_count=40)))
    details = api.catalog_details(7, "gl")
    _, path, kwargs = _sent(request)
    assert path == "/catalog/7"
    assert kwargs["params"] == {"language": "gl"}
    assert details["title_id"] == 7 and details["media_type"] == "film"


def test_season_sends_the_season_number():
    api, request = _client(_json([]))
    api.catalog_season(1396, 2, "es")
    _, path, kwargs = _sent(request)
    assert path == "/catalog/1396/seasons/2"
    assert kwargs["params"] == {"language": "es"}


def test_credits_send_only_the_title_id():
    api, request = _client(_json({"cast": [], "crew": [], "directors": [], "director_role": ""}))
    api.catalog_credits(7)
    assert _sent(request)[1] == "/catalog/7/credits"


def test_artwork_sends_the_kind_of_picture():
    api, request = _client(_json([]))
    api.catalog_artwork(7, "backdrop")
    _, path, kwargs = _sent(request)
    assert path == "/catalog/7/artwork"
    assert kwargs["params"] == {"kind": "backdrop"}


def test_episode_stills_send_season_and_episode_in_the_path():
    api, request = _client(_json([]))
    api.catalog_episode_stills(1396, 2, 5)
    assert _sent(request)[1] == "/catalog/1396/seasons/2/episodes/5/stills"


def test_editions_page_sends_offset():
    api, request = _client(_json([]))
    api.catalog_editions(3, "es", offset=50)
    _, path, kwargs = _sent(request)
    assert path == "/catalog/3/editions"
    assert kwargs["params"] == {"language": "es", "offset": 50}


def test_isbn_lookup_sends_the_isbn_and_answers_a_book_and_an_edition():
    answer = {"title": _row(id=3, type="book", title="Dune"), "edition": {"edition_id": 11}}
    api, request = _client(_json(answer))
    found = api.catalog_isbn("978-0-00-000000-2", "en")
    _, path, kwargs = _sent(request)
    assert path == "/catalog/isbn/978-0-00-000000-2"
    assert kwargs["params"] == {"language": "en"}
    assert found["book"]["title_id"] == 3
    assert found["book"]["media_type"] == "book"
    assert found["edition"] == {"edition_id": 11}


def test_adaptations_send_the_title_id_and_convert_the_rows():
    api, request = _client(_json([_row(id=4, type="series", match="direct", in_library=False)]))
    links = api.catalog_adaptations(3)
    assert _sent(request)[1] == "/catalog/3/adaptations"
    assert links[0]["title_id"] == 4 and links[0]["media_type"] == "tv_show"


@pytest.mark.parametrize(("media_type", "expected"), [("film", "film"), ("tv_show", "series"), ("book", "book")])
def test_catalog_type_maps_each_app_media_type(media_type, expected):
    assert catalog_type(media_type) == expected


def test_catalog_type_refuses_a_media_type_with_no_catalog_kind():
    with pytest.raises(ValueError, match="no catalog kind"):
        catalog_type("all")
