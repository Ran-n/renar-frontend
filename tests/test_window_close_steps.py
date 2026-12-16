#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:35:39.451062
Revised: 2026/12/14 02:10:37.194037

A window close runs every step even when one fails, and logs each failure (session_exit._close_steps).
"""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

import session_exit
from session_exit import wire_session_exit


def _page() -> SimpleNamespace:
    return SimpleNamespace(
        session=MagicMock(),
        web=False,
        platform=ft.PagePlatform.WINDOWS,
        window=SimpleNamespace(prevent_close=False, on_event=None, destroy=AsyncMock()),
        on_disconnect=None,
        on_close=None,
        on_connect=None,
        run_task=MagicMock(name="run_task"),
    )


def _close(page: SimpleNamespace) -> None:
    asyncio.run(page.window.on_event(SimpleNamespace(type=ft.WindowEventType.CLOSE)))


@pytest.fixture
def steps(monkeypatch):
    """Every step of a close succeeds unless a test makes one fail."""
    remember = AsyncMock()
    release = MagicMock()
    controller = MagicMock()
    monkeypatch.setattr(session_exit.window_memory, "remember", remember)
    monkeypatch.setattr(session_exit, "release_session", release)
    monkeypatch.setattr(session_exit.app_update, "controller", lambda: controller)
    monkeypatch.setattr(session_exit, "desktop", lambda: None)
    return SimpleNamespace(remember=remember, release=release, controller=controller)


def _wired() -> SimpleNamespace:
    page = _page()
    wire_session_exit(page, MagicMock(), MagicMock())
    return page


def test_a_failed_geometry_save_does_not_skip_the_release_or_the_updaters(steps, caplog):
    steps.remember.side_effect = RuntimeError("disk full")
    page = _wired()

    with caplog.at_level(logging.ERROR):
        _close(page)

    steps.release.assert_called_once()
    steps.controller.cancel.assert_called_once()
    page.window.destroy.assert_awaited_once()
    assert "saving the window geometry at close failed" in caplog.text


def test_a_failed_release_does_not_skip_the_updaters(steps, caplog):
    steps.release.side_effect = RuntimeError("pool broke")
    page = _wired()

    with caplog.at_level(logging.ERROR):
        _close(page)

    steps.controller.cancel.assert_called_once()
    page.window.destroy.assert_awaited_once()
    assert "releasing the session at window close failed" in caplog.text


def test_a_failed_download_cancel_still_starts_the_pending_desktop_restart(steps, caplog, monkeypatch):
    desktop_updater = MagicMock()
    monkeypatch.setattr(session_exit, "desktop", lambda: desktop_updater)
    steps.controller.cancel.side_effect = RuntimeError("download thread gone")
    page = _wired()

    with caplog.at_level(logging.ERROR):
        _close(page)

    desktop_updater.on_app_exit.assert_called_once()
    page.window.destroy.assert_awaited_once()
    assert "stopping the app update at window close failed" in caplog.text


def test_a_failed_desktop_restart_is_logged_and_the_window_still_closes(steps, caplog, monkeypatch):
    desktop_updater = MagicMock()
    desktop_updater.on_app_exit.side_effect = RuntimeError("helper missing")
    monkeypatch.setattr(session_exit, "desktop", lambda: desktop_updater)
    page = _wired()

    with caplog.at_level(logging.ERROR):
        _close(page)

    steps.controller.cancel.assert_called_once()
    page.window.destroy.assert_awaited_once()
    assert "starting the pending desktop update at window close failed" in caplog.text


def test_a_failed_updater_stop_is_logged_and_the_window_still_closes(steps, caplog, monkeypatch):
    monkeypatch.setattr(session_exit.app_update, "controller", MagicMock(side_effect=RuntimeError("no updater")))
    page = _wired()

    with caplog.at_level(logging.ERROR):
        _close(page)

    steps.release.assert_called_once()
    page.window.destroy.assert_awaited_once()
    assert "stopping the updaters at window close failed" in caplog.text
