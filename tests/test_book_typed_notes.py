#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:40:49.656711
Revised: 2026/12/14 18:46:54.123312

The book page's Notes while the page repaints. A rating or page save reloads the page, and the Notes the reader typed
but has not saved yet are carried over into the new Notes field (still unsaved, so its next blur saves them). Nothing
waits for the Notes field: the page always repaints.
"""

from types import SimpleNamespace

import flet as ft
from test_book_pages import _api, _entry, _page

from views.title.book_page import _BookLoad


def _loaded(entry: dict):
    api = _api()
    api.get_media.return_value = entry
    body = ft.Column()
    loader = _BookLoad(_page({"item_id": entry["id"]}), api, ctx={"item_id": entry["id"]}, body=body)
    loader.load()
    return api, body


def _field(body: ft.Column, label: str) -> ft.TextField:
    return next(c for c in body.controls if isinstance(c, ft.TextField) and c.label == label)


def _book(**overrides) -> dict:
    return _entry(rating=None, notes="old notes", title_id=None, status="watching", **overrides)


def test_typed_notes_survive_a_rating_save():
    api, body = _loaded(_book())
    notes, rating = _field(body, "Notes"), _field(body, "Rating")
    notes.value = "half read, the ending is odd"  # typed, not saved yet
    rating.value = "80"
    rating.on_blur(SimpleNamespace())  # the reader left Rating for Notes
    api.update_media.assert_called_once_with(7, {"rating": 80})
    painted = _field(body, "Notes")
    assert painted is not notes  # the page repainted
    assert painted.value == "half read, the ending is odd"  # with the typed text carried over
    assert _field(body, "Rating").value == "80"


def test_carried_notes_are_unsaved_so_their_next_blur_saves_them():
    api, body = _loaded(_book())
    notes, rating = _field(body, "Notes"), _field(body, "Rating")
    notes.value = "half read, the ending is odd"
    rating.value = "80"
    rating.on_blur(SimpleNamespace())
    _field(body, "Notes").on_blur(SimpleNamespace())
    api.update_media.assert_called_with(7, {"notes": "half read, the ending is odd"})
    assert api.update_media.call_count == 2  # the rating, then the carried notes


def test_saving_the_notes_then_paints_the_page_with_them():
    api, body = _loaded(_book())
    notes, rating = _field(body, "Notes"), _field(body, "Rating")
    notes.value = "half read, the ending is odd"
    rating.value = "80"
    rating.on_blur(SimpleNamespace())
    notes.on_blur(SimpleNamespace())
    api.update_media.assert_called_with(7, {"notes": "half read, the ending is odd"})
    painted = _field(body, "Notes")
    assert painted is not notes
    assert painted.value == "half read, the ending is odd"


def test_notes_typed_back_to_the_saved_text_send_nothing():
    api, body = _loaded(_book())
    notes, rating = _field(body, "Notes"), _field(body, "Rating")
    notes.value = "old notes and more"
    rating.value = "80"
    rating.on_blur(SimpleNamespace())
    retyped = _field(body, "Notes")  # the carried text, typed back to the saved text
    retyped.value = "old notes"
    retyped.on_blur(SimpleNamespace())
    assert api.update_media.call_count == 1  # only the rating was sent
    assert _field(body, "Notes").value == "old notes"


def test_a_rating_save_without_typed_notes_still_repaints_the_page():
    api, body = _loaded(_book())
    rating = _field(body, "Rating")
    rating.value = "80"
    rating.on_blur(SimpleNamespace())
    assert _field(body, "Rating") is not rating
    assert _field(body, "Rating").value == "80"
