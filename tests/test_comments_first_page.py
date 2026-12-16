#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:11:11.926530
Revised: 2026/12/14 18:12:12.193866

The comments' paging when the first page changes. A long thread is paged by server offset: a comment posted at the top
shifts every later page by one, so the pages already loaded can't be kept beside the fresh first page. They are dropped,
and the next page is asked from the end of the fresh first page (no comment is skipped).
"""

from unittest.mock import MagicMock

import flet as ft
from test_comments_widget import fake_page, make_comment

from api_client import COMMENT_PAGE_SIZE, ApiClient
from views.title.comments_widget import build_comments


def _find_button(control, label: str) -> ft.TextButton | None:
    if isinstance(control, ft.TextButton):
        text = control.content.value if isinstance(control.content, ft.Text) else control.content
        if text == label:
            return control
    for child in [*(getattr(control, "controls", None) or []), getattr(control, "content", None)]:
        found = _find_button(child, label) if child is not None else None
        if found is not None:
            return found
    return None


def _long_thread(server: list[dict]) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None

    def comments(thread, sort="desc", offset=0):
        return [dict(cm) for cm in server[offset : offset + COMMENT_PAGE_SIZE]]

    api.comments.side_effect = comments
    api.post_comment.side_effect = lambda thread, text: server.insert(0, make_comment(id=999))
    return api


def test_a_post_on_a_long_thread_asks_the_next_page_from_the_end_of_the_fresh_first_page():
    server = [make_comment(id=i) for i in range(1, 151)]  # 150 top-level comments: two pages
    api = _long_thread(server)
    section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
    _find_button(section, "Load more comments").on_click(None)  # the second page is loaded
    section.controls[0].controls[0].value = "a new comment"
    section.controls[0].controls[2].on_click(None)  # posted: the first page now starts with it
    api.comments.reset_mock()
    _find_button(section, "Load more comments").on_click(None)
    # the first page is now 999 and 1 to 99: the next page starts at offset 100, where comment 100 is
    assert api.comments.call_args.kwargs == {"sort": "desc", "offset": COMMENT_PAGE_SIZE}
