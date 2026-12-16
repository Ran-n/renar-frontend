#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/14 03:22:15.873817

Starting with a saved sign-in: unreadable storage or preferences start the app
signed out or on the default server instead of not starting; a session the
server refuses is forgotten only when the token is dead (401), a block or rate
limit keeps it and tells the user, and any other failure is logged.
"""

import asyncio
import hashlib
import json
import logging
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from test_main_bootstrap import FakePage

import main as main_mod
from api_client import ApiClient, ApiError
from session_keys import ACCOUNT_KEY, TOKEN_KEY
from views.auth.current_account import forget_account
from views.auth.saved_account import remove_saved_account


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
        storage.remove.assert_any_await(main_mod.TOKEN_KEY)
        storage.remove.assert_any_await(main_mod.ACCOUNT_KEY)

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


class TestRestoreSavedSession:
    def _api(self) -> MagicMock:
        api = MagicMock()
        api.token = None
        return api

    def test_an_unreachable_server_keeps_the_token_and_says_why_on_the_sign_in_screen(self, monkeypatch):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=httpx.ConnectError("down")))
        monkeypatch.setattr(main_mod, "_apply_account_settings", AsyncMock())
        api, storage = self._api(), _storage("tok")
        page, dialogs = _page()
        kept = asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage))
        assert kept is False, "no account is known offline, so the caller shows the sign-in screen"
        assert api.token == "tok", "the token stays: the next start restores it"
        storage.remove.assert_not_awaited()
        page.navigate.assert_not_called()
        assert dialogs[-1].content.value == "Cannot reach server"
        assert dialogs[-1].bgcolor == main_mod.ft.Colors.ERROR

    def test_a_dead_token_is_forgotten_and_the_sign_in_screen_is_needed(self, monkeypatch):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=ApiError(401, "Unauthorized")))
        monkeypatch.setattr(main_mod, "_apply_account_settings", AsyncMock())
        api, storage = self._api(), _storage("tok")
        page, _dialogs = _page()
        assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage)) is False
        assert api.token is None
        storage.remove.assert_any_await(main_mod.TOKEN_KEY)
        storage.remove.assert_any_await(main_mod.ACCOUNT_KEY)
        page.navigate.assert_not_called()

    def test_a_restored_session_opens_the_saved_home_route(self, monkeypatch):
        monkeypatch.setattr(
            main_mod, "refresh_account", MagicMock(return_value={"has_seen_welcome": True, "home_on_launch": False})
        )
        monkeypatch.setattr(main_mod, "_apply_account_settings", AsyncMock())
        page, _dialogs = _page()
        assert asyncio.run(main_mod._restore_saved_session(page, self._api(), "tok", storage=_storage("tok"))) is True
        page.navigate.assert_called_once_with("/library")


KEPT_ACCOUNT = {
    "id": 7,
    "username": "alice",
    "email": "alice@example.com",
    "email_confirmed": True,
    "language": "es",
    "show_original_titles": False,
    "has_seen_welcome": True,
    "home_on_launch": False,
    "theme": "nord",
}


def _kept(token: str = "tok", account: dict = KEPT_ACCOUNT) -> str:
    return json.dumps({"token": hashlib.sha256(token.encode()).hexdigest(), "account": account})


def _account_storage(kept: str | None = None) -> MagicMock:
    """Secure storage with the kept account answer (when given) and nothing else."""
    values = {} if kept is None else {ACCOUNT_KEY: kept}
    storage = MagicMock()

    async def get(key):
        return values.get(key)

    storage.get = get
    storage.remove = AsyncMock()
    return storage


def _offline_api() -> MagicMock:
    api = MagicMock()
    api.token = None
    api.user_id = None
    return api


@pytest.fixture
def offline(monkeypatch):
    """The server can't be reached. Returns the mock that records the language applied."""
    monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=httpx.ConnectError("down")))
    apply_lang = AsyncMock()
    monkeypatch.setattr(main_mod, "apply_lang", apply_lang)
    return apply_lang


class TestOfflineStart:
    def test_a_kept_answer_opens_the_first_screen_in_its_language_with_the_notice(self, offline):
        api, (page, dialogs) = _offline_api(), _page()
        storage = _account_storage(_kept())
        assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage)) is True
        assert api.user_id == 7
        assert api.token == "tok"
        offline.assert_awaited_once_with(page, "es", 7)
        assert page._account == KEPT_ACCOUNT
        page.navigate.assert_called_once_with("/library")
        assert dialogs[-1].content.value == "Cannot reach server"
        assert dialogs[-1].bgcolor == main_mod.ft.Colors.ERROR
        storage.remove.assert_not_awaited()
        assert page.run_task.call_args.args[0] is main_mod._pick_up_account

    def test_without_a_kept_answer_the_sign_in_screen_shows_the_notice_and_keeps_the_token(self, offline):
        api, (page, dialogs) = _offline_api(), _page()
        assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=_account_storage())) is False
        assert api.token == "tok"
        assert api.user_id is None
        offline.assert_not_awaited()
        page.navigate.assert_not_called()
        assert dialogs[-1].content.value == "Cannot reach server"

    def test_an_answer_kept_for_another_sign_in_is_not_used(self, offline):
        api, (page, _dialogs) = _offline_api(), _page()
        storage = _account_storage(_kept(token="other"))
        assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage)) is False
        page.navigate.assert_not_called()

    def test_a_corrupt_kept_answer_is_ignored_with_a_warning(self, offline, caplog):
        api, (page, _dialogs) = _offline_api(), _page()
        with caplog.at_level(logging.WARNING):
            result = asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=_account_storage("{x")))
        assert result is False
        assert "the saved account is unreadable" in caplog.text
        page.navigate.assert_not_called()

    def test_the_kept_answer_never_reaches_a_log_record(self, offline, caplog):
        api, (page, _dialogs) = _offline_api(), _page()
        with caplog.at_level(logging.DEBUG):
            asyncio.run(main_mod._restore_saved_session(page, api, "s3cret", storage=_account_storage(_kept("s3cret"))))
        for needle in ("alice", "alice@example.com", "s3cret", "nord"):
            assert needle not in caplog.text

    def test_a_refused_token_at_start_forgets_the_kept_answer_too(self, monkeypatch):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=ApiError(401, "Unauthorized")))
        api, (page, _dialogs) = _offline_api(), _page()
        storage = _account_storage(_kept())
        assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage)) is False
        storage.remove.assert_any_await(TOKEN_KEY)
        storage.remove.assert_any_await(ACCOUNT_KEY)


class TestPickUpAccount:
    @pytest.fixture(autouse=True)
    def no_wait(self, monkeypatch):
        monkeypatch.setattr(main_mod, "_PICK_UP_DELAYS_S", (0, 0))

    def test_the_first_answer_refreshes_the_account_and_reloads_a_changed_language(self, monkeypatch, offline):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(return_value={**KEPT_ACCOUNT, "language": "eo"}))
        (page, _dialogs), api = _page(), _offline_api()
        page.reload_views = MagicMock()
        api.token = "tok"
        api.user_id = 7
        asyncio.run(main_mod._pick_up_account(page, api, KEPT_ACCOUNT))
        main_mod.refresh_account.assert_called_once()
        offline.assert_awaited_once_with(page, "eo", 7)
        page.reload_views.assert_called_once_with()

    def test_an_unchanged_answer_does_not_reload_the_screen(self, monkeypatch, offline):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(return_value=KEPT_ACCOUNT))
        (page, _dialogs), api = _page(), _offline_api()
        page.reload_views = MagicMock()
        api.token = "tok"
        asyncio.run(main_mod._pick_up_account(page, api, KEPT_ACCOUNT))
        page.reload_views.assert_not_called()

    def test_a_sign_out_during_an_attempt_ends_the_pick_up(self, monkeypatch, offline):
        api, (page, _dialogs) = _offline_api(), _page()
        api.token = "tok"

        def signed_out_mid_request(*_args):
            api.token = None
            raise httpx.ConnectError("down")

        refresh = MagicMock(side_effect=signed_out_mid_request)
        monkeypatch.setattr(main_mod, "refresh_account", refresh)
        asyncio.run(main_mod._pick_up_account(page, api, KEPT_ACCOUNT))
        assert refresh.call_count == 1

    def test_a_401_signs_out_and_forgets_the_kept_answer(self, monkeypatch, offline):
        monkeypatch.setattr(
            main_mod, "refresh_account", MagicMock(side_effect=ApiError(401, "Invalid or expired token"))
        )
        api = ApiClient(base_url="https://srv.example")
        api.token = "tok"
        (page, _dialogs) = _page()
        api.on_logout = lambda: forget_account(page)
        asyncio.run(main_mod._pick_up_account(page, api, KEPT_ACCOUNT))
        assert api.token is None
        page.run_task.assert_any_call(remove_saved_account)


class TestServerErrorAtStart:
    """A server error (5xx, a proxy's 502 to 504 included) means the server is down: the token is kept, and the kept
    account opens the app offline, as an unreachable server does."""

    @pytest.mark.parametrize("status", [500, 502, 503, 504])
    def test_a_server_error_with_a_kept_account_starts_offline_and_keeps_the_token(self, monkeypatch, offline, status):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=ApiError(status, "bad gateway")))
        api, (page, dialogs) = _offline_api(), _page()
        storage = _account_storage(_kept())
        assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage)) is True
        assert api.token == "tok"
        page.navigate.assert_called_once_with("/library")
        assert dialogs[-1].content.value == "Cannot reach server"
        storage.remove.assert_not_awaited()

    def test_a_server_error_without_a_kept_account_shows_the_notice_and_keeps_the_token_logged_once(
        self, monkeypatch, caplog
    ):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=ApiError(503, "unavailable")))
        api, (page, dialogs) = _offline_api(), _page()
        storage = _account_storage()
        with caplog.at_level(logging.WARNING):
            assert asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage)) is False
        assert api.token == "tok"
        storage.remove.assert_not_awaited()
        page.navigate.assert_not_called()
        assert dialogs[-1].content.value == "Cannot reach server"
        assert caplog.text.count("server error 503") == 1
