#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/15 00:30:49.477456
Revised: 2026/12/14 18:35:23.533477

Tests for views/social/block_action.py: the confirmation dialog, Cancel,
the confirmed block (API call, snackbar, on_done) and the error paths.
"""

import logging
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest
from tests_support_social import alert_dialogs, fake_page, make_api, snackbar_texts, snackbars

from api_client import ApiError
from i18n import TRANSLATIONS
from views.social.block_action import BLOCK_ICON, block_menu_item, confirm_block


def _open(page=None, api=None):
    page = page or fake_page()
    api = api or make_api()
    on_done = MagicMock()
    confirm_block(page, api, 7, "bob", on_done)
    return page, api, on_done, alert_dialogs(page)[0]


def test_dialog_opens_with_username_and_two_actions():
    page, api, on_done, dialog = _open()
    assert dialog.title.value == "Block bob?"
    assert "stop following each other" in dialog.content.value
    assert [a.content for a in dialog.actions] == ["Cancel", "Block"]
    assert dialog.actions[1].style.color == ft.Colors.ERROR
    # nothing happens until the user decides
    api.block_user.assert_not_called()
    on_done.assert_not_called()


def test_cancel_closes_the_dialog_and_calls_nothing():
    page, api, on_done, dialog = _open()
    dialog.actions[0].on_click(None)
    assert page.open_dialogs == []
    api.block_user.assert_not_called()
    on_done.assert_not_called()
    assert snackbars(page) == []


def test_confirm_blocks_notifies_and_calls_on_done():
    page, api, on_done, dialog = _open()
    dialog.actions[1].on_click(None)
    api.block_user.assert_called_once_with(7)
    assert page.open_dialogs == []
    assert snackbar_texts(page) == ["bob blocked"]
    on_done.assert_called_once_with()
    assert dialog.actions[1].disabled is False  # busy guard released


def test_api_error_notifies_and_skips_on_done():
    api = make_api()
    api.block_user.side_effect = ApiError(404, "User not found")
    page, api, on_done, dialog = _open(api=api)
    dialog.actions[1].on_click(None)
    assert page.open_dialogs == []  # closed, so the error snackbar is visible
    assert snackbar_texts(page) == ["That was deleted meanwhile."]
    assert snackbars(page)[0].bgcolor == ft.Colors.ERROR
    on_done.assert_not_called()


def test_unreachable_server_is_logged_and_shown_translated(caplog):
    api = make_api()
    api.block_user.side_effect = httpx.ConnectError("connection reset")
    with caplog.at_level(logging.WARNING):
        page, api, on_done, dialog = _open(api=api)
        dialog.actions[1].on_click(None)
    assert snackbar_texts(page) == ["Cannot reach server"]  # never the exception text
    assert "connection reset" not in snackbar_texts(page)[0]
    assert caplog.records, "the failure must be logged, not swallowed"
    on_done.assert_not_called()


def test_expired_session_logs_out_without_notifying():
    api = make_api()
    api.block_user.side_effect = ApiError(401, "Unauthorized")
    page, api, on_done, dialog = _open(api=api)
    dialog.actions[1].on_click(None)
    api.logout.assert_called_once()
    on_done.assert_not_called()
    assert snackbars(page) == []


@pytest.mark.parametrize("lang", ["gl", "pt", "es", "eo"])
def test_dialog_is_translated(lang):
    page = fake_page()
    page._renar_lang = lang
    page, _api, _on_done, dialog = _open(page=page)
    table = TRANSLATIONS[lang]
    assert dialog.title.value == table["Block {username}?"].format(username="bob")
    assert dialog.actions[1].content == table["Block"]


def test_block_menu_item_uses_the_block_icon():
    handler = MagicMock()
    item = block_menu_item("Block author", handler)
    assert item.content.value == "Block author"
    assert item.icon == BLOCK_ICON == ft.Icons.BLOCK
    assert item.on_click is handler
