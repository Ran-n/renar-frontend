#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 04:48:25.676554
Revised: 2026/12/14 18:43:18.977438

Two home refreshes that overlap (a watched tap, a retry timer, "Try again"
while the first is still on its way): the answer of the older one must never
overwrite the newer list in the "home" cache, nor put its error on screen.
The older fetch is held open with events, so the overlap is real.
"""

import threading

import flet as ft
from test_home_view import FILM_ITEM, TV_ITEM, fake_full_page, make_home_api

import views.home.home_view as home_view_mod
from api_client import ApiError

PREFS = {"style": "rings", "season_color": None, "series_color": None, "episode_style": "plain"}


class _HeldFetch:
    """The first fetch is held until the test releases it, then gives `first_answer`'s result; later ones answer at once
    with the newer list."""

    def __init__(self, first_answer):
        self.first_answer = first_answer
        self.calls = 0
        self.entered = threading.Event()
        self.release = threading.Event()

    def __call__(self, api, lang):
        self.calls += 1
        if self.calls == 1:
            self.entered.set()
            self.release.wait(5)
            return self.first_answer()
        return True, PREFS, [FILM_ITEM]


def _older_refresh_held(monkeypatch, first_answer):
    """Runs the view's own first refresh on a thread and holds its fetch open. Returns (fetch, api, view, refresh,
    worker): `refresh` is the same function, to be called again as the newer refresh."""
    fetch = _HeldFetch(first_answer)
    monkeypatch.setattr(home_view_mod, "_fetch_home", fetch)
    page = fake_full_page()
    queued: list = []
    page.run_thread = lambda fn, *a, **k: queued.append(fn)
    api = make_home_api()
    view = home_view_mod.home_view(page, api)
    refresh = queued[0]
    worker = threading.Thread(target=refresh)
    worker.start()
    assert fetch.entered.wait(5)
    return fetch, api, view, refresh, worker


def _cached_item_lists(api) -> list[list]:
    return [call.args[1][2] for call in api.cache_set_changed.call_args_list if call.args[0] == "home"]


def test_the_older_answer_never_overwrites_the_newer_list_in_the_cache(monkeypatch):
    fetch, api, _view, refresh, worker = _older_refresh_held(monkeypatch, lambda: (True, PREFS, [TV_ITEM]))
    refresh()  # the newer refresh answers while the older one is still on its way
    fetch.release.set()
    worker.join(5)
    assert _cached_item_lists(api) == [[FILM_ITEM]]  # the older list was never written


def test_an_older_failure_puts_no_error_on_screen_once_a_newer_refresh_has_answered(monkeypatch):
    def fail():
        raise ApiError(500, "The server is busy, please try again")

    fetch, _api, view, refresh, worker = _older_refresh_held(monkeypatch, fail)
    refresh()
    fetch.release.set()
    worker.join(5)
    body = view.controls[0].content
    assert not any(isinstance(c, ft.TextButton) and c.content == "Try again" for c in body.controls)
