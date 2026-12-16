#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:14:53.006091
Revised: 2026/12/14 18:44:06.521566

Older comments, notifications, feed entries and profile titles load as the
user goes on: a full first page wires the next page (asked for at the
server's offset), a short one doesn't, a failed page keeps what is shown
and can be tried again, and a reloaded comment thread keeps the later pages only while the first page is unchanged.
"""

from unittest.mock import MagicMock, patch

import flet as ft
import httpx
import pytest
import test_blocked_users_view as blocked_tests
import test_comments_widget as comments_tests
import test_lists_view as lists_tests
import test_notifications_view as notifications_tests
import test_social_view as social_tests
import test_user_profile_view as profile_tests
from tests_support_social import fake_page as social_fake_page
from tests_support_social import make_api as social_make_api

from api_client import (
    BLOCKED_PAGE_SIZE,
    COMMENT_PAGE_SIZE,
    FEED_PAGE_SIZE,
    LIST_PAGE_SIZE,
    NOTIFICATION_PAGE_SIZE,
    USER_MEDIA_PAGE_SIZE,
    ApiClient,
)
from views.library.lists_view import lists_view, open_add_to_list_dialog
from views.profile.blocked_users_view import blocked_users_view
from views.social.notifications_view import notifications_view
from views.title.comments_widget import build_comments

_COMMIT_PATCH = "views.lazy_list._commit"


def _load_more_given(module: str, build) -> list:
    """Every `load_more` the view handed to `fill_chunked` while `build()` ran."""
    seen = []
    with patch(f"{module}.fill_chunked", side_effect=lambda *a, **kw: seen.append(kw.get("load_more"))):
        build()
    return seen


# ---------- feed ----------


def _feed(size: int):
    entries = [dict(social_tests.MINIMAL_ENTRY, title=f"t{i}") for i in range(size)]
    api = social_tests.make_api(feed=entries)
    return api, _load_more_given("views.social.social_view", lambda: social_tests.build_view(api))


def test_a_full_feed_page_loads_the_next_from_its_end():
    api, given = _feed(FEED_PAGE_SIZE)
    load_more = given[0]
    assert load_more is not None
    api.feed.return_value = [social_tests.MINIMAL_ENTRY]
    assert len(load_more()) == 1
    api.feed.assert_called_with(offset=FEED_PAGE_SIZE)


def test_a_short_feed_page_is_the_end():
    _api, given = _feed(FEED_PAGE_SIZE - 1)
    assert given[0] is None


def test_a_failed_feed_page_is_raised_for_the_retry_tile():
    api, given = _feed(FEED_PAGE_SIZE)
    api.feed.side_effect = httpx.ConnectError("down")
    with pytest.raises(httpx.ConnectError):
        given[0]()


# ---------- another user's library ----------


def _profile(size: int):
    items = [dict(profile_tests.MINIMAL_ITEM, id=i) for i in range(size)]
    api = profile_tests.make_api(profile_tests.MINIMAL_USER, items)
    page = profile_tests.fake_page()
    page.session.store.set("profile_user_id", 99)

    def build():
        with patch(_COMMIT_PATCH, lambda pg, mutate: mutate()):
            profile_tests.user_profile_view(page, api)

    return api, _load_more_given("views.profile.user_profile_view", build)


def test_a_full_library_page_loads_the_next():
    api, given = _profile(USER_MEDIA_PAGE_SIZE)
    api.user_media.return_value = []
    assert given[0]() == []
    assert api.user_media.call_args.kwargs == {"offset": USER_MEDIA_PAGE_SIZE}


def test_a_short_library_page_is_the_end():
    _api, given = _profile(3)
    assert given[0] is None


# ---------- notifications ----------


@pytest.fixture
def notifications(monkeypatch):
    monkeypatch.setattr(_COMMIT_PATCH, lambda pg, mutate: mutate())

    def build(size: int):
        notifs = [notifications_tests.make_notif(id=i) for i in range(size)]
        api = notifications_tests.make_api(notifs)
        given = _load_more_given(
            "views.social.notifications_view", lambda: notifications_view(notifications_tests.fake_page(), api)
        )
        return api, given

    return build


def test_a_full_notifications_page_loads_the_next(notifications):
    api, given = notifications(NOTIFICATION_PAGE_SIZE)
    api.notifications.return_value = [notifications_tests.make_notif(id=999)]
    assert [n["id"] for n in given[-1]()] == [999]
    api.notifications.assert_called_with(offset=NOTIFICATION_PAGE_SIZE)


def test_a_short_notifications_page_is_the_end(notifications):
    _api, given = notifications(3)
    assert given[-1] is None


def test_deleting_a_notification_moves_the_next_page_back(monkeypatch):
    """One of the loaded entries is gone on the server, so the next page
    starts one earlier, or its first entry would be skipped."""
    from views.lazy_list import fill_chunked as real_fill_chunked

    monkeypatch.setattr(_COMMIT_PATCH, lambda pg, mutate: mutate())
    given = []

    def recording(*args, **kwargs):
        given.append(kwargs.get("load_more"))
        real_fill_chunked(*args, **kwargs)

    monkeypatch.setattr("views.social.notifications_view.fill_chunked", recording)
    notifs = [notifications_tests.make_notif(id=i, read=True) for i in range(NOTIFICATION_PAGE_SIZE)]
    api = notifications_tests.make_api(notifs)
    view = notifications_view(notifications_tests.fake_page(), api)
    delete = view.controls[0].controls[0].content.trailing.controls[-1]
    delete.on_click(MagicMock(control=delete))
    api.notifications.return_value = []
    given[-1]()
    api.notifications.assert_called_with(offset=NOTIFICATION_PAGE_SIZE - 1)


# ---------- lists ----------


def _lists_given(count: int):
    api = MagicMock(spec=ApiClient)
    api.lists.return_value = [lists_tests.make_list(id=n) for n in range(count)]
    given = _load_more_given("views.library.lists_view", lambda: lists_view(lists_tests.fake_page(), api))
    return api, given


def test_a_full_lists_page_loads_the_next_from_its_end():
    api, given = _lists_given(LIST_PAGE_SIZE)
    assert given[-1] is not None
    api.lists.return_value = [lists_tests.make_list(id=999)]
    assert [lst["id"] for lst in given[-1]()] == [999]
    api.lists.assert_called_with(offset=LIST_PAGE_SIZE)


def test_a_short_lists_page_is_the_end():
    _api, given = _lists_given(3)
    assert given[-1] is None


def test_the_add_to_list_picker_shows_every_list_not_only_the_first_page():
    api = MagicMock(spec=ApiClient)
    api.all_lists.return_value = [lists_tests.make_list(id=n, name=f"List {n}") for n in range(LIST_PAGE_SIZE + 1)]
    page = lists_tests.fake_page()
    open_add_to_list_dialog(page, api, MagicMock(), "film", 949, "Heat")
    rows = page._dialogs[-1].content.controls
    assert len(rows) == LIST_PAGE_SIZE + 2  # every list, then "New list…"
    api.lists.assert_not_called()


# ---------- blocked users ----------


def _blocked_users(count: int) -> list[dict]:
    return [blocked_tests._user(n, f"user{n}") for n in range(count)]


def _blocked_given(count: int):
    api = social_make_api()
    api.blocked_users.return_value = _blocked_users(count)
    given = _load_more_given("views.profile.blocked_users_view", lambda: blocked_users_view(social_fake_page(), api))
    return api, given


def test_a_full_blocked_users_page_loads_the_next_from_its_end():
    api, given = _blocked_given(BLOCKED_PAGE_SIZE)
    assert given[-1] is not None
    api.blocked_users.return_value = [blocked_tests._user(999, "late")]
    assert [user["id"] for user in given[-1]()] == [999]
    api.blocked_users.assert_called_with(offset=BLOCKED_PAGE_SIZE)


def test_a_short_blocked_users_page_is_the_end():
    _api, given = _blocked_given(3)
    assert given[-1] is None


def _first_unblock(view) -> ft.OutlinedButton:
    """The first Unblock button under `view`, depth first."""
    pending = [view]
    while pending:
        control = pending.pop(0)
        if isinstance(control, ft.OutlinedButton) and control.content == "Unblock":
            return control
        pending.extend(getattr(control, "controls", None) or [])
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, str):
            pending.append(content)
    raise AssertionError("no Unblock button on the screen")


def test_unblocking_on_the_first_page_moves_the_next_page_back(monkeypatch):
    """A loaded user is unblocked, so the server's list is one shorter: the next page starts one earlier, or the
    user who slid into the gap would be skipped."""
    from views.lazy_list import fill_chunked as real_fill_chunked

    monkeypatch.setattr(_COMMIT_PATCH, lambda pg, mutate: mutate())
    given = []

    def recording(*args, **kwargs):
        given.append(kwargs.get("load_more"))
        real_fill_chunked(*args, **kwargs)

    monkeypatch.setattr("views.profile.blocked_users_view.fill_chunked", recording)
    api = social_make_api()
    api.blocked_users.return_value = _blocked_users(BLOCKED_PAGE_SIZE)
    view = blocked_users_view(social_fake_page(), api)
    _first_unblock(view).on_click(None)
    api.blocked_users.return_value = []
    given[-1]()
    api.blocked_users.assert_called_with(offset=BLOCKED_PAGE_SIZE - 1)


# ---------- comments ----------


def _thread(size: int, start: int = 0) -> list[dict]:
    return [comments_tests.make_comment(id=start + i) for i in range(size)]


def _comments(first_page: list[dict]):
    api = MagicMock(spec=ApiClient)
    api.token = None  # the offline copy of the account has its own tests
    api.image_src.return_value = None
    api.user_id = 7
    api.comments.return_value = first_page
    notify = MagicMock()
    section = build_comments(comments_tests.fake_page(), api, notify, "film", 949, "Heat")
    return section, api, notify


def _column(section) -> ft.Column:
    return section.controls[1].content


def _load_more_button(section) -> ft.TextButton | None:
    last = _column(section).controls[-1]
    return last if isinstance(last, ft.TextButton) else None


def test_a_full_comment_page_shows_load_more_and_it_loads_the_next():
    section, api, _notify = _comments(_thread(COMMENT_PAGE_SIZE))
    button = _load_more_button(section)
    assert button is not None
    assert "Load more comments" in (button.content, getattr(button, "text", None))
    api.comments.return_value = _thread(5, start=COMMENT_PAGE_SIZE)
    button.on_click(None)
    assert api.comments.call_args.kwargs == {"sort": "desc", "offset": COMMENT_PAGE_SIZE}
    assert _tile_count(section) == COMMENT_PAGE_SIZE + 5
    assert _load_more_button(section) is None  # a short page was the last


def test_a_short_comment_page_has_no_load_more():
    section, _api, _notify = _comments(_thread(3))
    assert _load_more_button(section) is None


def test_a_failed_comment_page_keeps_the_thread_and_the_button():
    section, api, notify = _comments(_thread(COMMENT_PAGE_SIZE))
    api.comments.side_effect = httpx.ConnectError("down")
    _load_more_button(section).on_click(None)
    notify.assert_called_with("Cannot reach server", error=True)
    assert _load_more_button(section) is not None
    api.comments.side_effect = None
    api.comments.return_value = []
    _load_more_button(section).on_click(None)
    assert api.comments.call_args.kwargs["offset"] == COMMENT_PAGE_SIZE  # the same page, asked again


def _tile_count(section) -> int:
    return sum(1 for c in _column(section).controls if not isinstance(c, (ft.Divider, ft.TextButton)))


def test_a_new_comment_on_a_page_already_loaded_is_not_shown_twice():
    first = _thread(COMMENT_PAGE_SIZE)
    section, api, _notify = _comments(first)
    # someone posted: the old last comment of page one is now first on page two
    api.comments.return_value = [first[-1], *_thread(3, start=COMMENT_PAGE_SIZE)]
    _load_more_button(section).on_click(None)
    assert _tile_count(section) == COMMENT_PAGE_SIZE + 3


def test_posting_reloads_the_first_page_and_drops_the_later_ones_so_nothing_is_lost():
    first = _thread(COMMENT_PAGE_SIZE)
    section, api, _notify = _comments(first)
    api.comments.return_value = _thread(5, start=COMMENT_PAGE_SIZE)
    _load_more_button(section).on_click(None)
    new = comments_tests.make_comment(id=10_000, text="just posted")
    api.comments.return_value = [new, *first[:-1]]  # the newest first; the old last one moved to page two
    comment_input, _sort, send = section.controls[0].controls
    comment_input.value = "just posted"
    send.on_click(None)
    assert api.comments.call_args.kwargs == {"sort": "desc"}  # only the first page was asked again
    assert _tile_count(section) == COMMENT_PAGE_SIZE  # the shifted later pages are not kept beside it
    api.comments.return_value = [first[-1], *_thread(5, start=COMMENT_PAGE_SIZE)]
    _load_more_button(section).on_click(None)
    assert api.comments.call_args.kwargs == {"sort": "desc", "offset": COMMENT_PAGE_SIZE}
    assert _tile_count(section) == COMMENT_PAGE_SIZE + 6  # the new one, all of page one, and page two once each
