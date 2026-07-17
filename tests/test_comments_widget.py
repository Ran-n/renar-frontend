#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 17:07:52.766706
Revised: 2026/07/12 17:08:26.297770

Tests for the comments widget's pure helpers: collecting every author's
avatar path across a nested reply tree (used to prefetch them in parallel).
"""

from views.title.comments_widget import _avatar_paths


def test_avatar_paths_flat_thread():
    cms = [{"avatar": "/images/a"}, {"avatar": "/images/b"}]
    assert sorted(p for p in _avatar_paths(cms) if p) == ["/images/a", "/images/b"]


def test_avatar_paths_includes_nested_replies():
    cms = [
        {
            "avatar": "/images/a",
            "replies": [
                {"avatar": "/images/b", "replies": [{"avatar": "/images/c"}]},
            ],
        }
    ]
    assert sorted(p for p in _avatar_paths(cms) if p) == ["/images/a", "/images/b", "/images/c"]


def test_avatar_paths_tolerates_missing_avatar_and_replies():
    cms = [{"replies": None}, {"avatar": None}]
    assert [p for p in _avatar_paths(cms) if p] == []


def test_avatar_paths_empty_thread():
    assert _avatar_paths([]) == []
