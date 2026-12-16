#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:43:26.635650
Revised: 2026/12/14 19:20:01.385591

Comment pages after the first, through the real widget. A fake server keeps the
thread as one list and answers every page at its offset, so a delete, a block
or a post shifts the pages exactly as the API does. Each case checks that the
comment is gone (or present), that nothing is lost or shown twice, and that the
next page is asked from the right offset.
"""

import asyncio
from unittest.mock import MagicMock

import flet as ft
import test_comments_widget as comments_tests
import tests_support_social as social

from api_client import COMMENT_PAGE_SIZE, ApiClient
from views.title.comments_widget import build_comments

NEW_COMMENT_ID = 10_000
TOTAL = COMMENT_PAGE_SIZE + 5  # the first page and five more on page two


class _Server:
    """The thread's top-level comments, newest first, and the writes that change them."""

    def __init__(self, items: list[dict]):
        self.items = items
        self.offsets_asked: list[int] = []

    def comments(self, thread, sort="desc", offset=0):
        self.offsets_asked.append(offset)
        return self.items[offset : offset + COMMENT_PAGE_SIZE]

    def delete_comment(self, comment_id: int) -> None:
        self.items = [cm for cm in self.items if cm["id"] != comment_id]

    def block_user(self, user_id: int) -> None:
        self.items = [cm for cm in self.items if cm["user_id"] != user_id]

    def post_comment(self, thread, text: str, parent_id: int | None = None) -> None:
        if parent_id is None:
            self.items.insert(0, comments_tests.make_comment(id=NEW_COMMENT_ID, text=text))


def _thread() -> list[dict]:
    """TOTAL comments, c0 (newest) to c{TOTAL - 1}; c102 belongs to user 7 and is the viewer's own."""
    items = [comments_tests.make_comment(id=i, text=f"c{i}") for i in range(TOTAL)]
    items[102]["user_id"] = 7
    items[102]["mine"] = True
    return items


def _open(items: list[dict]):
    server = _Server(items)
    api = MagicMock(spec=ApiClient)
    api.token = None
    api.image_src.return_value = None
    api.user_id = 7
    api.comments.side_effect = server.comments
    api.delete_comment.side_effect = server.delete_comment
    api.block_user.side_effect = server.block_user
    api.post_comment.side_effect = server.post_comment
    page = social.fake_page()
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    section = build_comments(page, api, MagicMock(), "film", None, "Heat")
    return section, api, page, server


def _tiles(section) -> list[ft.Container]:
    return [c for c in section.controls[1].content.controls if isinstance(c, ft.Container)]


def _shown(section) -> list[str]:
    """The comment texts on screen, top to bottom."""
    return [tile.content.controls[1].controls[1].value for tile in _tiles(section)]


def _load_more(section) -> None:
    button = section.controls[1].content.controls[-1]
    assert isinstance(button, ft.TextButton), "no Load more button: the later page is gone for good"
    button.on_click(None)


def _open_page_two(items: list[dict]):
    section, api, page, server = _open(items)
    assert len(_shown(section)) == COMMENT_PAGE_SIZE
    _load_more(section)
    assert len(_shown(section)) == TOTAL
    return section, api, page, server


def _the_tile_text(section, text: str) -> ft.Container:
    return next(tile for tile in _tiles(section) if tile.content.controls[1].controls[1].value == text)


def _all_but(*gone: int) -> list[str]:
    return [f"c{i}" for i in range(TOTAL) if i not in gone]


def test_deleting_a_comment_on_page_two_drops_the_later_pages_and_asks_the_next_from_the_right_offset():
    section, api, page, server = _open_page_two(_thread())
    own_menu = _the_tile_text(section, "c102").content.controls[1].controls[2].controls[-1]
    own_menu.on_click(None)  # the bin asks first
    social.alert_dialogs(page)[-1].actions[1].on_click(None)
    api.delete_comment.assert_called_once_with(102)

    assert "c102" not in _shown(section)
    assert len(_shown(section)) == COMMENT_PAGE_SIZE  # the first page is unchanged; the later one is dropped
    _load_more(section)
    assert server.offsets_asked[-1] == COMMENT_PAGE_SIZE  # the server's page two now starts at the same place
    assert _shown(section) == _all_but(102)  # no comment lost, none shown twice


def test_blocking_an_author_on_page_two_drops_their_comment_and_keeps_every_other():
    items = _thread()
    items[102].update(mine=False, user_id=9, username="bob")  # someone else's comment, by bob
    section, api, page, server = _open_page_two(items)
    menu = _the_tile_text(section, "c102").content.controls[1].controls[2].controls[-1]
    social.menu_item(menu, "Block author").on_click(None)
    social.alert_dialogs(page)[-1].actions[1].on_click(None)
    api.block_user.assert_called_once_with(9)

    assert "c102" not in _shown(section)
    assert len(_shown(section)) == COMMENT_PAGE_SIZE
    _load_more(section)
    assert server.offsets_asked[-1] == COMMENT_PAGE_SIZE
    assert _shown(section) == _all_but(102)


def test_posting_a_comment_neither_loses_the_old_last_comment_nor_shows_one_twice():
    section, api, _page, server = _open_page_two(_thread())
    comment_input, _sort, send = section.controls[0].controls
    comment_input.value = "just posted"
    send.on_click(None)

    # the new comment is first, so the first page moved and the later pages are dropped
    assert _shown(section)[0] == "just posted"
    assert "c99" not in _shown(section)  # it is on page two now, not lost
    _load_more(section)
    assert server.offsets_asked[-1] == COMMENT_PAGE_SIZE
    assert _shown(section) == ["just posted", *_all_but()]  # TOTAL + 1 comments, each exactly once


def test_a_reply_keeps_the_later_pages_because_the_top_level_order_did_not_move():
    section, api, _page, server = _open_page_two(_thread())
    tile = _the_tile_text(section, "c0")
    reply_button = tile.content.controls[1].controls[2].controls[2]
    reply_button.on_click(None)
    field = tile.content.controls[1].controls[3].controls[0].controls[0]
    field.value = "thanks"
    field.on_submit(None)

    api.post_comment.assert_called_once()
    assert api.post_comment.call_args.kwargs["parent_id"] == 0
    assert server.offsets_asked.count(COMMENT_PAGE_SIZE) == 1  # page two was not asked again
    assert _shown(section) == _all_but()


def test_a_later_page_that_lands_after_a_reload_is_dropped():
    """Regression: a comment deleted while "Load more" was in flight came back when the old page landed."""
    items = _thread()
    items[0]["mine"] = True
    GONE = COMMENT_PAGE_SIZE + 2  # on page two
    section, api, page, server = _open(items)
    stale = items[COMMENT_PAGE_SIZE : COMMENT_PAGE_SIZE + COMMENT_PAGE_SIZE]  # page two as it was asked
    answer = server.comments

    def page_two_while_deleting(thread, sort="desc", offset=0):
        if offset != COMMENT_PAGE_SIZE:
            return answer(thread, sort=sort, offset=offset)
        server.delete_comment(GONE)  # someone else's delete lands first ...
        _the_tile_text(section, "c0").content.controls[1].controls[2].controls[-1].on_click(None)
        social.alert_dialogs(page)[-1].actions[1].on_click(None)  # ... then the viewer's own, which reloads
        return stale

    api.comments.side_effect = page_two_while_deleting
    _load_more(section)

    assert f"c{GONE}" not in _shown(section)
    assert _shown(section) == [f"c{i}" for i in range(1, COMMENT_PAGE_SIZE + 1)]  # the fresh first page only
