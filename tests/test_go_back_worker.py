#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 04:48:25.559987
Revised: 2026/12/14 04:48:25.559987

go_back() from the places it is really called from: the UI loop and a
worker thread (the block flow runs confirm_block's on_done on a worker). A
worker has no running event loop, so page.navigate() raises there; the page
below reproduces that, and runs page.run_task / page.run_thread the way Flet
does: on the page's own loop, and on a real thread.
"""

import asyncio
import threading

from tests_support_social import fake_page, make_api

from views.social.block_action import confirm_block
from views.ui import go_back


class _LoopPage:
    """A fake page with a real event loop on its own thread."""

    def __init__(self, views: tuple[str, ...]):
        self.page = fake_page(views)
        self.routes: list[str] = []
        self.futures: list = []
        self.threads: list[threading.Thread] = []
        self.loop = asyncio.new_event_loop()
        self.loop_thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.loop_thread.start()
        self.page.push_route = self._push_route
        self.page.run_task = self._run_task
        self.page.navigate = self._navigate
        self.page.run_thread = self._run_thread

    async def _push_route(self, route: str) -> None:
        self.routes.append(route)

    def _run_task(self, handler, *args, **kwargs):
        future = asyncio.run_coroutine_threadsafe(handler(*args, **kwargs), self.loop)
        self.futures.append(future)
        return future

    @staticmethod
    def _navigate(route: str) -> None:
        asyncio.get_running_loop()  # raises "no running event loop" off the loop, as Flet's navigate does

    def _run_thread(self, fn, *args, **kwargs):
        thread = threading.Thread(target=fn, args=args, kwargs=kwargs, daemon=True)
        self.threads.append(thread)
        thread.start()

    def settle(self) -> None:
        """Waits for every worker thread and every scheduled navigation to finish."""
        for thread in self.threads:
            thread.join(timeout=5)
        for future in self.futures:
            future.result(timeout=5)

    def call_on_loop(self, fn, *args) -> None:
        """Runs `fn` on the page's loop, as a click handler would."""

        async def _on_loop():
            fn(*args)

        asyncio.run_coroutine_threadsafe(_on_loop(), self.loop).result(timeout=5)

    def close(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.loop_thread.join(timeout=5)
        self.loop.close()

    @property
    def route_stack(self) -> list[str]:
        return [view.route for view in self.page.views]


def _from_worker(fn, *args) -> None:
    worker = threading.Thread(target=fn, args=args)
    worker.start()
    worker.join(timeout=5)


def test_go_back_from_a_worker_thread_pops_and_navigates():
    pages = _LoopPage(("/social", "/title", "/user"))
    try:
        _from_worker(go_back, pages.page, "/social")
        pages.settle()
        assert pages.route_stack == ["/social", "/title"]
        assert pages.routes == ["/title"]
    finally:
        pages.close()


def test_go_back_from_the_ui_loop_pops_and_navigates():
    pages = _LoopPage(("/social", "/title", "/user"))
    try:
        pages.call_on_loop(go_back, pages.page, "/social")
        pages.settle()
        assert pages.route_stack == ["/social", "/title"]
        assert pages.routes == ["/title"]
    finally:
        pages.close()


def test_go_back_from_a_worker_with_no_history_navigates_to_the_fallback():
    pages = _LoopPage(("/user",))
    try:
        _from_worker(go_back, pages.page, "/social")
        pages.settle()
        assert pages.route_stack == ["/user"]  # nothing popped
        assert pages.routes == ["/social"]
    finally:
        pages.close()


def test_a_worker_go_back_pops_nothing_until_the_navigation_runs_on_the_loop():
    pages = _LoopPage(("/social", "/user"))
    try:
        pages.page.run_task = lambda handler, *a, **k: None  # the navigation is never scheduled
        _from_worker(go_back, pages.page, "/social")
        assert pages.route_stack == ["/social", "/user"]
    finally:
        pages.close()


def test_the_block_flow_from_a_worker_pops_the_profile_and_goes_back():
    pages = _LoopPage(("/social", "/user"))
    try:
        api = make_api()
        confirm_block(pages.page, api, 7, "bob", on_done=lambda: go_back(pages.page, "/social"))
        dialog = pages.page.open_dialogs[0]
        dialog.actions[1].on_click(None)  # Block: run_action runs the call on a real worker thread
        pages.settle()
        api.block_user.assert_called_once_with(7)
        assert pages.route_stack == ["/social"]
        assert pages.routes == ["/social"]
    finally:
        pages.close()
