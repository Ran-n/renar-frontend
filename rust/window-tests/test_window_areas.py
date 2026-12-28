#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:26.418091
Revised: 2026/12/29 00:26:38.097463

The real Windows program, pressed as a reader presses it, before every push and release (docs/development.md, "Tests").
Each area is a test; the last ones say whether any write or screen of the app was left out. `RENAR_SHOW_TEST_WINDOW=1`
shows the windows.
"""

import json
import re

import pytest
import window_writes
from window_proxy import Asked, Proxy, template
from window_run import AREAS, RUST, Played

pytestmark = [pytest.mark.window]

# What no area can reach, and why. A new write or screen belongs in an area, not here.
UNSENT = {
    "PUT /media/*/rewatch-events/*/place": "no screen asks where a rewatch was watched, only where the first watch was",
}
UNSEEN: dict[str, str] = {}
# a write the server has and the app has no use for
_UNUSED = {"PUT /badges/showcase"}


@pytest.mark.parametrize("area", AREAS)
def test_every_action_works(played: Played, area: str) -> None:
    played.areas[area].result()


def _of_a_whole_run(played: Played) -> Played:
    if not played.is_whole:
        pytest.skip("only a run where every area played to its end can say what is missing")
    return played


def test_every_write_of_the_app_was_sent(played: Played) -> None:
    sent = _of_a_whole_run(played).writes
    missing = {write for write in window_writes.writes() if not any(map(template(write).fullmatch, sent))}
    assert missing == set(UNSENT), "a write of the app has no window test, or one listed as unsent has one now"


def test_every_screen_of_the_app_was_open(played: Played) -> None:
    missing = window_writes.screens() - _of_a_whole_run(played).screens
    assert missing == set(UNSEEN), "a screen of the app has no window test, or one listed as unseen has one now"


def test_no_space_between_neighbours_is_lost(played: Played) -> None:
    lost = _of_a_whole_run(played).lost_spaces
    assert not lost, "a rule takes away the space another one gives:\n" + "\n".join(sorted(lost))


def test_a_write_the_server_refused_is_none_of_the_sent() -> None:
    proxy = Proxy("http://127.0.0.1:9")
    try:
        proxy.asked += [Asked("PUT", "/kept", 204), Asked("PUT", "/refused", 422), Asked("GET", "/read", 200)]
        assert proxy.taken() == {"PUT /kept"}
    finally:
        proxy.stop()


def test_no_write_escapes_the_reading_of_the_code() -> None:
    """The app's own list of the server's routes, which its tests hold to be complete, says the same."""
    routes = json.loads((RUST / "crates/platform/api/tests/routes.json").read_text(encoding="utf-8"))
    named = [one["route"] for one in routes]
    known = {re.sub(r"\{[^}]*\}", "*", route) for route in named if not route.startswith("GET ")}
    assert window_writes.writes() == known - _UNUSED
