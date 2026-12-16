#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.999355
Revised: 2026/12/14 18:21:11.999355

Secure storage that fails during start and sign-in: a refused session still drops the account answer when the token
cannot be removed, and the sign-in screen still shows; an update check still shows its banner when the preference
that remembers a closed banner cannot be read. Each failure is logged with its traceback.
"""

import asyncio
import logging
import sys
import types
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from test_main_bootstrap import FakePage

import main as main_mod
from api_client import ApiError
from session_keys import ACCOUNT_KEY, TOKEN_KEY


def _storage(*outcomes) -> MagicMock:
    storage = MagicMock()
    storage.remove = AsyncMock(side_effect=list(outcomes))
    return storage


class TestRefusedSessionRemoval:
    def test_a_failed_token_removal_is_logged_and_the_account_answer_is_still_removed(self, caplog):
        storage = _storage(RuntimeError("keychain locked"), None)
        with caplog.at_level(logging.WARNING):
            asyncio.run(main_mod._drop_refused_session(FakePage(), storage, ApiError(401, "Unauthorized")))
        assert storage.remove.await_args_list == [call(TOKEN_KEY), call(ACCOUNT_KEY)]
        warnings = [r for r in caplog.records if r.levelno == logging.WARNING and r.exc_info]
        assert len(warnings) == 1
        assert TOKEN_KEY in warnings[0].getMessage()

    def test_a_failed_account_removal_is_logged_and_nothing_is_raised(self, caplog):
        storage = _storage(None, OSError("disk"))
        with caplog.at_level(logging.WARNING):
            asyncio.run(main_mod._drop_refused_session(FakePage(), storage, ApiError(401, "Unauthorized")))
        assert storage.remove.await_count == 2
        assert any(r.levelno == logging.WARNING and r.exc_info for r in caplog.records)

    def test_the_start_still_reaches_the_sign_in_screen_when_removal_fails(self, monkeypatch):
        monkeypatch.setattr(main_mod, "refresh_account", MagicMock(side_effect=ApiError(401, "Unauthorized")))
        monkeypatch.setattr(main_mod, "_apply_account_settings", AsyncMock())
        api = MagicMock()
        api.token = None
        page = FakePage()
        storage = _storage(RuntimeError("locked"), RuntimeError("locked"))
        kept = asyncio.run(main_mod._restore_saved_session(page, api, "tok", storage=storage))
        assert kept is False
        assert api.token is None
        page.navigate.assert_not_called()


class _BrokenPrefs:
    async def get(self, key):
        raise RuntimeError("no prefs")


class TestAnnouncedBanner:
    @pytest.fixture
    def banner(self, monkeypatch):
        ctl = MagicMock()
        ctl.check.return_value = {"version": "0.28.0"}
        monkeypatch.setattr(main_mod.app_update, "controller", lambda: ctl)
        monkeypatch.setattr("flet.SharedPreferences", _BrokenPrefs)
        show = MagicMock()
        fake = types.ModuleType("views.update_banner")
        fake.show_update_banner = show
        monkeypatch.setitem(sys.modules, "views.update_banner", fake)
        monkeypatch.setattr(main_mod, "make_notifier", lambda _page: MagicMock())
        monkeypatch.setattr(main_mod, "tr", lambda _page: (lambda text: text))
        return show

    def test_unreadable_preferences_still_show_the_banner_and_log_why(self, banner, caplog):
        with caplog.at_level(logging.WARNING):
            asyncio.run(main_mod.announce_update(FakePage()))
        banner.assert_called_once()
        assert any(r.levelno == logging.WARNING and r.exc_info for r in caplog.records)
