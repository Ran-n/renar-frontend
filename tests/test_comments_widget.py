#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 20:30:00.000000
Revised: 2026/08/25 14:04:52.077751

Unit tests for the own-comment "more" menu in views/title/comments_widget.py
— covers the rework from a single-item PopupMenuButton into a direct delete
IconButton (see docs/design-decisions.md), and the delete action's success/
error wiring through run_action. Builds the real widget tree with a fake
Page (synchronous run_thread, no real Flutter runtime) and a MagicMock
ApiClient instead of a live backend — see
tests/integration/test_e2e_comments.py for the equivalent real-browser
coverage of the same flow end to end.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from api_client import ApiClient, ApiError
from views.title.comments_widget import build_comments


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    # run_action/build_comments hand work to page.run_thread expecting it to
    # execute off the UI thread; running it inline keeps the test synchronous
    # and deterministic instead of racing a real background thread.
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    return page


def make_comment(**overrides) -> dict:
    base = {
        "id": 1,
        "user_id": 1,
        "parent_id": None,
        "username": "alice",
        "avatar": None,
        "badge": None,
        "ring_color": None,
        "name_color": None,
        "background": None,
        "is_reviewer": False,
        "text": "hello",
        "created_at": "2026-08-21T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "liked_by_me": False,
        "disliked_by_me": False,
        "mine": False,
        "reported_by_me": False,
        "seen_by_author": False,
        "author_rating": None,
        "replies": [],
    }
    base.update(overrides)
    return base


def build(comment: dict):
    """Build the real comments section for a thread with exactly `comment`
    in it, backed by a MagicMock ApiClient (spec'd against the real class so
    a renamed/removed ApiClient method fails the test instead of silently
    returning a fresh Mock) and a fake synchronous Page."""
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.comments.return_value = [comment]
    notify = MagicMock()
    page = fake_page()
    section = build_comments(page, api, notify, "film", None, "Some Title")
    return section, api, notify


def more_menu_of(section: ft.Column):
    """Navigate the real control tree down to the own-comment/report
    "more" control: section -> comments Container -> comments_column ->
    first comment tile -> avatar+body Row -> body Column -> actions Row ->
    last control."""
    comments_column = section.controls[1].content
    tile = comments_column.controls[0]
    row = tile.content
    body_column = row.controls[1]
    actions_row = body_column.controls[2]
    return actions_row.controls[-1]


def author_controls_of(section: ft.Column) -> list:
    """The username_controls() list (username text + any badge icons) for
    the first comment tile — same navigation as more_menu_of but stopping
    at the first header_row control instead of the last."""
    comments_column = section.controls[1].content
    tile = comments_column.controls[0]
    row = tile.content
    body_column = row.controls[1]
    header_row = body_column.controls[0]
    author_container = header_row.controls[0]
    return author_container.content.controls


class TestReviewerBadge:
    def test_reviewer_gets_badge_icon_next_to_username(self):
        section, _api, _notify = build(make_comment(is_reviewer=True))
        controls = author_controls_of(section)
        assert len(controls) == 2
        assert controls[1].tooltip == "Reviewer"

    def test_non_reviewer_gets_no_badge_icon(self):
        section, _api, _notify = build(make_comment(is_reviewer=False))
        controls = author_controls_of(section)
        assert len(controls) == 1


class TestOwnCommentMenu:
    def test_own_comment_gets_a_direct_delete_icon_button(self):
        section, _api, _notify = build(make_comment(mine=True))
        menu = more_menu_of(section)
        assert isinstance(menu, ft.IconButton)
        assert not isinstance(menu, ft.PopupMenuButton)
        assert menu.icon == ft.Icons.DELETE_OUTLINE

    def test_own_comment_delete_button_is_error_colored_with_a_tooltip(self):
        section, _api, _notify = build(make_comment(mine=True))
        menu = more_menu_of(section)
        assert menu.icon_color == ft.Colors.ERROR
        assert menu.tooltip == "Delete"

    def test_other_users_comment_still_gets_a_report_popup(self):
        section, _api, _notify = build(make_comment(mine=False, reported_by_me=False))
        menu = more_menu_of(section)
        assert isinstance(menu, ft.PopupMenuButton)
        assert menu.icon == ft.Icons.MORE_VERT
        assert menu.icon_color == ft.Colors.ON_SURFACE_VARIANT
        assert len(menu.items) == 1
        assert menu.items[0].content.value == "Report"

    def test_already_reported_comment_shows_unreport_in_error_color(self):
        section, _api, _notify = build(make_comment(mine=False, reported_by_me=True))
        menu = more_menu_of(section)
        assert menu.icon_color == ft.Colors.ERROR
        assert menu.items[0].content.value == "Unreport"


class TestDeleteAction:
    def test_clicking_delete_calls_delete_comment_with_the_right_id(self):
        section, api, notify = build(make_comment(mine=True, id=42))
        more_menu_of(section).on_click(None)
        api.delete_comment.assert_called_once_with(42)
        notify.assert_not_called()

    def test_successful_delete_reloads_the_thread(self):
        section, api, _notify = build(make_comment(mine=True, id=42))
        assert api.comments.call_count == 1  # the initial background load
        more_menu_of(section).on_click(None)
        assert api.comments.call_count == 2  # delete's on_success reload

    def test_failed_delete_notifies_the_error_instead_of_reloading(self):
        section, api, notify = build(make_comment(mine=True, id=42))
        api.delete_comment.side_effect = ApiError(500, "boom")
        more_menu_of(section).on_click(None)
        notify.assert_called_once_with("boom", error=True)
        assert api.comments.call_count == 1  # no reload after a failed delete
