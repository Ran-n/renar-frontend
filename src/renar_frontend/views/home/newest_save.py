#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:23:04.000000
Revised: 2026/12/14 04:43:09.909841

The newest choice of one setting wins (Home's progress and episode label
style pages). The server answers requests in no fixed order, so two quick
picks could end with the older value stored: here a choice made while a
request is on its way waits for that request, and is sent when it is
answered. One request is on the wire at a time, so the server ends on the
last choice the reader made.
"""

import threading
from collections.abc import Callable

import flet as ft

from api_client import ApiClient
from i18n import tr
from views.ui import run_action

# (answer, error, newest): the server's answer and no error, or None and the line to show for a failed request;
# `newest` is False for an answer or failure to a choice a newer one has overtaken (that newer one is still sent)
Done = Callable[[object, str | None, bool], None]


class NewestSave:
    """The sends of one setting. ``send(value)`` makes the request and returns the server's answer."""

    def __init__(self, page: ft.Page, api: ApiClient, send: Callable[[object], object], *, initial: object):
        self._page = page
        self._api = api
        self._send = send
        self._lock = threading.Lock()
        self._seq = 0  # the number of the newest choice
        self._value = initial  # the newest choice's value: the stored one until the reader chooses
        self._confirmed = initial  # the last value the server answered to
        self._on_done: Done = lambda answer, error, newest: None
        self._on_its_way = False  # one request on the wire at a time

    @property
    def confirmed(self) -> object:
        """The last value the server answered to: where a picker goes back to when the newest choice fails."""
        with self._lock:
            return self._confirmed

    def reset_to(self, stored: object) -> None:
        """Takes `stored`, the value the account holds now (a reload fetched it), as both the confirmed value and the
        newest choice. Nothing changes while a request is on its way: that request's answer sets both."""
        with self._lock:
            if self._on_its_way:
                return
            self._confirmed = stored
            self._value = stored

    def choose(self, value: object, on_done: Done) -> None:
        """Make ``value`` the newest choice and send it, unless it is the newest already. ``on_done`` hears how the
        choice ended. A choice made while a request is on its way is sent once that one is answered."""
        with self._lock:
            if value == self._value:
                return
            self._seq += 1
            self._value = value
            self._on_done = on_done
            if self._on_its_way:
                return
            self._on_its_way = True
            seq = self._seq
        self._post(seq, value)

    def _post(self, seq: int, value: object) -> None:
        answer: dict = {}

        def action() -> None:
            answer["value"] = self._send(value)

        run_action(
            self._page,
            self._api,
            action,
            on_error=lambda message: self._answered(seq, value, None, error=message),
            unreachable_msg=tr(self._page)("Cannot reach server"),
            on_success=lambda: self._answered(seq, value, answer.get("value"), error=None),
        )

    def _answered(self, seq: int, value: object, answer: object, *, error: str | None) -> None:
        with self._lock:
            superseded = self._seq != seq
            on_done = self._on_done
            if error is None:
                self._confirmed = value  # the server holds this one now, newest or not
            elif not superseded:
                self._value = self._confirmed  # the newest choice failed: what is stored is the value to show
            if superseded:
                next_seq, next_value = self._seq, self._value
            else:
                self._on_its_way = False
        on_done(answer, error, not superseded)
        if superseded:
            self._post(next_seq, next_value)  # the newest choice goes out now, whatever the older one did
