#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 13:12:11.082958
Revised: 2026/12/23 13:12:11.082958

The testers' "First crew" line on both profile screens (views/profile/crew_line.py)
and the wording of premium given for life (media_labels.premium_end_label).
"""

import flet as ft
import pytest
from test_profile_view import MINIMAL_SERVER, MINIMAL_SOCIAL, MINIMAL_STATS, fake_page, make_api
from test_profile_view import MINIMAL_USER as OWN_USER
from test_user_profile_view import MINIMAL_USER as OTHER_USER
from test_user_profile_view import build_view

from media_labels import premium_end_label
from views.profile.profile_view import profile_view

_LINE = "First crew: helped test Renar before its release"
_FOREVER = "9999-01-01T00:00:00Z"


def _texts(control) -> list[str]:
    """Every text shown under a control, whatever holds it."""
    found = [control.value] if isinstance(control, ft.Text) else []
    held = [getattr(control, name, None) for name in ("content", "title", "subtitle")]
    for child in [*(getattr(control, "controls", None) or []), *held]:
        if isinstance(child, ft.Control):
            found += _texts(child)
    return found


def _own_profile(**fields) -> list[str]:
    api = make_api({**OWN_USER, **fields}, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
    return _texts(profile_view(fake_page(), api).controls[0])


@pytest.mark.parametrize("is_tester", [True, False])
def test_own_profile_shows_the_line_only_to_a_tester(is_tester):
    assert (_LINE in _own_profile(is_tester=is_tester)) is is_tester


@pytest.mark.parametrize("is_tester", [True, False])
def test_another_profile_shows_the_line_only_for_a_tester(is_tester):
    view, _, _ = build_view(user={**OTHER_USER, "is_me": False, "is_tester": is_tester})
    assert (_LINE in _texts(view.controls[0])) is is_tester


def test_an_older_server_that_sends_no_mark_shows_no_line():
    assert _LINE not in _own_profile()


def test_premium_for_life_is_not_a_date_in_the_profile():
    texts = _own_profile(is_premium=True, premium_until=_FOREVER)
    assert "Yours for life" in texts
    assert not any("9999" in text for text in texts)


def test_premium_that_ends_keeps_its_date():
    assert premium_end_label("2027-01-05T12:00:00Z", str) == "Active until 05 Jan 2027"
