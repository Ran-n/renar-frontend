#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 15:03:08.685693
Revised: 2026/12/14 00:55:04.724465

Answers of the server to who is signed in, while something else happens.
"""

import threading
from types import SimpleNamespace

from views.auth.current_account import refresh_account


def answering(answer, meanwhile=lambda: None, token="tok"):
    """A server that takes long enough for `meanwhile` to happen."""

    def me():
        meanwhile()
        return answer

    return SimpleNamespace(token=token, me=me)


class Question:
    """A refresh under way in its own thread until `answer` is called."""

    def __init__(self, page, answer):
        self._asked, self._answered = threading.Event(), threading.Event()
        server = answering(answer, self._wait)
        self._thread = threading.Thread(target=refresh_account, args=(page, server), daemon=True)
        self._thread.start()
        assert self._asked.wait(30)

    def _wait(self):
        self._asked.set()
        assert self._answered.wait(30)

    def answer(self):
        self._answered.set()
        self._thread.join(30)
