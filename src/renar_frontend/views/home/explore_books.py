#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 09:57:20.493143
Revised: 2026/12/14 01:22:58.004452


Books in Explore (TODO 62): the Books feed (search, trending, popular), the
book's identity for "already in library", its add payload and its
community ratings. Pure data helpers plus the feed fetch; explore_view.py
calls them and owns the widgets.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from api_client import ApiClient

_log = logging.getLogger(__name__)

BOOK = "book"


@dataclass(frozen=True)
class BookFeed:
    """Which Books results to fetch: a search when there's a query, else the trending or popular feed."""

    query: str
    feed: str
    language: str


def book_feed(api: ApiClient, spec: BookFeed) -> list[dict]:
    if spec.query:
        items = api.catalog_search(spec.query, BOOK, spec.language)
    elif spec.feed == "trending":
        items = api.catalog_trending(BOOK)
    else:
        items = api.catalog_popular(BOOK)
    for item in items:
        item["media_type"] = BOOK
    return items


def books_for_all(api: ApiClient, spec: BookFeed, on_error: Callable[[Exception], None]) -> list[dict]:
    """Books for the "All" tab. A failure is reported through on_error and
    leaves the films and shows of "All" on screen, so it returns no books."""
    try:
        return book_feed(api, spec)
    except Exception as err:
        on_error(err)  # the caller logs and shows the failure, once
        return []


def book_key(r: dict) -> tuple:
    """A book's identity: its Renar title id, so every edition of it is one book."""
    return (BOOK, r.get("title_id"))


def rating_id(r: dict) -> int | None:
    """The id a result's Renar rating is keyed by: its title id."""
    return r.get("title_id")


def fetch_ratings(api: ApiClient, media_type: str, ids: list) -> dict:
    """{(media_type, id): {"average", "count"}} for one batch of results."""
    batch = api.title_ratings_batch(media_type, ids)
    return {(media_type, int(title_id)): data for title_id, data in batch.items()}


def author_line(r: dict) -> str | None:
    """The first author's name, the line a book's card shows where a film shows its runtime."""
    authors = r.get("authors") or []
    return authors[0].get("name") if authors else None


def add_payload(r: dict, media_type: str, language: str) -> dict:
    """The POST /media body for an Explore result: a book's, or a film's or show's
    (whose catalog details are added to it by the caller when it has a title_id)."""
    if media_type == BOOK:
        return book_add_payload(r, language)
    return {
        "media_type": media_type,
        "title": r["title"],
        "year": r.get("year"),
        "poster_url": r.get("poster_url"),
        "title_id": r.get("title_id"),
        "status": "want_to_watch",
    }


def book_add_payload(r: dict, language: str) -> dict:
    """The POST /media body for a book result. The backend refetches the
    details, so this only needs to be good enough for an offline fallback."""
    payload = {
        "media_type": BOOK,
        "title": r["title"],
        "year": r.get("year"),
        "poster_url": r.get("poster_url"),
        "title_id": r["title_id"],
        "page_count": r.get("page_count"),
        "authors": [{"name": a["name"]} for a in r.get("authors") or []],
        "language": language,
        "status": "want_to_watch",
    }
    if r.get("isbn"):
        # a book found by its ISBN is added with that edition: isbn, never an edition id (the server refuses both)
        payload["isbn"] = r["isbn"]
    return payload
