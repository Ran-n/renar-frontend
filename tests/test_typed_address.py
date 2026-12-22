#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/22 11:31:53.647405
Revised: 2026/12/22 11:46:55.853691

Spaces a keyboard puts inside an e-mail address are dropped before it is checked or sent.
"""

import pytest

from views.auth.confirm_code import normalized, typed_address


@pytest.mark.parametrize(
    ("typed", "sent"),
    [
        ("ana. lopez@example.com", "ana.lopez@example.com"),
        (" a@b.c ", "a@b.c"),
        ("a@b. com", "a@b.com"),
        ("a\t@b.c\n", "a@b.c"),
        ("Ana@Example.com", "Ana@Example.com"),
        ("", ""),
    ],
)
def test_typed_address_drops_every_whitespace_and_keeps_the_case(typed, sent):
    assert typed_address(typed) == sent


def test_normalized_is_the_typed_address_in_lower_case():
    assert normalized(" Ana. Lopez@Example.com ") == "ana.lopez@example.com"
