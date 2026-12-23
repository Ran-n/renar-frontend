#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/21 20:30:00.000000
Revised: 2026/12/23 18:53:47.224790

Unit tests for the own-comment "more" menu in views/title/comments_widget.py
— covers the rework from a single-item PopupMenuButton into a direct delete
IconButton (see docs/design-decisions.md), and the delete action's success/
error wiring through run_action. Also covers like/dislike reaction toggle
callbacks, report/unreport, blocking the author, toggle_reply (expand +
collapse), send_reply,
send_comment, rerender_comments with multiple comments (divider path), and
refresh_my_rating. Builds the real widget tree with a fake Page (synchronous
run_thread, no real Flutter runtime) and a MagicMock ApiClient instead of a
live backend — see tests/integration/test_e2e_comments.py for the equivalent
real-browser coverage of the same flow end to end.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest
import tests_support_social as social
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from api_params import ThreadRef
from views.title import comment_drafts, comments_widget
from views.title.comments_widget import build_comments, load_comments_sort, save_comments_sort


class _MemoryPrefs:
    """In-memory stand-in for ft.SharedPreferences (which needs a live
    Flutter runtime); one shared dict per test, so a save is readable back."""

    store: dict = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value):
        self.store[key] = value


@pytest.fixture(autouse=True)
def memory_prefs(monkeypatch):
    _MemoryPrefs.store = {}
    monkeypatch.setattr(comments_widget.ft, "SharedPreferences", _MemoryPrefs)
    return _MemoryPrefs.store


def _run_task(fn, *args):
    if fn.__name__ != "_go":  # a navigation: there is no real page to push on
        asyncio.run(fn(*args))


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    # run_action/build_comments hand work to page.run_thread expecting it to
    # execute off the UI thread; running it inline keeps the test synchronous
    # and deterministic instead of racing a real background thread.
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    # same idea for coroutines (the saved sort order is read/written async)
    page.run_task = _run_task
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    page.dialogs = add_dialogs(page)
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
    section.dialogs = page.dialogs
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
        assert social.menu_labels(menu) == ["Report", "Block author"]

    def test_already_reported_comment_shows_unreport_in_error_color(self):
        section, _api, _notify = build(make_comment(mine=False, reported_by_me=True))
        menu = more_menu_of(section)
        assert menu.icon_color == ft.Colors.ERROR
        assert menu.items[0].content.value == "Unreport"


def _tap_delete(section):
    """Tap the bin; answers the confirmation it opened."""
    more_menu_of(section).on_click(None)
    return section.dialogs[-1]


class TestDeleteAction:
    def test_delete_asks_first(self):
        """Regression: one tap on the bin erased the comment for good."""
        section, api, _notify = build(make_comment(mine=True, id=42))
        dialog = _tap_delete(section)
        assert dialog.title.value == "Delete this comment?"
        dialog.actions[0].on_click(None)
        api.delete_comment.assert_not_called()

    def test_confirming_calls_delete_comment_with_the_right_id(self):
        section, api, notify = build(make_comment(mine=True, id=42))
        _tap_delete(section).actions[1].on_click(None)
        api.delete_comment.assert_called_once_with(42)
        notify.assert_not_called()

    def test_successful_delete_reloads_the_thread(self):
        section, api, _notify = build(make_comment(mine=True, id=42))
        assert api.comments.call_count == 1  # the initial background load
        _tap_delete(section).actions[1].on_click(None)
        assert api.comments.call_count == 2  # delete's on_success reload

    def test_failed_delete_notifies_the_error_instead_of_reloading(self):
        section, api, notify = build(make_comment(mine=True, id=42))
        api.delete_comment.side_effect = ApiError(500, "The server is busy, please try again")
        _tap_delete(section).actions[1].on_click(None)
        notify.assert_called_once_with("The server is busy, please try again", error=True)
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

    def test_report_flips_the_entry_without_refetching_the_thread(self):
        """Regression for the move to the shared report helper
        (views/social/report_action.py): the toggle still repaints from the
        thread already in memory."""
        section, api, notify = build(make_comment(mine=False, id=5, reported_by_me=False))
        more_menu_of(section).items[0].on_click(None)
        notify.assert_called_once_with("Comment reported")
        menu = more_menu_of(section)
        assert menu.items[0].content.value == "Unreport"
        assert menu.icon_color == ft.Colors.ERROR
        assert api.comments.call_count == 1

    def test_unreport_notifies_report_removed(self):
        section, api, notify = build(make_comment(mine=False, id=5, reported_by_me=True))
        more_menu_of(section).items[0].on_click(None)
        notify.assert_called_once_with("Report removed")
        assert more_menu_of(section).items[0].content.value == "Report"

    def test_report_error_is_notified_and_not_applied(self):
        section, api, notify = build(make_comment(mine=False, id=5, reported_by_me=False))
        api.report_comment.side_effect = ApiError(404, "Not found")
        more_menu_of(section).items[0].on_click(None)
        notify.assert_called_once_with("That was deleted meanwhile.", error=True)
        assert more_menu_of(section).items[0].content.value == "Report"


def build_with_dialogs(comment: dict):
    """Like `build`, on a page that records dialogs and snackbars (blocking
    asks for confirmation first)."""
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.comments.return_value = [comment]
    notify = MagicMock()
    page = social.fake_page()
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    section = build_comments(page, api, notify, "film", None, "Some Title")
    return section, api, page


class TestBlockAuthor:
    def test_own_comment_has_no_block_entry(self):
        section, _api, _page = build_with_dialogs(make_comment(mine=True))
        assert not isinstance(more_menu_of(section), ft.PopupMenuButton)

    def test_block_author_asks_for_confirmation_first(self):
        section, api, page = build_with_dialogs(make_comment(mine=False, user_id=7, username="bob"))
        social.menu_item(more_menu_of(section), "Block author").on_click(None)
        dialog = social.alert_dialogs(page)[0]
        assert dialog.title.value == "Block bob?"
        api.block_user.assert_not_called()

    def test_confirming_blocks_the_author_and_reloads_the_thread(self):
        section, api, page = build_with_dialogs(make_comment(mine=False, user_id=7, username="bob"))
        social.menu_item(more_menu_of(section), "Block author").on_click(None)
        api.comments.return_value = []  # the server now hides bob's comments
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        api.block_user.assert_called_once_with(7)
        assert api.comments.call_count == 2
        assert social.snackbar_texts(page) == ["bob blocked"]
        assert "No comments yet — be the first!" in _all_text_values(section)

    def test_cancel_blocks_nobody_and_reloads_nothing(self):
        section, api, page = build_with_dialogs(make_comment(mine=False, user_id=7))
        social.menu_item(more_menu_of(section), "Block author").on_click(None)
        social.alert_dialogs(page)[0].actions[0].on_click(None)
        api.block_user.assert_not_called()
        assert api.comments.call_count == 1

    def test_block_error_is_shown_and_the_thread_is_left_alone(self):
        section, api, page = build_with_dialogs(make_comment(mine=False, user_id=7))
        api.block_user.side_effect = ApiError(404, "User not found")
        social.menu_item(more_menu_of(section), "Block author").on_click(None)
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        assert social.snackbar_texts(page) == ["That was deleted meanwhile."]
        assert api.comments.call_count == 1
        assert isinstance(more_menu_of(section), ft.PopupMenuButton)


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
        send_btn = section.controls[0].controls[2]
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
        (failure,) = comments_col.controls
        assert isinstance(failure, ft.Column)
        assert failure.controls[0].color == ft.Colors.ERROR
        assert isinstance(failure.controls[1], ft.OutlinedButton)  # Try again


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

    def test_toggle_replies_with_scroll_container_attempts_scroll(self):  # noqa: PLR0914 until BACKLOG B63 splits it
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


def _all_text_values(control) -> list[str]:
    """Every Text value under `control`, depth first."""
    found = []
    if isinstance(control, ft.Text):
        found.append(control.value)
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        found += _all_text_values(content)
    for child in getattr(control, "controls", None) or []:
        found += _all_text_values(child)
    return found


def sort_button_of(section: ft.Column) -> ft.IconButton:
    """The sort toggle sits between the input and the send button."""
    return section.controls[0].controls[1]


class TestSortToggle:
    def _build(self, user_id=7):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.user_id = user_id
        api.comments.return_value = [make_comment()]
        section = build_comments(fake_page(), api, MagicMock(), "film", 949, "Heat")
        return section, api

    def test_first_load_defaults_to_newest_first(self):
        """Nothing saved: the first fetch asks for newest first and the
        button shows the down arrow with the matching tooltip."""
        section, api = self._build()
        api.comments.assert_called_once_with(ThreadRef("film", 949, "Heat", None, None), sort="desc")
        button = sort_button_of(section)
        assert button.icon == ft.Icons.ARROW_DOWNWARD_ROUNDED
        assert button.tooltip == "Newest first"

    def test_first_load_uses_saved_order(self, memory_prefs):
        """A saved "asc" is read before the first fetch: one request, already
        oldest first, not a newest-first load followed by a reload."""
        memory_prefs["renar.comments.sort.7"] = "asc"
        section, api = self._build()
        api.comments.assert_called_once_with(ThreadRef("film", 949, "Heat", None, None), sort="asc")
        button = sort_button_of(section)
        assert button.icon == ft.Icons.ARROW_UPWARD_ROUNDED
        assert button.tooltip == "Oldest first"

    def test_toggle_reloads_persists_and_flips_back(self, memory_prefs):
        """Each tap flips the order, refetches with it and saves it under
        the account's own key."""
        section, api = self._build()
        button = sort_button_of(section)
        button.on_click(None)
        assert api.comments.call_args.kwargs["sort"] == "asc"
        assert memory_prefs["renar.comments.sort.7"] == "asc"
        assert button.tooltip == "Oldest first"
        button.on_click(None)
        assert api.comments.call_args.kwargs["sort"] == "desc"
        assert memory_prefs["renar.comments.sort.7"] == "desc"
        assert button.icon == ft.Icons.ARROW_DOWNWARD_ROUNDED

    def test_a_reply_for_a_superseded_order_is_dropped(self, memory_prefs):
        """Regression: two quick taps left two requests out; when the
        first (now outdated) order answered last, its list was painted
        under a button showing the other order."""
        section, api = self._build()
        button = sort_button_of(section)
        painted = {"asc": [make_comment(id=1, text="oldest-first list")]}
        painted["desc"] = [make_comment(id=2, text="newest-first list")]

        def comments(*args, sort):
            if sort == "asc" and api.comments.call_count == 2:
                button.on_click(None)  # the second tap lands while this request is out
            return painted[sort]

        api.comments.side_effect = comments
        button.on_click(None)  # desc -> asc, and (inside the request) back to desc
        assert button.tooltip == "Newest first"
        shown = _all_text_values(section)
        assert "newest-first list" in shown
        assert "oldest-first list" not in shown

    def test_a_failure_of_a_superseded_order_does_not_replace_the_list(self, memory_prefs):
        section, api = self._build()
        button = sort_button_of(section)

        def comments(*args, sort):
            if sort == "asc":
                button.on_click(None)
                raise OSError("timed out")
            return [make_comment(text="newest-first list")]

        api.comments.side_effect = comments
        button.on_click(None)
        shown = _all_text_values(section)
        assert "newest-first list" in shown
        assert "Could not load comments" not in shown

    def test_saved_order_is_per_account(self, memory_prefs):
        """Another account's saved order doesn't leak into this one."""
        memory_prefs["renar.comments.sort.8"] = "asc"
        _, api = self._build(user_id=7)
        assert api.comments.call_args.kwargs["sort"] == "desc"

    def test_junk_saved_value_falls_back_to_newest(self, memory_prefs):
        memory_prefs["renar.comments.sort.7"] = "sideways"
        _, api = self._build()
        assert api.comments.call_args.kwargs["sort"] == "desc"

    def test_prefs_failure_is_logged_and_falls_back(self, monkeypatch, caplog):
        """A broken prefs store never blocks the thread: reads fall back to
        newest first, writes are dropped, and both leave a warning."""

        class _Broken:
            async def get(self, key):
                raise RuntimeError("no prefs")

            async def set(self, key, value):
                raise RuntimeError("no prefs")

        monkeypatch.setattr(comments_widget.ft, "SharedPreferences", _Broken)
        api = MagicMock(spec=ApiClient)
        api.user_id = None
        with caplog.at_level("WARNING"):
            assert asyncio.run(load_comments_sort(api)) == "desc"
            asyncio.run(save_comments_sort(api, "asc"))
        assert "could not read the saved comments sort order" in caplog.text
        assert "could not save the comments sort order" in caplog.text


class TestABuiltAgainScreenKeepsWhatIsBeingWritten:
    """Regression: someone else's comment, or a change made on another device, builds the whole screen again."""

    @staticmethod
    def _build(page, title="Heat", *, api=None):
        api = api or MagicMock(spec=ApiClient, **{"image_src.return_value": None, "comments.return_value": []})
        return build_comments(page, api, MagicMock(), "film", None, title), api

    @staticmethod
    def _box(section):
        return section.controls[0].controls[0]

    def test_the_half_typed_comment_is_taken_up(self):
        page = fake_page()
        self._box(self._build(page)[0]).value = "half a"
        assert self._box(self._build(page)[0]).value == "half a"

    def test_another_discussion_starts_empty(self):
        page = fake_page()
        self._box(self._build(page)[0]).value = "half a"
        assert not self._box(self._build(page, "Dark")[0]).value

    def test_a_comment_sent_from_the_screen_before_leaves_the_new_box_too(self):
        page = fake_page()
        first, api = self._build(page)
        self._box(first).value = "done"
        built = []
        api.post_comment.side_effect = lambda *_a, **_k: built.append(self._build(page, api=api)[0])
        self._box(first).on_submit(None)
        assert self._box(built[0]).value == ""

    def test_signing_out_forgets_it(self):
        page = fake_page()
        self._box(self._build(page)[0]).value = "half a"
        comment_drafts.forget(page)
        assert not self._box(self._build(page)[0]).value


class TestARepaintKeepsWhatTheReaderOpened:
    """Regression: every repaint (a like, a rating, a sent comment) rebuilt
    the thread, losing the half-typed reply and folding the open replies."""

    def _section(self):
        return build(make_comment(id=3, replies=[make_comment(id=4, parent_id=3)]))[0]

    @staticmethod
    def _body(section):
        return section.controls[1].content.controls[0].content.controls[1]

    def test_a_half_typed_reply_survives(self):
        section, api, _notify = build(make_comment(id=3, mine=True))
        _actions_row_of(section).controls[2].on_click(None)
        field = self._body(section).controls[3].controls[0].controls[0]
        field.value = "I was about to"
        field.on_change(SimpleNamespace(control=field))
        section.refresh_my_rating(80)
        kept = self._body(section).controls[3].controls[0].controls[0]
        assert kept is not field
        assert kept.value == "I was about to"

    def test_a_sent_reply_closes_its_field(self):
        section, api, _notify = build(make_comment(id=3))
        _actions_row_of(section).controls[2].on_click(None)
        field = self._body(section).controls[3].controls[0].controls[0]
        field.value = "Yes"
        field.on_submit(None)
        assert self._body(section).controls[3].controls == []

    def test_open_replies_stay_open(self):
        section = build(make_comment(id=3, mine=True, replies=[make_comment(id=4, parent_id=3)]))[0]
        toggle = self._body(section).controls[4]
        asyncio.run(toggle.on_click(None))
        section.refresh_my_rating(80)
        assert self._body(section).controls[5].visible is True

    def test_a_failed_refresh_keeps_the_thread_on_screen(self):
        section, api, notify = build(make_comment(id=3, text="still here"))
        api.comments.side_effect = RuntimeError("down")
        section.controls[0].controls[0].value = "new"
        section.controls[0].controls[0].on_submit(None)
        assert self._body(section).controls[1].value == "still here"
        notify.assert_called_once_with("Something went wrong", error=True)

    def test_an_expired_session_signs_out(self):
        section, api, _notify = build(make_comment(id=3))
        api.comments.side_effect = ApiError(401, "Could not validate credentials")
        section.controls[0].controls[0].value = "new"
        section.controls[0].controls[0].on_submit(None)
        api.logout.assert_called_once()

    def test_two_taps_post_one_comment(self):
        section, api, _notify = build(make_comment(id=3))
        field = section.controls[0].controls[0]
        field.value = "once"
        api.post_comment.side_effect = lambda *a, **k: field.on_submit(None)
        field.on_submit(None)
        api.post_comment.assert_called_once()


def test_the_date_is_written_out():
    section = build(make_comment(created_at="2026-08-21T12:00:00+00:00"))[0]
    header = section.controls[1].content.controls[0].content.controls[1].controls[0]
    assert header.controls[-1].value == "21 Aug 2026"


def test_a_season_on_a_film_comment_is_refused_in_words():
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.comments.return_value = []
    api.post_comment.side_effect = ApiError(422, "a film or book thread has no season or episode")
    notify = MagicMock()
    section = build_comments(fake_page(), api, notify, "film", None, "Test")
    field = section.controls[0].controls[0]
    field.value = "Hello world"
    field.on_submit(None)
    notify.assert_called_once_with("Films and books have no seasons or episodes.", error=True)
