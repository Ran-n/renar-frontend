#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.233564
Revised: 2026/12/14 03:22:04.975609


ISBN rules the app checks before it asks anything (TODO 67): an ISBN-10 or
ISBN-13 typed or scanned, hyphens and spaces allowed, its check digit
verified so a typo never costs a request. The backend checks the same rule
(catalog/isbn.py); this copy only saves the round trip. Also the EAN-13
"Bookland" test for a scanned barcode: book barcodes start 978 or 979.
"""

from book_labels import is_plain_digits

BOOKLAND_PREFIXES = ("978", "979")
_ISBN13_LENGTH = 13
_ISBN10_LENGTH = 10


def _clean(text: str) -> str:
    return "".join(ch for ch in (text or "") if ch not in " -\t").upper()


def _isbn10_ok(digits: str) -> bool:
    # is_plain_digits, not isdigit(): "²" passes isdigit() and then int() refuses it, which crashed the typed ISBN
    if len(digits) != _ISBN10_LENGTH or not is_plain_digits(digits[:9]):
        return False
    if not (is_plain_digits(digits[9]) or digits[9] == "X"):
        return False
    total = sum((10 - i) * int(ch) for i, ch in enumerate(digits[:9]))
    total += 10 if digits[9] == "X" else int(digits[9])
    return total % 11 == 0


def _isbn13_ok(digits: str) -> bool:
    if len(digits) != _ISBN13_LENGTH or not is_plain_digits(digits):
        return False
    total = sum((1 if i % 2 == 0 else 3) * int(ch) for i, ch in enumerate(digits))
    return total % 10 == 0


def isbn10_to_13(isbn10: str) -> str:
    """The ISBN-13 of a valid ISBN-10: the 978 prefix, a new check digit."""
    body = "978" + isbn10[:9]
    total = sum((1 if i % 2 == 0 else 3) * int(ch) for i, ch in enumerate(body))
    return body + str((10 - total % 10) % 10)


def normalise_isbn(text: str) -> str | None:
    """The ISBN-13 the text names, or None when it isn't a valid ISBN-10 or ISBN-13."""
    digits = _clean(text)
    if len(digits) == _ISBN10_LENGTH and _isbn10_ok(digits):
        return isbn10_to_13(digits)
    if len(digits) == _ISBN13_LENGTH and _isbn13_ok(digits):
        return digits
    return None


def isbn_problem(text: str) -> str | None:
    """Why the typed text can't be an ISBN (a translation key), or None when it can."""
    if not _clean(text):
        return "Type the ISBN"
    return None if normalise_isbn(text) else "Not a valid ISBN"


def is_bookland(ean13: str) -> bool:
    """True for an EAN-13 barcode a book carries (its ISBN is its barcode)."""
    return len(ean13) == _ISBN13_LENGTH and is_plain_digits(ean13) and ean13.startswith(BOOKLAND_PREFIXES)
