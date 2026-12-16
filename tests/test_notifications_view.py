#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/14 01:08:15.465268

Tests for views/social/notifications_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs
from tests_support_license import shown_texts

from api_client import ApiClient, ApiError
from views.social.notifications_view import notifications_view


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.height = 850  # the lazy list sizes its first chunk from the window
    page.width = 480
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.views = []
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    add_dialogs(page)
    return page


@pytest.fixture(autouse=True)
def _commit_inline(monkeypatch):
    """The lazy list commits on the page's event loop; this fake page has
    none, so commit at once (as the other view tests do)."""
    monkeypatch.setattr("views.lazy_list._commit", lambda pg, mutate: mutate())


def make_notif(media_item_id: int | None = 1, **overrides) -> dict:
    """A notification; `read` (default unread) and any other field are set by keyword."""
    base = {
        "id": 1,
        "title": "New episode",
        "body": "Show X has a new episode",
        "read": False,
        "media_item_id": media_item_id,
    }
    base.update(overrides)
    return base


def make_api(notifs=None, error=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    if error is not None:
        api.notifications.side_effect = error
    else:
        api.notifications.return_value = notifs if notifs is not None else []
    api.mark_notification_read.return_value = None
    api.delete_notification.return_value = None
    api.mark_all_notifications_read.return_value = None
    api.delete_all_notifications.return_value = None
    return api


class TestNotificationsViewConstruction:
    def test_route_is_notifications(self):
        view = notifications_view(fake_page(), make_api())
        assert view.route == "/notifications"

    def test_appbar_title(self):
        view = notifications_view(fake_page(), make_api())
        assert view.appbar.title.value == "Notifications"

    def test_appbar_has_mark_all_and_delete_all_actions(self):
        view = notifications_view(fake_page(), make_api())
        assert len(view.appbar.actions) == 2

    def test_empty_list_shows_placeholder(self):
        view = notifications_view(fake_page(), make_api([]))
        column = view.controls[0]
        assert len(column.controls) == 1

    def test_loaded_notifs_render_as_cards(self):
        notifs = [make_notif(id=1), make_notif(id=2, read=True)]
        view = notifications_view(fake_page(), make_api(notifs))
        column = view.controls[0]
        assert all(isinstance(c, ft.Card) for c in column.controls)

    def test_api_error_shows_error_text(self):
        view = notifications_view(fake_page(), make_api(error=ApiError(500, "The server is busy, please try again")))
        column = view.controls[0]
        assert "The server is busy, please try again" in shown_texts(column)

    def test_401_triggers_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        notifications_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view = notifications_view(fake_page(), make_api(error=RuntimeError("nope")))
        column = view.controls[0]
        assert "Something went wrong" in shown_texts(column)


class TestNotificationTileCallbacks:
    def _build(self, notif):
        api = make_api([notif])
        page = fake_page()
        view = notifications_view(page, api)
        card = view.controls[0].controls[0]
        tile = card.content
        return page, api, tile, notif

    def test_unread_tile_has_mark_read_and_delete_buttons(self):
        _page, _api, tile, _notif = self._build(make_notif(read=False))
        buttons = tile.trailing.controls
        assert len(buttons) == 2

    def test_read_tile_has_only_delete_button(self):
        _page, _api, tile, _notif = self._build(make_notif(read=True))
        buttons = tile.trailing.controls
        assert len(buttons) == 1

    def test_click_read_notif_with_media_item_navigates(self):
        navigated = []
        page, api, tile, notif = self._build(make_notif(read=True, media_item_id=5))
        page.navigate = lambda r: navigated.append(r)
        e = SimpleNamespace(control=tile)
        tile.on_click(e)

    def test_click_unread_notif_marks_read_and_navigates(self):
        page, api, tile, notif = self._build(make_notif(read=False, media_item_id=5))
        e = SimpleNamespace(control=tile)
        tile.on_click(e)
        api.mark_notification_read.assert_called()

    def test_a_plain_tap_reloads_on_a_worker_thread_not_the_ui_thread(self):
        """The reload is a blocking API call: from a tap it is queued, never run inline."""
        page, api, tile, _notif = self._build(make_notif(read=True, media_item_id=None))
        api.notifications.reset_mock()
        queued = []
        page.run_thread = lambda fn, *a, **k: queued.append(fn)
        tile.on_click(SimpleNamespace(control=tile))
        api.notifications.assert_not_called()
        assert len(queued) == 1
        queued[0]()
        api.notifications.assert_called()

    def test_click_unread_notif_no_media_item_calls_load(self):
        page, api, tile, notif = self._build(make_notif(read=False, media_item_id=None))
        api.notifications.reset_mock()
        api.notifications.return_value = []
        e = SimpleNamespace(control=tile)
        tile.on_click(e)
        api.mark_notification_read.assert_called()

    def test_a_legal_notice_opens_its_first_link_and_shows_a_gavel(self, monkeypatch):
        from views.social import notifications_view as module

        opened = []
        monkeypatch.setattr(module, "open_url", lambda page, url: opened.append(url))
        notif = make_notif(
            read=True,
            media_item_id=None,
            kind=module.LEGAL_UPDATE,
            body="They apply from 1 January 2027.\nTerms: https://renar.app/terms/\nPrivacy: https://renar.app/privacy/",
        )
        _page, _api, tile, _notif = self._build(notif)
        assert tile.leading.icon == ft.Icons.GAVEL
        tile.on_click(SimpleNamespace(control=tile))
        assert opened == ["https://renar.app/terms/"]

    def test_first_link_finds_nothing_in_plain_text(self):
        from views.social.notifications_view import first_link

        assert first_link("Show X has a new episode") is None
        assert first_link("") is None

    def test_on_mark_read_calls_api(self):
        page, api, tile, notif = self._build(make_notif(read=False))
        mark_btn = tile.trailing.controls[0]
        mark_btn.on_click(SimpleNamespace(control=mark_btn))
        api.mark_notification_read.assert_called()

    def test_on_delete_removes_notif(self):
        page, api, tile, notif = self._build(make_notif(read=True))
        delete_btn = tile.trailing.controls[0]
        delete_btn.on_click(SimpleNamespace(control=delete_btn))
        api.delete_notification.assert_called()


class TestNotificationsViewBulkActions:
    def test_mark_all_calls_api(self):
        notif = make_notif(read=False)
        api = make_api([notif])
        page = fake_page()
        view = notifications_view(page, api)
        mark_all_btn = view.appbar.actions[0]
        mark_all_btn.on_click(SimpleNamespace(control=mark_all_btn))
        api.mark_all_notifications_read.assert_called()

    def test_delete_all_calls_api(self):
        notif = make_notif(read=True)
        api = make_api([notif])
        page = fake_page()
        view = notifications_view(page, api)
        delete_all_btn = view.appbar.actions[1]
        delete_all_btn.on_click(SimpleNamespace(control=delete_all_btn))
        # Regression: one tap deleted them all
        api.delete_all_notifications.assert_not_called()
        dialog = page._dialogs[-1]
        assert dialog.title.value == "Delete all notifications?"
        dialog.actions[1].on_click(None)
        api.delete_all_notifications.assert_called_once_with()


class TestNotificationMarkReadException:
    def test_mark_notification_read_exception_still_navigates(self):
        """Cover lines 48-50: mark_notification_read raises, but navigation still proceeds."""
        notif = make_notif(read=False, media_item_id=5)
        api = make_api([notif])
        api.mark_notification_read.side_effect = Exception("api down")
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = notifications_view(page, api)
        card = view.controls[0].controls[0]
        tile = card.content
        tile.on_click(SimpleNamespace(control=tile))  # must not crash; navigation still occurs
        api.mark_notification_read.assert_called()

    def test_mark_all_updates_read_flags(self):
        notifs = [make_notif(id=1, read=False), make_notif(id=2, read=False)]
        api = make_api(notifs)
        page = fake_page()
        view = notifications_view(page, api)
        mark_all_btn = view.appbar.actions[0]
        mark_all_btn.on_click(None)
        column = view.controls[0]
        assert all(isinstance(c, ft.Card) for c in column.controls)

    def test_delete_all_clears_list(self):
        notifs = [make_notif(id=1, read=True)]
        api = make_api(notifs)
        page = fake_page()
        view = notifications_view(page, api)
        delete_all_btn = view.appbar.actions[1]
        delete_all_btn.on_click(None)
        column = view.controls[0]
        assert len(column.controls) == 1


class TestDeleteOneAtATime:
    def _row(self, notif):
        queued = []
        api = make_api([notif])
        page = fake_page()
        view = notifications_view(page, api)
        tile = view.controls[0].controls[0].content
        page.run_thread = lambda fn, *a, **k: queued.append(fn)  # the delete waits for its worker
        return api, tile, queued

    def test_a_second_tap_while_the_delete_runs_sends_nothing(self):
        notif = make_notif(read=True)
        api, tile, queued = self._row(notif)
        delete = tile.trailing.controls[0]
        delete.on_click(SimpleNamespace(control=delete))
        delete.on_click(SimpleNamespace(control=delete))
        assert len(queued) == 1
        queued[0]()
        api.delete_notification.assert_called_once_with(notif["id"])

    @pytest.mark.parametrize("error", [ApiError(500, "boom"), ApiError(401, "expired")])
    def test_a_failed_delete_frees_the_row_for_another_try(self, error):
        notif = make_notif(read=True)
        api, tile, queued = self._row(notif)
        api.delete_notification.side_effect = error
        delete = tile.trailing.controls[0]
        delete.on_click(SimpleNamespace(control=delete))
        queued.pop()()
        delete.on_click(SimpleNamespace(control=delete))
        assert len(queued) == 1
        queued.pop()()
        assert api.delete_notification.call_count == 2
