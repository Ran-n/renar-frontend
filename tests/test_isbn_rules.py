#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.354666
Revised: 2026/12/14 03:22:15.276690


ISBN rules (isbn_rules.py, TODO 67): the check digits of ISBN-10 and -13,
hyphens and spaces, the ISBN-10 to -13 conversion, the problem wording the
field shows, and the book-barcode test for a scanned EAN-13.
"""

import pytest

from isbn_rules import is_bookland, isbn10_to_13, isbn_problem, normalise_isbn


@pytest.mark.parametrize(
    "text",
    [
        "9780306406157",
        "978-0-306-40615-7",
        "978 0 306 40615 7",
        "0-306-40615-2",
        "0306406152",
        "080442957X",
        "0-8044-2957-X",
    ],
)
def test_a_valid_isbn_normalises_to_isbn13(text):
    assert normalise_isbn(text) in {"9780306406157", "9780804429573"}


def test_isbn10_converts_to_isbn13():
    assert isbn10_to_13("0306406152") == "9780306406157"
    assert normalise_isbn("0306406152") == "9780306406157"


@pytest.mark.parametrize("text", ["9780306406158", "0306406153", "12345", "abcdefghij", "", "978030640615"])
def test_a_typo_in_the_check_digit_is_refused(text):
    assert normalise_isbn(text) is None


@pytest.mark.parametrize(
    ("text", "problem"),
    [("", "Type the ISBN"), ("   -  ", "Type the ISBN"), ("9780306406158", "Not a valid ISBN")],
)
def test_the_field_says_what_is_wrong(text, problem):
    assert isbn_problem(text) == problem


def test_a_good_isbn_has_no_problem():
    assert isbn_problem("978-0-306-40615-7") is None


@pytest.mark.parametrize(
    ("code", "book"),
    [
        ("9780306406157", True),
        ("9790000000001", True),
        ("4006381333931", False),
        ("978030640615", False),
        ("abc", False),
    ],
)
def test_only_bookland_barcodes_are_books(code, book):
    assert is_bookland(code) is book


def test_a_superscript_digit_is_not_a_bookland_barcode():
    assert is_bookland("978316148410²") is False
