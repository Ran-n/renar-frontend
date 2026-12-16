#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:23:04.000000
Revised: 2026/12/14 17:33:03.592469


NewestSave (Home's style pickers): one request on the wire at a time, the newest
choice is the one sent last, an answer to an overtaken choice is not the page's
answer, and a choice equal to the newest one sends nothing. The API is a MagicMock
and worker threads run inline; a choice made from inside a send is the reader's
next pick while the first request is on its way.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

from api_client import ApiClient, ApiError
from views.home.newest_save import NewestSave


def _page() -> SimpleNamespace:
    return SimpleNamespace(
        route="/home-progress-style",
        _renar_lang="en",
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        update=lambda: None,
    )


def _saves(send, initial: str = "a") -> NewestSave:
    return NewestSave(_page(), MagicMock(spec=ApiClient), send, initial=initial)


class TestNewestSave:
    def test_a_choice_made_while_one_is_on_its_way_goes_out_after_it_and_is_the_last_saved(self):
        sent: list[str] = []
        outcomes: list[tuple] = []
        saves = None

        def send(value):
            sent.append(value)
            if value == "b":
                saves.choose("c", on_done)  # the reader picks again while "b" is on its way
            return {"value": value}

        def on_done(answer, error, newest):
            outcomes.append((answer, error, newest))

        saves = _saves(send)
        saves.choose("b", on_done)
        assert sent == ["b", "c"]
        assert outcomes == [({"value": "b"}, None, False), ({"value": "c"}, None, True)]

    def test_an_overtaken_failure_is_reported_and_the_newest_choice_still_goes_out(self):
        sent: list[str] = []
        outcomes: list[tuple] = []
        saves = None

        def send(value):
            sent.append(value)
            if value == "b":
                saves.choose("c", on_done)
                raise ApiError(500, "boom")
            return {"value": value}

        def on_done(answer, error, newest):
            outcomes.append((answer, error is not None, newest))

        saves = _saves(send)
        saves.choose("b", on_done)
        assert sent == ["b", "c"]
        assert outcomes == [(None, True, False), ({"value": "c"}, False, True)]

    def test_a_failed_newest_choice_leaves_the_stored_value_as_the_one_to_compare_with(self):
        sent: list[str] = []
        outcomes: list[tuple] = []

        def send(value):
            sent.append(value)
            if value == "b":
                raise ApiError(500, "boom")
            return {"value": value}

        saves = _saves(send, initial="a")
        saves.choose("b", lambda answer, error, newest: outcomes.append((error is not None, newest)))
        assert outcomes == [(True, True)]
        saves.choose("a", lambda answer, error, newest: None)  # the server still holds "a": nothing to send
        assert sent == ["b"]
        saves.choose("c", lambda answer, error, newest: None)
        assert sent == ["b", "c"]

    def test_choosing_the_newest_value_again_or_the_stored_one_sends_nothing(self):
        sent: list[str] = []
        saves = _saves(lambda value: sent.append(value) or {"value": value}, initial="a")
        saves.choose("a", lambda answer, error, newest: None)
        saves.choose("b", lambda answer, error, newest: None)
        saves.choose("b", lambda answer, error, newest: None)
        assert sent == ["b"]


class TestResetToStored:
    """A reload (Home's progress page fills again) hands over the value the account holds now."""

    def test_when_idle_the_stored_value_is_the_confirmed_and_the_newest_choice(self):
        sent: list[str] = []
        saves = _saves(lambda value: sent.append(value) or {"value": value}, initial="a")
        saves.reset_to("z")
        assert saves.confirmed == "z"
        saves.choose("a", lambda answer, error, newest: None)  # "a" is no longer the stored value: it is sent
        assert sent == ["a"]

    def test_while_a_request_is_on_its_way_its_answer_decides_and_the_reset_waits(self):
        saves = None

        def send(value):
            if value == "b":
                saves.reset_to("z")  # the reload lands while "b" is on the wire: it must not clobber that request
                raise RuntimeError("refused")  # the request fails: what it leaves is the value before it, not "z"
            return value

        saves = _saves(send, initial="a")
        saves.choose("b", lambda answer, error, newest: None)
        assert saves.confirmed == "a"

    def test_a_failed_save_after_a_reload_goes_back_to_the_reloaded_value(self):
        def send(value):
            if value == "bad":
                raise RuntimeError("refused")
            return value

        saves = _saves(send)
        saves.reset_to("z")
        saves.choose("bad", lambda answer, error, newest: None)
        assert saves.confirmed == "z"
