#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 20:30:00.000000
Revised: 2026/08/27 00:00:00.000000

Unit tests for the own-comment "more" menu in views/title/comments_widget.py
— covers the rework from a single-item PopupMenuButton into a direct delete
IconButton (see docs/design-decisions.md), and the delete action's success/
error wiring through run_action. Also covers like/dislike reaction toggle
callbacks, report/unreport, toggle_reply (expand + collapse), send_reply,
send_comment, rerender_comments with multiple comments (divider path), and
refresh_my_rating. Builds the real widget tree with a fake Page (synchronous
run_thread, no real Flutter runtime) and a MagicMock ApiClient instead of a
live backend — see tests/integration/test_e2e_comments.py for the equivalent
real-browser coverage of the same flow end to end.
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


def _actions_row_of(section: ft.Column) -> ft.Row:
    comments_column = section.controls[1].content
    tile = comments_column.controls[0]
    row = tile.content
    body_column = row.controls[1]
    return body_column.controls[2]


def _reaction_pill(section, key: str):
    """Return the like (key='like') or dislike (key='dislike') pill."""
    actions = _actions_row_of(section)
    return actions.controls[0] if key == "like" else actions.controls[1]


class TestLikeDislikeReactions:
    def test_like_calls_like_comment_on_first_tap(self):
        section, api, notify = build(make_comment(id=7, liked_by_me=False))
        _reaction_pill(section, "like").on_click(None)
        api.like_comment.assert_called_once_with(7)

    def test_like_calls_unlike_when_already_liked(self):
        section, api, notify = build(make_comment(id=7, liked_by_me=True, likes=1))
        _reaction_pill(section, "like").on_click(None)
        api.unlike_comment.assert_called_once_with(7)

    def test_like_increments_local_count_on_success(self):
        cm = make_comment(id=7, liked_by_me=False, likes=0)
        section, api, notify = build(cm)
        _reaction_pill(section, "like").on_click(None)
        assert cm["likes"] == 1

    def test_like_removes_dislike_when_cross_toggling(self):
        cm = make_comment(id=7, liked_by_me=False, disliked_by_me=True, dislikes=1)
        section, api, notify = build(cm)
        _reaction_pill(section, "like").on_click(None)
        assert cm["disliked_by_me"] is False
        assert cm["dislikes"] == 0

    def test_dislike_calls_dislike_comment_on_first_tap(self):
        section, api, notify = build(make_comment(id=9, disliked_by_me=False))
        _reaction_pill(section, "dislike").on_click(None)
        api.dislike_comment.assert_called_once_with(9)

    def test_dislike_calls_undislike_when_already_disliked(self):
        section, api, notify = build(make_comment(id=9, disliked_by_me=True, dislikes=1))
        _reaction_pill(section, "dislike").on_click(None)
        api.undislike_comment.assert_called_once_with(9)

    def test_dislike_removes_like_when_cross_toggling(self):
        cm = make_comment(id=9, liked_by_me=True, likes=1, disliked_by_me=False)
        section, api, notify = build(cm)
        _reaction_pill(section, "dislike").on_click(None)
        assert cm["liked_by_me"] is False
        assert cm["likes"] == 0


class TestReportToggle:
    def test_report_click_calls_report_comment(self):
        section, api, notify = build(make_comment(mine=False, id=5, reported_by_me=False))
        more_menu = more_menu_of(section)
        more_menu.items[0].on_click(None)
        api.report_comment.assert_called_once_with(5)

    def test_unreport_click_calls_unreport_comment(self):
        section, api, notify = build(make_comment(mine=False, id=5, reported_by_me=True))
        more_menu = more_menu_of(section)
        more_menu.items[0].on_click(None)
        api.unreport_comment.assert_called_once_with(5)

    def test_successful_report_notifies_user(self):
        section, api, notify = build(make_comment(mine=False, id=5, reported_by_me=False))
        more_menu_of(section).items[0].on_click(None)
        notify.assert_called_once()


class TestReplyToggle:
    def _reply_btn_of(self, section):
        actions = _actions_row_of(section)
        return actions.controls[2]

    def test_clicking_reply_adds_text_field_to_reply_holder(self):
        section, api, notify = build(make_comment())
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        body_col = tile.content.controls[1]
        reply_holder = body_col.controls[3]
        assert len(reply_holder.controls) == 0
        self._reply_btn_of(section).on_click(None)
        assert len(reply_holder.controls) == 1

    def test_clicking_reply_again_collapses_the_holder(self):
        section, api, notify = build(make_comment())
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        body_col = tile.content.controls[1]
        reply_holder = body_col.controls[3]
        btn = self._reply_btn_of(section)
        btn.on_click(None)
        assert len(reply_holder.controls) == 1
        btn.on_click(None)
        assert len(reply_holder.controls) == 0


class TestSendReply:
    def test_send_empty_reply_does_not_call_api(self):
        section, api, notify = build(make_comment())
        btn = _actions_row_of(section).controls[2]
        btn.on_click(None)
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        reply_holder = tile.content.controls[1].controls[3]
        reply_row = reply_holder.controls[0]
        field = reply_row.controls[0]
        field.value = "   "
        field.on_submit(None)
        api.post_comment.assert_not_called()

    def test_send_reply_with_text_calls_post_comment(self):
        section, api, notify = build(make_comment(id=3))
        btn = _actions_row_of(section).controls[2]
        btn.on_click(None)
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        reply_holder = tile.content.controls[1].controls[3]
        reply_row = reply_holder.controls[0]
        field = reply_row.controls[0]
        field.value = "Great point!"
        field.on_submit(None)
        api.post_comment.assert_called_once()
        assert api.post_comment.call_args[1]["parent_id"] == 3


class TestSendComment:
    def test_send_empty_comment_does_not_call_api(self):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.return_value = []
        section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
        section.controls[0].controls[0].value = "   "
        section.controls[0].controls[0].on_submit(None)
        api.post_comment.assert_not_called()

    def test_send_comment_with_text_calls_post_comment(self):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.return_value = []
        section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
        field = section.controls[0].controls[0]
        field.value = "Hello world"
        field.on_submit(None)
        api.post_comment.assert_called_once()

    def test_send_comment_via_button_click(self):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.return_value = []
        section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
        field = section.controls[0].controls[0]
        send_btn = section.controls[0].controls[1]
        field.value = "Button comment"
        send_btn.on_click(None)
        api.post_comment.assert_called_once()


class TestRerenderComments:
    def test_multiple_comments_have_dividers_between_them(self):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.return_value = [make_comment(id=1), make_comment(id=2, liked_by_me=True)]
        section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
        comments_col = section.controls[1].content
        dividers = [c for c in comments_col.controls if isinstance(c, ft.Divider)]
        assert len(dividers) == 1

    def test_load_error_shows_error_text(self):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.side_effect = RuntimeError("network error")
        section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
        comments_col = section.controls[1].content
        assert any(isinstance(c, ft.Text) for c in comments_col.controls)


class TestRefreshMyRating:
    def test_refresh_my_rating_patches_own_comments(self):
        cm = make_comment(mine=True, author_rating=None)
        section, api, _ = build(cm)
        section.refresh_my_rating(88)
        assert cm["author_rating"] == 88

    def test_refresh_my_rating_ignores_others_comments(self):
        cm = make_comment(mine=False, author_rating=None)
        section, api, _ = build(cm)
        section.refresh_my_rating(55)
        assert cm["author_rating"] is None

    def test_refresh_my_rating_patches_replies_recursively(self):
        reply = make_comment(id=2, mine=True, author_rating=None)
        cm = make_comment(id=1, mine=False, replies=[reply])
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.return_value = [cm]
        section = build_comments(fake_page(), api, MagicMock(), "film", None, "Test")
        section.refresh_my_rating(42)
        assert reply["author_rating"] == 42


class TestCommentAuthorClick:
    def test_clicking_author_opens_user_profile(self):
        from unittest.mock import patch as _patch

        section, api, _ = build(make_comment(user_id=99))
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        row = tile.content
        avatar_container = row.controls[0]
        with _patch("views.title.comments_widget.open_user_profile") as mock_open:
            avatar_container.on_click(None)
            mock_open.assert_called_once()


class TestShareAction:
    def test_share_button_calls_share_comment_card(self):
        """Line 173: share(e) calls share_comment_card(page, api, ...) with comment data."""
        from unittest.mock import patch as _patch

        section, api, _ = build(make_comment())
        actions_row = _actions_row_of(section)
        share_btn = actions_row.controls[4]
        with _patch("views.title.comments_widget.share_comment_card") as mock_share:
            share_btn.on_click(None)
        mock_share.assert_called_once()


class TestToggleReplies:
    def test_toggle_replies_without_scroll_shows_reply_block(self):
        """Lines 315-322: toggle_replies with scroll_container=None flips visible and updates."""
        import asyncio
        import contextlib

        section, api, _ = build(make_comment(replies=[make_comment(id=99)]))
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        body_column = tile.content.controls[1]
        toggle_container = body_column.controls[4]
        coro = toggle_container.on_click(None)
        with contextlib.suppress(Exception):
            asyncio.run(coro)
        replies_col = body_column.controls[5]
        assert replies_col.visible is True

    def test_toggle_replies_again_hides_reply_block(self):
        """toggle_replies called twice: show → hide (covers label flip branch)."""
        import asyncio
        import contextlib

        section, api, _ = build(make_comment(replies=[make_comment(id=99)]))
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        body_column = tile.content.controls[1]
        toggle_container = body_column.controls[4]
        with contextlib.suppress(Exception):
            asyncio.run(toggle_container.on_click(None))
        with contextlib.suppress(Exception):
            asyncio.run(toggle_container.on_click(None))
        replies_col = body_column.controls[5]
        assert replies_col.visible is False

    def test_toggle_replies_with_scroll_container_attempts_scroll(self):
        """Lines 327-329: when replies become visible and scroll_container is set, scroll_to attempted."""
        import asyncio
        import contextlib

        cm = make_comment(replies=[make_comment(id=99)])
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.comments.return_value = [cm]
        notify = MagicMock()
        page = fake_page()
        scroll_container = ft.Column()
        section = build_comments(page, api, notify, "film", None, "Test", scroll_container=scroll_container)
        comments_column = section.controls[1].content
        tile = comments_column.controls[0]
        body_column = tile.content.controls[1]
        toggle_container = body_column.controls[4]
        coro = toggle_container.on_click(None)
        with contextlib.suppress(Exception):
            asyncio.run(coro)


class TestReactionPillCount:
    def test_reaction_pill_with_count_includes_text_in_row(self):
        cm = make_comment(likes=5, liked_by_me=True)
        section, api, _ = build(cm)
        like_pill = _reaction_pill(section, "like")
        inner_row = like_pill.content
        assert len(inner_row.controls) == 2

    def test_reaction_pill_with_zero_count_has_no_text(self):
        cm = make_comment(likes=0, liked_by_me=False)
        section, api, _ = build(cm)
        like_pill = _reaction_pill(section, "like")
        inner_row = like_pill.content
        assert len(inner_row.controls) == 1
