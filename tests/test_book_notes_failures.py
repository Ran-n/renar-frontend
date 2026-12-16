#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:11:11.772780
Revised: 2026/12/15 18:48:26.553421

The book page when something fails. A failed Notes save keeps the typed text in the field and shows the error; every
later reload (rating, status) still paints, carrying the unsaved text over. A failed load replaces the body, but the
typed text survives it: the retry paints it back into the Notes field.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from test_book_pages import _api, _entry, _page

from api_client import ApiError
from views.title.book_page import _BookLoad


def _loaded(entry: dict):
    api = _api()
    api.get_media.return_value = entry
    body = ft.Column()
    loader = _BookLoad(_page({"item_id": entry["id"]}), api, ctx={"item_id": entry["id"]}, body=body)
    loader.load()
    return api, body, loader


def _field(body: ft.Column, label: str) -> ft.TextField:
    return next(c for c in body.controls if isinstance(c, ft.TextField) and c.label == label)


def _book(**overrides) -> dict:
    return _entry(**{"rating": None, "notes": "old notes", "title_id": None, "status": "watching", **overrides})


def _typed_and_held(api, body):
    """Notes typed and not saved, then a rating save: its reload is held for the Notes."""
    notes, rating = _field(body, "Notes"), _field(body, "Rating")
    notes.value = "half read, the ending is odd"
    rating.value = "80"
    rating.on_blur(SimpleNamespace())
    return notes


def test_a_failed_load_then_retry_paints_the_typed_notes_back():
    """Fix (b): a failed reload used to drop the typed text; the retry now paints it back."""
    api, body, loader = _loaded(_book())
    _typed_and_held(api, body)  # the rating saved; the Notes carried over, still unsaved
    api.get_media.side_effect = ApiError(500, "boom")
    loader.load()  # the failed load replaces the body: no Notes field on screen
    assert not any(isinstance(c, ft.TextField) for c in body.controls)
    api.get_media.side_effect = None
    api.get_media.return_value = _book(rating=80)
    loader.retry()
    assert _field(body, "Notes").value == "half read, the ending is odd"
    assert _field(body, "Rating").value == "80"


def test_a_failed_notes_save_keeps_the_text_in_the_field_and_shows_the_error():
    api, body, loader = _loaded(_book())
    loader._section._notify = MagicMock()
    notes = _field(body, "Notes")
    notes.value = "half read, the ending is odd"
    api.update_media.side_effect = ApiError(500, "boom")
    notes.on_blur(SimpleNamespace())
    assert _field(body, "Notes") is notes  # no repaint: nothing waits, nothing is replaced
    assert notes.value == "half read, the ending is odd"
    assert loader._section._notify.call_args.kwargs["error"] is True


def test_a_second_notes_save_after_a_failure_sends_again_and_paints_the_saved_text():
    api, body, _loader = _loaded(_book())
    notes = _field(body, "Notes")
    notes.value = "half read, the ending is odd"
    api.update_media.side_effect = [ApiError(500, "boom"), None]
    notes.on_blur(SimpleNamespace())
    notes.on_blur(SimpleNamespace())  # the same unsaved field: its next blur saves it
    assert api.update_media.call_args.args == (7, {"notes": "half read, the ending is odd"})
    assert _field(body, "Notes").value == "half read, the ending is odd"


def test_a_failed_notes_save_does_not_stop_a_later_rating_save_from_painting():
    """Fix (a): the page used to stop painting for good after a failed Notes save."""
    api, body, _loader = _loaded(_book())
    notes, rating = _field(body, "Notes"), _field(body, "Rating")
    notes.value = "half read, the ending is odd"
    api.update_media.side_effect = [ApiError(500, "boom"), None]
    notes.on_blur(SimpleNamespace())  # fails
    rating.value = "80"
    rating.on_blur(SimpleNamespace())  # saved, and the page repaints
    assert _field(body, "Rating") is not rating
    assert _field(body, "Rating").value == "80"
    assert _field(body, "Notes").value == "half read, the ending is odd"  # still unsaved, carried over


def test_a_failed_notes_save_does_not_stop_a_later_status_change_from_painting():
    api, body, _loader = _loaded(_book())
    notes = _field(body, "Notes")
    notes.value = "half read, the ending is odd"
    api.update_media.side_effect = [ApiError(500, "boom"), None]
    notes.on_blur(SimpleNamespace())  # fails
    status = next(c for c in body.controls if isinstance(c, ft.Dropdown))
    status.on_select(SimpleNamespace(control=SimpleNamespace(value="completed")))
    assert api.update_media.call_args.args == (7, {"status": "completed"})
    painted = next(c for c in body.controls if isinstance(c, ft.Dropdown))
    assert painted is not status
    assert _field(body, "Notes").value == "half read, the ending is odd"


def test_the_notes_field_takes_no_more_than_the_server_keeps():
    _api_, body, _loader = _loaded(_book())
    notes = _field(body, "Notes")
    assert notes.max_length == 10_000  # renar-backend's LIBRARY_NOTES_MAX
    assert notes.counter == ""


def test_notes_the_server_finds_too_long_are_refused_in_words_the_user_reads():
    api, body, loader = _loaded(_book())
    loader._section._notify = MagicMock()
    notes = _field(body, "Notes")
    notes.value = "x" * 20
    api.update_media.side_effect = ApiError(422, "notes: String should have at most 10000 characters")
    notes.on_blur(SimpleNamespace())
    assert notes.value == "x" * 20  # kept, unsaved
    shown = loader._section._notify.call_args.args[0]
    assert shown == "Notes can have at most 10000 characters"
    assert loader._section._notify.call_args.kwargs["error"] is True
