#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 13:04:37.664238
Revised: 2026/12/23 18:36:07.038560

The account's theme on this device (branding/account_theme.py): another device's pick is shown
and kept, and what keeps this device's own theme instead.
"""

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from tests_support_authenticator import FakePage

import main as main_mod
from api_client import ApiClient
from branding import account_theme
from branding.themes import DEFAULT_THEME, THEMES
from views.auth import auth_views

PAID = next(name for name, spec in THEMES.items() if spec.get("premium"))
OTHER_PAID = next(name for name, spec in THEMES.items() if spec.get("premium") and name != PAID)


@pytest.fixture
def applied(monkeypatch) -> AsyncMock:
    apply = AsyncMock()
    monkeypatch.setattr(account_theme, "apply_theme", apply)
    return apply


def _device(theme: str = DEFAULT_THEME, *, chosen: bool = True, custom: dict | None = None) -> FakePage:
    page = FakePage()
    page._renar_theme = None if custom else theme
    page._renar_custom_theme = custom
    page._renar_theme_chosen = chosen
    return page


def _account(theme: str | None, *, premium: bool = True) -> dict:
    return {"theme": theme, "is_premium": premium, "language": "en"}


@pytest.mark.parametrize(
    ("device", "theme"),
    [
        (_device(), PAID),
        (_device(PAID), OTHER_PAID),
        (_device(PAID), DEFAULT_THEME),
        (_device(chosen=False), PAID),
    ],
    ids=["default to paid", "paid to paid", "back to the default", "nothing picked here"],
)
def test_another_devices_pick_is_shown_and_kept(applied, device, theme):
    asyncio.run(account_theme.apply_account_theme(device, _account(theme)))
    applied.assert_awaited_once_with(device, theme)
    assert device.updates > 0, "nothing else repaints the screen when only the theme changed"


@pytest.mark.parametrize(
    ("device", "user"),
    [
        (_device(PAID), _account(PAID)),
        (_device(custom={"mode": "dark"}), _account(PAID)),
        (_device("gruvbox_light", chosen=False), _account(DEFAULT_THEME)),
        (_device(PAID), _account(OTHER_PAID, premium=False)),
        (_device(PAID), {"language": "en"}),
    ],
    ids=["the same", "a built theme", "the tour follows the OS", "premium ended", "an answer without one"],
)
def test_the_device_keeps_its_theme(applied, device, user):
    asyncio.run(account_theme.apply_account_theme(device, user))
    applied.assert_not_awaited()


def test_a_theme_this_version_does_not_know_is_ignored_with_a_warning(applied, caplog):
    with caplog.at_level(logging.WARNING, logger="branding.account_theme"):
        asyncio.run(account_theme.apply_account_theme(_device(PAID), _account("from_the_future")))
    applied.assert_not_awaited()
    assert "not one this version has" in caplog.text and "from_the_future" not in caplog.text


def test_every_answer_about_the_account_applies_its_theme(applied):
    page = _device()
    asyncio.run(main_mod._apply_account_settings(page, MagicMock(spec=ApiClient), _account(PAID)))
    applied.assert_awaited_once_with(page, PAID)


def test_signing_in_applies_the_accounts_theme(applied, monkeypatch):
    page, api = _device(), MagicMock(spec=ApiClient)
    api.token, api.user_id = "tok", 7
    monkeypatch.setattr(auth_views.fss, "SecureStorage", lambda: AsyncMock())
    monkeypatch.setattr(auth_views, "refresh_account", lambda _page, _api: _account(PAID) | {"has_seen_welcome": True})
    monkeypatch.setattr(auth_views, "apply_lang", AsyncMock())
    asyncio.run(auth_views.complete_login(page, api))
    applied.assert_awaited_once_with(page, PAID)
    assert page.routes == ["/home"]
