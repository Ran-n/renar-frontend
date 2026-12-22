#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/22 11:31:53.647405
Revised: 2026/12/22 12:31:34.613663

Spaces a keyboard puts inside an e-mail address are dropped before it is checked or sent.
"""

import pytest

from views.auth.confirm_code import normalized, sign_in_name, typed_address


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


def test_normalized_keeps_inner_spaces_because_it_also_compares_usernames():
    """The server allows a space inside a username: "ana lopez" and "analopez" are two accounts."""
    assert normalized(" Ana Lopez ") == "ana lopez"
    assert normalized("ana lopez") != normalized("analopez")


@pytest.mark.parametrize(
    ("typed", "sent"),
    [
        (" ana. lopez@example.com ", "ana.lopez@example.com"),
        (" ana lopez ", "ana lopez"),
        ("analopez", "analopez"),
    ],
)
def test_the_sign_in_field_cleans_an_address_and_only_trims_a_username(typed, sent):
    assert sign_in_name(typed) == sent
