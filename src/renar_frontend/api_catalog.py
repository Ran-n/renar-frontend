#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 14:08:32.450306
Revised: 2026/12/11 14:14:25.111177

The catalog routes of the Renar backend (TODO 78): films, series and books
under /catalog/* by their Renar title id, and the pictures they name under
/images/*. Nothing here names a supplier: the backend answers with Renar ids
and its own picture URLs only.

The app keeps its own vocabulary for a title: ``title_id`` and ``media_type``
(``film``, ``tv_show`` or ``book``, the stored names). The catalog says
``id`` and ``type`` (``film``, ``series`` or ``book``); the two are converted
here and nowhere else.

A mixin ApiClient inherits. Every call goes through self._request: the same
auth, error mapping and write bookkeeping as the rest of the client.
"""

_CATALOG_TYPE = {"film": "film", "tv_show": "series", "book": "book"}
_APP_TYPE = {"film": "film", "series": "tv_show", "book": "book"}


def catalog_type(media_type: str) -> str:
    """The catalog's name for one of the app's media types: tv_show is series there."""
    if media_type not in _CATALOG_TYPE:
        raise ValueError(f"no catalog kind for media type {media_type!r}")
    return _CATALOG_TYPE[media_type]


def _title(row: dict) -> dict:
    """A catalog title in the app's vocabulary: Renar's id as ``title_id`` and
    its kind as ``media_type``; every other field is kept as the backend sent it."""
    fields = {key: value for key, value in row.items() if key not in ("id", "type")}
    return {"title_id": row["id"], "media_type": _APP_TYPE[row["type"]], **fields}


class CatalogApiMixin:
    """The /catalog routes: search, lists, title details and their parts."""

    def catalog_search(self, query: str, media_type: str, language: str = "en") -> list[dict]:
        params = {"q": query, "type": catalog_type(media_type), "language": language}
        return [_title(row) for row in self._request("GET", "/catalog/search", params=params)]

    def catalog_trending(self, media_type: str, language: str = "en") -> list[dict]:
        params = {"type": catalog_type(media_type), "language": language}
        return [_title(row) for row in self._request("GET", "/catalog/trending", params=params)]

    def catalog_popular(self, media_type: str, language: str = "en") -> list[dict]:
        params = {"type": catalog_type(media_type), "language": language}
        return [_title(row) for row in self._request("GET", "/catalog/popular", params=params)]

    def catalog_details(self, title_id: int, language: str = "en") -> dict:
        return _title(self._request("GET", f"/catalog/{title_id}", params={"language": language}))

    def catalog_season(self, title_id: int, season_number: int, language: str = "en") -> list[dict]:
        """The episodes of one season (a series only)."""
        return self._request("GET", f"/catalog/{title_id}/seasons/{season_number}", params={"language": language})

    def catalog_credits(self, title_id: int) -> dict:
        return self._request("GET", f"/catalog/{title_id}/credits")

    def catalog_artwork(self, title_id: int, kind: str) -> list[dict]:
        """Alternate pictures of a title: ``kind`` is "poster" or "backdrop".
        Each carries the artwork_id a custom poster or backdrop takes."""
        return self._request("GET", f"/catalog/{title_id}/artwork", params={"kind": kind})

    def catalog_episode_stills(self, title_id: int, season: int, episode: int) -> list[dict]:
        return self._request("GET", f"/catalog/{title_id}/seasons/{season}/episodes/{episode}/stills")

    def catalog_editions(self, title_id: int, language: str = "en", offset: int = 0) -> list[dict]:
        """One page of a book's editions (50 a page; a shorter page is the last)."""
        return self._request("GET", f"/catalog/{title_id}/editions", params={"language": language, "offset": offset})

    def catalog_isbn(self, isbn: str, language: str = "en") -> dict:
        """{"book": ..., "edition": ...} for an ISBN-10 or ISBN-13. A 404 or 422 raises ApiError."""
        found = self._request("GET", f"/catalog/isbn/{isbn}", params={"language": language})
        return {"book": _title(found["title"]), "edition": found["edition"]}

    def catalog_adaptations(self, title_id: int) -> list[dict]:
        """The titles at the other end of a book <-> screen link (item 75): the
        screens a book is adapted into, or the books a screen is based on."""
        return [_title(row) for row in self._request("GET", f"/catalog/{title_id}/adaptations")]
