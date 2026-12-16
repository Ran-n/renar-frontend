#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:20:00.000000
Revised: 2026/12/14 01:48:24.916506

A typed number is read only when it is plain ASCII digits (`book_labels.is_plain_digits`). `str.isdigit()` accepts "²"
and similar characters that `int()` refuses, which used to end the save with an unhandled ValueError.
"""

import httpx
import pytest

from book_labels import is_plain_digits
from isbn_rules import isbn_problem, normalise_isbn
from update.download import _announced_size
from views.title.book_progress import parse_page


@pytest.mark.parametrize("text", ["²", "³", "½", "1²", "٣", "٣٢", "1 2", "", "-1", "1.5"])
def test_a_typed_value_that_is_not_plain_ascii_digits_is_not_a_number(text):
    assert is_plain_digits(text) is False


@pytest.mark.parametrize("text", ["0", "7", "1234"])
def test_plain_ascii_digits_are_a_number(text):
    assert is_plain_digits(text) is True


@pytest.mark.parametrize("text", ["²", "1²", "٣"])
def test_a_page_typed_with_a_digit_like_character_is_refused_not_raised(text):
    assert parse_page(text) is None


def test_a_plain_page_number_is_read():
    assert parse_page(" 42 ") == 42


@pytest.mark.parametrize("text", ["030640615²", "97803064061²", "978030640615²", "0-306-40615²"])
def test_an_isbn_typed_with_a_digit_like_character_is_refused_not_raised(text):
    assert normalise_isbn(text) is None
    assert isbn_problem(text) is not None


def test_a_valid_isbn_still_normalises():
    assert normalise_isbn("0-306-40615-2") == "9780306406157"


def test_a_content_length_with_a_digit_like_character_is_no_length():
    response = httpx.Response(200, headers={"content-length": b"\xb2"})  # a raw latin-1 byte: the "²" of a bad header
    assert _announced_size(response) is None
