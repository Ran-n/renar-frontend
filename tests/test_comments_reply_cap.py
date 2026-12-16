#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:43:26.744790
Revised: 2026/12/14 18:44:06.459311

The server caps the replies on one comment page at 1,000 (THREAD_REPLY_CAP) and
nests replies at most 8 levels deep (MAX_REPLY_DEPTH). A thread at exactly that
size must still open and show every reply it was sent, without recursion trouble.
"""

import asyncio

import test_comments_widget as comments_tests

REPLY_CAP = 1000
MAX_REPLY_DEPTH = 8


def test_a_comment_with_exactly_the_reply_cap_opens_and_shows_every_reply():
    replies = [comments_tests.make_comment(id=10 + i, parent_id=1, text=f"r{i}") for i in range(REPLY_CAP)]
    section, _api, _notify = comments_tests.build(comments_tests.make_comment(id=1, replies=replies))
    body = section.controls[1].content.controls[0].content.controls[1]
    toggle = body.controls[4]
    label = toggle.content.controls[1]
    assert label.value == "1000 replies"

    asyncio.run(toggle.on_click(None))

    replies_col = body.controls[5]
    assert replies_col.visible is True
    assert len(replies_col.controls) == REPLY_CAP
    assert label.value == "Hide replies"


def test_a_reply_chain_at_the_depth_limit_renders_to_the_deepest_reply():
    chain = comments_tests.make_comment(id=MAX_REPLY_DEPTH, text="deepest")
    for comment_id in range(MAX_REPLY_DEPTH - 1, 0, -1):
        chain = comments_tests.make_comment(id=comment_id, replies=[chain])
    section, _api, _notify = comments_tests.build(chain)
    assert "deepest" in comments_tests._all_text_values(section)
