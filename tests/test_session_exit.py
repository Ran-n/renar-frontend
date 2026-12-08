#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 23:56:00.000000
Revised: 2026/12/09 00:50:10.893150

session_exit.py: a browser tab that leaves, a session that expires, a session
that comes back, and a desktop window that closes each release what the session
holds; the window close also cancels the update download and always closes the
window.
"""

import asyncio
import concurrent.futures
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest
import session_exit
from session_exit import release_session, wire_session_exit

import app_update
import web_disconnect
import window_memory
from api_client import ApiClient
from events_stream import EventsListener


class _Page(SimpleNamespace):
    """A namespace that is hashable: a page's tasks are tracked by page."""

    __hash__ = object.__hash__


def _page(web: bool, platform: ft.PagePlatform = ft.PagePlatform.WINDOWS) -> SimpleNamespace:
    return _Page(
        session=TrackedSession(),
        web=web,
        platform=platform,
        window=SimpleNamespace(prevent_close=False, on_event=None, destroy=AsyncMock()),
        on_disconnect=None,
        on_close=None,
        on_connect=None,
        run_task=MagicMock(name="run_task"),
    )


@pytest.fixture
def api():
    return MagicMock(spec=ApiClient)


@pytest.fixture
def events():
    return MagicMock(spec=EventsListener)


def _messages(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno == logging.INFO]


def test_release_session_stops_the_events_closes_the_client_and_logs_once(api, events, caplog):
    caplog.set_level(logging.INFO)
    release_session(api, events, "browser tab closed")
    events.stop.assert_called_once_with()
    api.close.assert_called_once_with()
    released = [m for m in _messages(caplog) if "released" in m]
    assert released == ["browser tab closed: connections, events stream and cached results released"]


@pytest.mark.parametrize(
    ("handler", "reason"),
    [("on_disconnect", "browser tab closed"), ("on_close", "web session expired")],
)
def test_a_web_session_end_releases_the_session_with_its_own_reason(api, events, caplog, handler, reason):
    caplog.set_level(logging.INFO)
    page = _page(web=True)
    wire_session_exit(page, api, events)
    getattr(page, handler)(SimpleNamespace())
    events.stop.assert_called_once_with()
    api.close.assert_called_once_with()
    assert any(m.startswith(reason + ":") for m in _messages(caplog))


def test_a_reconnect_reopens_the_client_and_restarts_the_events_stream(api, events):
    page = _page(web=True)
    wire_session_exit(page, api, events)
    page.on_connect(SimpleNamespace())
    api.reopen.assert_called_once_with()
    events.start.assert_called_once_with(page.run_task)


def test_on_web_the_window_is_left_alone(api, events):
    page = _page(web=True)
    wire_session_exit(page, api, events)
    assert page.window.prevent_close is False
    assert page.window.on_event is None


def test_on_desktop_the_window_asks_before_it_closes(api, events):
    page = _page(web=False)
    wire_session_exit(page, api, events)
    assert page.window.prevent_close is True
    assert page.window.on_event is not None


def test_on_android_there_is_no_window_to_close(api, events):
    page = _page(web=False, platform=ft.PagePlatform.ANDROID)
    wire_session_exit(page, api, events)
    assert page.window.prevent_close is False
    assert page.window.on_event is None


def test_closing_the_window_releases_cancels_the_download_and_destroys_the_window(api, events, monkeypatch):
    controller = MagicMock()
    monkeypatch.setattr(app_update, "controller", lambda: controller)
    page = _page(web=False)
    wire_session_exit(page, api, events)
    asyncio.run(page.window.on_event(SimpleNamespace(type=ft.WindowEventType.CLOSE)))
    api.close.assert_called_once_with()
    events.stop.assert_called_once_with()
    controller.cancel.assert_called_once_with()
    page.window.destroy.assert_awaited_once()


def test_closing_the_window_without_an_update_controller_still_destroys_it(api, events, monkeypatch):
    monkeypatch.setattr(app_update, "controller", lambda: None)
    page = _page(web=False)
    wire_session_exit(page, api, events)
    asyncio.run(page.window.on_event(SimpleNamespace(type=ft.WindowEventType.CLOSE)))
    page.window.destroy.assert_awaited_once()


def test_a_window_event_that_is_not_a_close_does_nothing(api, events, monkeypatch):
    controller = MagicMock()
    monkeypatch.setattr(app_update, "controller", lambda: controller)
    page = _page(web=False)
    wire_session_exit(page, api, events)
    other = next(kind for kind in ft.WindowEventType if kind is not ft.WindowEventType.CLOSE)
    asyncio.run(page.window.on_event(SimpleNamespace(type=other)))
    api.close.assert_not_called()
    controller.cancel.assert_not_called()
    page.window.destroy.assert_not_awaited()


def test_a_failed_release_at_window_close_is_logged_and_the_window_still_closes(api, events, caplog, monkeypatch):
    monkeypatch.setattr(app_update, "controller", lambda: None)
    api.close.side_effect = RuntimeError("pool broke")
    page = _page(web=False)
    wire_session_exit(page, api, events)
    with caplog.at_level(logging.ERROR):
        asyncio.run(page.window.on_event(SimpleNamespace(type=ft.WindowEventType.CLOSE)))
    page.window.destroy.assert_awaited_once()
    assert any("releasing the session at window close failed" in r.getMessage() for r in caplog.records)


class TrackedSession:
    """The session of a tracked page: tasks are tracked by session, which is held until it is deleted."""


class TrackedPage:
    """A web page with its session, as run_task sees them."""

    web = True
    platform = ft.PagePlatform.WINDOWS
    on_disconnect = None
    on_close = None
    on_connect = None

    def __init__(self):
        self.session = TrackedSession()

    def run_task(self, handler, *args, **kwargs):
        return ft.Page.run_task(self, handler, *args, **kwargs)


def _background_task(page, handler):
    """Flet's run_task, its loop left out: the test decides when each task finishes."""
    future = concurrent.futures.Future()
    return future


@pytest.fixture
def tracked(monkeypatch):
    """Page.run_task records its tasks for the test; monkeypatch puts Flet's own method back afterwards."""
    monkeypatch.setattr(ft.Page, "run_task", _background_task)
    session_exit.track_page_tasks()


def test_a_closed_tab_keeps_its_tasks_for_a_reconnect(tracked, api, events):
    page = TrackedPage()
    running = ft.Page.run_task(page, _background_task)
    wire_session_exit(page, api, events)
    page.on_disconnect(SimpleNamespace())
    assert not running.cancelled()
    page.on_connect(SimpleNamespace())
    assert not running.cancelled()


def test_deleting_a_session_cancels_the_tasks_its_page_still_runs(tracked):
    page = TrackedPage()
    looping = ft.Page.run_task(page, _background_task)
    finished = ft.Page.run_task(page, _background_task)
    finished.set_result(None)
    manager = SimpleNamespace(**{web_disconnect._SESSIONS: {"key": page.session}})

    async def delete_session(manager, key: str) -> None:
        getattr(manager, web_disconnect._SESSIONS).pop(key)

    asyncio.run(web_disconnect._ending_the_tasks_of(delete_session)(manager, "key"))
    assert looping.cancelled()
    assert not finished.cancelled()
    assert "key" not in getattr(manager, web_disconnect._SESSIONS)


def test_a_finished_task_is_forgotten_by_its_page(tracked):
    page = TrackedPage()
    future = ft.Page.run_task(page, _background_task)
    assert len(session_exit._session_tasks[page.session]) == 1
    future.set_result(None)
    assert len(session_exit._session_tasks[page.session]) == 0


def test_tracking_twice_wraps_run_task_once(tracked):
    wrapped = ft.Page.run_task
    session_exit.track_page_tasks()
    assert ft.Page.run_task is wrapped


def test_a_task_started_for_a_deleted_session_is_cancelled_at_once(tracked):
    page = TrackedPage()
    session_exit.end_session(page.session)
    late = ft.Page.run_task(page, _background_task)
    assert late.cancelled()
    assert page.session not in session_exit._session_tasks


def test_ending_a_session_without_tasks_cancels_nothing():
    assert session_exit.end_session(TrackedSession()) == 0


def test_ending_a_deleted_session_releases_its_client_stream_and_views(tracked, api, events):
    page = TrackedPage()
    page.views = [object()]
    wire_session_exit(page, api, events)
    session_exit.end_session(page.session)
    api.close.assert_called_once_with()
    events.stop.assert_called_once_with()
    assert page.views == []


async def _settle(turns: int = 5) -> None:
    """Let the loop run the scheduled saves to their next await."""
    for _ in range(turns):
        await asyncio.sleep(0)


async def _no_wait() -> None:
    await asyncio.sleep(0)


@pytest.mark.parametrize("event", [ft.WindowEventType.RESIZED, ft.WindowEventType.MOVED])
def test_moving_or_resizing_the_window_saves_its_geometry_once_still_and_does_not_close_it(
    api, events, event, monkeypatch
):
    remember = AsyncMock()
    monkeypatch.setattr(window_memory, "remember", remember)
    monkeypatch.setattr(session_exit, "_quiet_period", _no_wait)
    page = _page(web=False)
    wire_session_exit(page, api, events)

    async def send():
        await page.window.on_event(SimpleNamespace(type=event))
        await _settle()

    asyncio.run(send())
    remember.assert_awaited_once_with(page)
    page.window.destroy.assert_not_awaited()
    api.close.assert_not_called()


def test_a_burst_of_moves_and_resizes_is_saved_once(api, events, monkeypatch):
    remember = AsyncMock()
    monkeypatch.setattr(window_memory, "remember", remember)
    monkeypatch.setattr(session_exit, "_quiet_period", _no_wait)
    page = _page(web=False)
    wire_session_exit(page, api, events)
    burst = [ft.WindowEventType.RESIZED, ft.WindowEventType.MOVED, ft.WindowEventType.RESIZED]

    async def send():
        for kind in burst:
            await page.window.on_event(SimpleNamespace(type=kind))
        await _settle()

    asyncio.run(send())
    remember.assert_awaited_once_with(page)


def test_a_save_waits_until_the_window_has_been_still(api, events, monkeypatch):
    remember = AsyncMock()
    monkeypatch.setattr(window_memory, "remember", remember)
    page = _page(web=False)
    wire_session_exit(page, api, events)

    async def send_then_settle_then_still():
        still = asyncio.Event()

        async def wait_until_still():
            await still.wait()

        monkeypatch.setattr(session_exit, "_quiet_period", wait_until_still)
        await page.window.on_event(SimpleNamespace(type=ft.WindowEventType.MOVED))
        await _settle()
        assert remember.await_count == 0
        still.set()
        await _settle()

    asyncio.run(send_then_settle_then_still())
    remember.assert_awaited_once_with(page)


def test_closing_saves_the_last_geometry_before_the_window_is_destroyed(api, events, monkeypatch):
    order: list[str] = []
    remember = AsyncMock(side_effect=lambda _page: order.append("saved"))
    monkeypatch.setattr(window_memory, "remember", remember)
    monkeypatch.setattr(app_update, "controller", lambda: None)

    async def never_still():
        await asyncio.Event().wait()

    monkeypatch.setattr(session_exit, "_quiet_period", never_still)
    page = _page(web=False)
    page.window.destroy = AsyncMock(side_effect=lambda: order.append("destroyed"))
    wire_session_exit(page, api, events)

    async def send():
        await page.window.on_event(SimpleNamespace(type=ft.WindowEventType.MOVED))
        await page.window.on_event(SimpleNamespace(type=ft.WindowEventType.CLOSE))

    asyncio.run(send())
    assert order == ["saved", "destroyed"]


def test_a_failed_save_at_close_is_logged_and_the_window_still_closes(api, events, caplog, monkeypatch):
    class FailingPreferences:
        async def set(self, key, value):
            raise RuntimeError("disk full")

    monkeypatch.setattr(ft, "SharedPreferences", FailingPreferences)
    monkeypatch.setattr(app_update, "controller", lambda: None)
    page = _page(web=False)
    page.window.width, page.window.height, page.window.left, page.window.top = 600, 700, 10, 10
    wire_session_exit(page, api, events)
    with caplog.at_level(logging.WARNING):
        asyncio.run(page.window.on_event(SimpleNamespace(type=ft.WindowEventType.CLOSE)))
    page.window.destroy.assert_awaited_once()
    assert any("could not save the window geometry" in r.getMessage() for r in caplog.records)
