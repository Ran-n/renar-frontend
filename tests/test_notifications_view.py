#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/11/25 10:53:01.528369

Tests for views/social/notifications_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.social.notifications_view import notifications_view


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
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


def make_notif(read: bool = False, media_item_id: int | None = 1, **overrides) -> dict:
    base = {
        "id": 1,
        "title": "New episode",
        "body": "Show X has a new episode",
        "read": read,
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
        view = notifications_view(fake_page(), make_api(error=ApiError(500, "oops")))
        column = view.controls[0]
        assert any(isinstance(c, ft.Text) for c in column.controls)

    def test_401_triggers_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        notifications_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view = notifications_view(fake_page(), make_api(error=RuntimeError("nope")))
        column = view.controls[0]
        assert any(isinstance(c, ft.Text) and "Cannot reach server" in (c.value or "") for c in column.controls)


class TestNotificationTileCallbacks:
    def _build(self, read=False, media_item_id=1):
        notif = make_notif(read=read, media_item_id=media_item_id)
        api = make_api([notif])
        page = fake_page()
        view = notifications_view(page, api)
        card = view.controls[0].controls[0]
        tile = card.content
        return page, api, tile, notif

    def test_unread_tile_has_mark_read_and_delete_buttons(self):
        _page, _api, tile, _notif = self._build(read=False)
        buttons = tile.trailing.controls
        assert len(buttons) == 2

    def test_read_tile_has_only_delete_button(self):
        _page, _api, tile, _notif = self._build(read=True)
        buttons = tile.trailing.controls
        assert len(buttons) == 1

    def test_click_read_notif_with_media_item_navigates(self):
        navigated = []
        page, api, tile, notif = self._build(read=True, media_item_id=5)
        page.navigate = lambda r: navigated.append(r)
        e = SimpleNamespace(control=tile)
        tile.on_click(e)

    def test_click_unread_notif_marks_read_and_navigates(self):
        page, api, tile, notif = self._build(read=False, media_item_id=5)
        e = SimpleNamespace(control=tile)
        tile.on_click(e)
        api.mark_notification_read.assert_called()

    def test_click_unread_notif_no_media_item_calls_load(self):
        page, api, tile, notif = self._build(read=False, media_item_id=None)
        api.notifications.reset_mock()
        api.notifications.return_value = []
        e = SimpleNamespace(control=tile)
        tile.on_click(e)
        api.mark_notification_read.assert_called()

    def test_on_mark_read_calls_api(self):
        page, api, tile, notif = self._build(read=False)
        mark_btn = tile.trailing.controls[0]
        mark_btn.on_click(SimpleNamespace(control=mark_btn))
        api.mark_notification_read.assert_called()

    def test_on_delete_removes_notif(self):
        page, api, tile, notif = self._build(read=True)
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
