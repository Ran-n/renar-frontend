#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 12:39:47.208987
Revised: 2026/12/23 12:39:47.208987

A comment whose author deleted their account (views/title/comments_widget.py): the server
sends it without an author or text while other people's replies hang from it.
"""

import flet as ft
from test_comments_widget import build, make_comment, memory_prefs  # noqa: F401 the autouse fixture
from tests_support_authenticator import texts, walk


def _placeholder(**overrides) -> dict:
    return make_comment(user_id=None, username=None, text="", **overrides)


def test_it_says_deleted_and_offers_only_its_replies():
    section, _, _ = build(_placeholder(replies=[make_comment(id=2, user_id=2, username="bob", text="still here")]))
    shown = texts(section)
    assert "Deleted comment" in shown
    assert {"1 reply", "still here", "bob"} <= set(shown)
    assert "alice" not in shown
    menus = [c for c in walk(section) if isinstance(c, ft.PopupMenuButton)]
    assert len(menus) == 1  # bob's; the placeholder has none
    assert sum(isinstance(c, ft.Icon) and c.icon == ft.Icons.PERSON_OFF_OUTLINED for c in walk(section)) == 1


def test_a_placeholder_among_the_replies_keeps_the_thread_below_it():
    deep = make_comment(id=3, user_id=3, username="carol", text="deep")
    section, _, _ = build(make_comment(text="top", replies=[_placeholder(id=2, parent_id=1, replies=[deep])]))
    assert {"top", "Deleted comment", "deep"} <= set(texts(section))
