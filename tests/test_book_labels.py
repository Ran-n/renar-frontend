#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.993284
Revised: 2026/12/14 19:16:03.100185


Reading wording (book_labels.py, TODO 63): book statuses, feed verbs, kind
labels, page lines and the progress arithmetic; films and shows unchanged.
"""

import pytest

from book_labels import (
    book_status_label,
    book_status_verb,
    edition_line,
    kind_label,
    library_page_label,
    page_line,
    pages_text,
    progress_fraction,
    progress_percent,
)
from media_labels import status_label, status_options, status_verb


def _t(text: str) -> str:
    return text


@pytest.mark.parametrize(
    ("status", "label"),
    [
        ("want_to_watch", "Want to read"),
        ("watching", "Reading"),
        ("paused", "Paused"),
        ("completed", "Read"),
        ("dropped", "Dropped"),
    ],
)
def test_a_book_status_reads_as_reading(status, label):
    assert book_status_label(status) == label
    assert status_label(status, "book") == label


def test_films_and_shows_keep_their_words():
    assert status_label("want_to_watch") == "Planned"
    assert status_label("want_to_watch", "film") == "Planned"
    assert status_label("completed", "tv_show") == "Finished"


def test_status_options_for_a_book_use_reading_words():
    labels = [label for _value, label in status_options("book")]
    assert labels == ["Want to read", "Reading", "Paused", "Read", "Dropped"]


@pytest.mark.parametrize(
    ("status", "verb"),
    [
        ("want_to_watch", "wants to read"),
        ("watching", "is reading"),
        ("paused", "paused"),
        ("completed", "finished reading"),
        ("dropped", "dropped"),
    ],
)
def test_the_feed_verb_for_a_book(status, verb):
    assert book_status_verb(status) == verb
    assert status_verb({"media_type": "book", "status": status}) == verb


def test_the_feed_verb_for_a_film_is_unchanged():
    assert status_verb({"media_type": "film", "status": "watching"}) == "is watching"
    assert status_verb({"media_type": "tv_show", "status": "completed"}) == "finished"


@pytest.mark.parametrize(
    ("media_type", "kind"),
    [("film", "Film"), ("tv_show", "TV Show"), ("book", "Book"), (None, "Film")],
)
def test_kind_label_names_each_type(media_type, kind):
    assert kind_label(media_type) == kind


def test_page_line_with_a_total():
    assert page_line({"pages_read": 50, "pages_total": 500}, _t) == "Page 50 of 500"


def test_page_line_without_a_total():
    assert page_line({"pages_read": 50, "pages_total": None}, _t) == "Page 50"


def test_page_line_before_the_first_page_is_none():
    assert page_line({"pages_read": 0, "pages_total": 500}, _t) is None


def test_library_page_label_is_the_short_form():
    assert library_page_label({"pages_read": 50, "pages_total": 300}, _t) == "p. 50/300"
    assert library_page_label({"pages_read": 50}, _t) == "Page 50"
    assert library_page_label({"pages_read": 0, "pages_total": 300}, _t) is None


def test_progress_is_a_percentage_capped_at_the_total():
    assert progress_percent(50, 500) == 10
    assert progress_percent(600, 500) == 100
    assert progress_percent(50, None) is None
    assert progress_percent(50, 0) is None


def test_progress_fraction_for_the_bar():
    assert progress_fraction({"pages_read": 150, "pages_total": 300}) == 0.5
    assert progress_fraction({"pages_read": 150}) is None


def test_pages_text_is_singular_at_exactly_one_page():
    """Regression: the book header and the edition picker said '1 pages'."""
    assert pages_text(1, _t) == "1 page"
    assert pages_text(2, _t) == "2 pages"
    assert pages_text(0, _t) == "0 pages"


def test_edition_line_is_singular_for_one_page_of_your_count():
    """Regression: a one-page count of your own read "1 pages (your count)"."""
    assert edition_line({"edition_pages": 1}, _t) == "Edition: 1 page (your count)"
    assert edition_line({"edition_pages": 2}, _t) == "Edition: 2 pages (your count)"
