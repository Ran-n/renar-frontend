#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:31:44.589775
Revised: 2026/12/14 19:32:19.646199

A person's counts (saved titles, followers, following) as one line, each count in its own words, so every count agrees
with its number in every language ("1 gardado", "3 gardados") whatever the others are.
"""

from collections.abc import Callable

SEPARATOR = " · "


def _count(n: int, words: tuple[str, str], translate: Callable[[str], str]) -> str:
    """`words` is the (one, many) pair of keys."""
    one, many = words
    return translate(one) if n == 1 else translate(many).format(n=n)


def saved_text(n: int, translate: Callable[[str], str]) -> str:
    return _count(n, ("1 saved", "{n} saved"), translate)


def followers_text(n: int, translate: Callable[[str], str]) -> str:
    return _count(n, ("1 follower", "{n} followers"), translate)


def following_text(n: int, translate: Callable[[str], str]) -> str:
    return _count(n, ("1 following", "{n} following"), translate)


def search_row_counts(user: dict, translate: Callable[[str], str]) -> str:
    """A search or following row: saved titles, then followers."""
    return SEPARATOR.join([saved_text(user["items"], translate), followers_text(user["followers"], translate)])


def profile_counts(user: dict, translate: Callable[[str], str]) -> str:
    """A profile's header: followers, following, then saved titles."""
    return SEPARATOR.join([
        followers_text(user["followers"], translate),
        following_text(user["following"], translate),
        saved_text(user["items"], translate),
    ])
