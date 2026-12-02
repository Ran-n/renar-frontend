#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/30 08:44:08.805566

Starting with a saved sign-in: unreadable storage or preferences start the app
signed out or on the default server instead of not starting; a session the
server refuses is forgotten only when the token is dead (401), a block or rate
limit keeps it and tells the user, and any other failure is logged.
"""

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from test_main_bootstrap import FakePage

import main as main_mod
from api_client import ApiError


class _Prefs:
    def __init__(self, server):
        self.server = server

    async def get(self, key):
        return self.server

    async def set(self, key, value):
        pass


class _BrokenPrefs:
    async def get(self, key):
        raise RuntimeError("no prefs")


def _storage(token=None, *, fail=False) -> MagicMock:
    storage = MagicMock()
    if fail:
        storage.get = AsyncMock(side_effect=RuntimeError("keychain locked"))
    else:
        storage.get = AsyncMock(return_value=token)
    storage.remove = AsyncMock()
    return storage


def _page() -> tuple[FakePage, list]:
    page = FakePage()
    dialogs: list = []
    page.show_dialog = dialogs.append
    return page, dialogs


class TestSavedToken:
    def test_the_saved_token_is_read_from_storage(self):
        assert asyncio.run(main_mod._read_saved_token(_storage("tok"))) == "tok"

    def test_unreadable_storage_starts_signed_out_and_is_logged(self, caplog):
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(main_mod._read_saved_token(_storage(fail=True))) is None
        assert "starting signed out" in caplog.text


class TestSavedServer:
    def test_the_saved_server_is_read_from_preferences(self, monkeypatch):
        monkeypatch.setattr("flet.SharedPreferences", lambda: _Prefs("https://srv.example"))
        assert asyncio.run(main_mod._read_saved_server()) == "https://srv.example"

    def test_unreadable_preferences_fall_back_to_the_default_and_are_logged(self, monkeypatch, caplog):
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(main_mod._read_saved_server()) is None
        assert "using the default" in caplog.text


class TestRefusedSession:
    def test_a_dead_token_is_forgotten(self):
        storage = _storage("tok")
        page, _dialogs = _page()
        asyncio.run(main_mod._drop_refused_session(page, storage, ApiError(401, "Unauthorized")))
        storage.remove.assert_awaited_once_with(main_mod.TOKEN_KEY)

    @pytest.mark.parametrize("status", [403, 429])
    def test_a_block_keeps_the_token_and_tells_the_user(self, status):
        storage = _storage("tok")
        page, dialogs = _page()
        asyncio.run(main_mod._drop_refused_session(page, storage, ApiError(status, "blocked")))
        storage.remove.assert_not_awaited()
        assert dialogs, "the user must be told why the session did not restore"
        assert dialogs[-1].bgcolor == main_mod.ft.Colors.ERROR

    def test_a_rate_limit_says_to_wait(self):
        page, dialogs = _page()
        asyncio.run(main_mod._drop_refused_session(page, _storage("tok"), ApiError(429, "slow down")))
        assert dialogs[-1].content.value == "Too many attempts — please wait a moment and try again"

    def test_a_server_error_keeps_the_token_and_is_logged(self, caplog):
        storage = _storage("tok")
        page, _dialogs = _page()
        with caplog.at_level(logging.WARNING):
            asyncio.run(main_mod._drop_refused_session(page, storage, ApiError(500, "boom")))
        storage.remove.assert_not_awaited()
        assert "server error 500" in caplog.text

    def test_a_non_api_failure_keeps_the_token_and_is_logged(self, caplog):
        storage = _storage("tok")
        page, _dialogs = _page()
        with caplog.at_level(logging.WARNING):
            asyncio.run(main_mod._drop_refused_session(page, storage, RuntimeError("network")))
        storage.remove.assert_not_awaited()
        assert "could not restore saved session" in caplog.text
