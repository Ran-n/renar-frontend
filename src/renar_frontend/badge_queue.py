#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:19:57.826301
Revised: 2026/12/23 16:26:57.549929

The badges whose full-screen card is still to show in this session. Asks the
server for them after sign-in and when it says one was earned, and opens the
card on the next signed-in screen. The card is views/profile/badge_card_view.py;
which badges have one is the server's choice.
"""

import logging
from collections.abc import Callable

import flet as ft

from api_client import ApiClient

_log = logging.getLogger(__name__)

CARD_ROUTE = "/badge-earned"


class BadgeQueue:
    """`open_card` shows CARD_ROUTE; it is called from worker threads too.
    `may_show(route)` says whether a card may cover that screen."""

    def __init__(self, page: ft.Page, api: ApiClient, *, open_card: Callable[[], None], may_show: Callable) -> None:
        self._page, self._api = page, api
        self._open_card, self._may_show = open_card, may_show
        self.reset()

    def reset(self) -> None:
        """Forget everything: another account may sign in next."""
        self._queue: list[dict] = []
        self._offered: set[int] = set()  # a card is offered once per session, even if marking it seen failed
        self._asked = False
        self._waiting = False  # cards to show, and no screen that takes them yet

    @property
    def current(self) -> dict | None:
        return self._queue[0] if self._queue else None

    def on_screen(self, route: str | None) -> None:
        """A signed-in session shows `route`: ask once, and show what waited for a screen like this."""
        if not self._asked:
            self._asked = True
            self.check()
        self._show(route)

    def check(self) -> None:
        self._page.run_thread(self._fetch)

    def _fetch(self) -> None:
        try:
            unseen = self._api.unseen_badges()
        except Exception as err:
            # the next earned badge or the next start asks again
            _log.warning("could not ask for new badges: %s", type(err).__name__)
            return
        fresh = [badge for badge in unseen if badge["id"] not in self._offered]
        if not fresh:
            return
        self._offered.update(badge["id"] for badge in fresh)
        self._queue += fresh
        self._waiting = True
        self._show(self._page.route)

    def _show(self, route: str | None) -> None:
        if self._waiting and route != CARD_ROUTE and self._may_show(route):
            self._waiting = False
            self._open_card()

    def finish(self) -> None:
        """The current card was closed: take it off and tell the server. Blocking: call it from a worker thread."""
        if not self._queue:
            return
        badge = self._queue.pop(0)
        try:
            self._api.mark_badges_seen([badge["id"]])
        except Exception as err:
            _log.warning("could not mark badge %s seen, the next start shows it again: %s", badge["id"], err)

    def leave(self) -> None:
        """The card screen was left for another one with cards still in the queue: they come on the next screen."""
        self._waiting = bool(self._queue)
