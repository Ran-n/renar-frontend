#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 09:43:33.356071
Revised: 2026/11/25 09:43:59.626158

Tests for android_restart.py: the app opened again in the process Android kept.

Drives Flet's own bridge server through a restart, with only `dart_bridge`
(a module of the packaged interpreter) faked. Without install() the second
session's run_thread never runs: Flet shuts the shared thread pool down with
the first session.
"""

import asyncio
import importlib
import sys
import threading
from types import ModuleType, SimpleNamespace

import msgpack
import pytest
from flet.messaging.protocol import MessageAction

import android_restart

_SERVER_MODULE = "flet.messaging.flet_dart_bridge_server"


class FakeBridge(ModuleType):
    """`dart_bridge`: keeps the handlers Flet registers, drops what it sends."""

    def __init__(self):
        super().__init__("dart_bridge")
        self.handlers = {}
        self.restart_handlers = []

    def set_enqueue_handler_func(self, port, handler):
        self.handlers[port] = handler

    def send_bytes(self, port, payload):
        return True

    def add_session_restart_handler(self, handler):
        self.restart_handlers.append(handler)


@pytest.fixture
def bridge(monkeypatch):
    fake = FakeBridge()
    monkeypatch.setitem(sys.modules, "dart_bridge", fake)
    monkeypatch.delitem(sys.modules, _SERVER_MODULE, raising=False)
    yield fake
    sys.modules.pop(_SERVER_MODULE, None)


@pytest.fixture
def no_bridge(monkeypatch):
    monkeypatch.setitem(sys.modules, "dart_bridge", None)
    monkeypatch.delitem(sys.modules, _SERVER_MODULE, raising=False)


def _register(bridge, port):
    """What a Flutter client sends first."""
    body = {"session_id": None, "page_name": "", "page": {"route": "/"}}
    bridge.handlers[port](b"\x00" + msgpack.packb([MessageAction.REGISTER_CLIENT.value, body]))


async def _until(condition):
    """Give the loop up to five seconds to make `condition` true."""
    deadline = asyncio.get_running_loop().time() + 5
    while not condition() and asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(0.01)


async def _open_twice(bridge, main, ended):
    """Start Flet's bridge server, reopen it on another port, then close it."""
    start = getattr(importlib.import_module("flet.app"), "__run_dart_bridge_server")
    server = await start(port=1, main=main)
    try:
        _register(bridge, 1)
        await _until(lambda: ended(1))
        bridge.restart_handlers[0]({"protocol": 2})
        # the old server lets go of its port once it has closed
        await _until(lambda: 2 in bridge.handlers and bridge.handlers[1] is None)
        _register(bridge, 2)
        await _until(lambda: ended(2))
    finally:
        await server.close()


def _threads_run_by_each_session(bridge):
    ran, failed = [], []

    async def main(page):
        # run_thread's pool refuses on the loop, so its error lands here
        page.loop.set_exception_handler(lambda loop, ctx: failed.append(ctx.get("exception")))
        page.run_thread(lambda: ran.append(threading.current_thread() is threading.main_thread()))

    asyncio.run(_open_twice(bridge, main, lambda n: len(ran) + len(failed) >= n))
    return ran, [str(err) for err in failed]


@pytest.mark.regression
def test_the_reopened_session_still_runs_threads(bridge):
    android_restart.install()
    assert _threads_run_by_each_session(bridge) == ([False, False], [])


def test_flet_still_needs_the_patch(bridge):
    # When this fails, Flet fixed it: drop android_restart.py.
    assert _threads_run_by_each_session(bridge) == ([False], ["cannot schedule new futures after shutdown"])


def test_each_server_gets_its_own_pool_and_install_is_idempotent(bridge):
    server_class = importlib.import_module(_SERVER_MODULE).FletDartBridgeServer
    android_restart.install()
    once = server_class.__init__
    android_restart.install()
    assert server_class.__init__ is once

    shared = object()
    first, second = (server_class(loop=SimpleNamespace(), port=p, executor=shared) for p in (1, 2))
    assert first.executor is not second.executor
    assert shared not in (first.executor, second.executor)


def test_without_the_bridge_there_is_nothing_to_do(no_bridge):
    android_restart.install()
    assert _SERVER_MODULE not in sys.modules
