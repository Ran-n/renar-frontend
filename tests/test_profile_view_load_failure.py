#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:50:09.295584
Revised: 2026/12/13 22:50:09.295584

Tests for views/profile/profile_view.py when the profile cannot be painted: a
malformed profile shows the error with a "Try again" instead of a blank screen,
and that retry reloads on a worker thread.
"""

from unittest.mock import MagicMock

import flet as ft
import pytest
from test_profile_view import MINIMAL_SERVER, MINIMAL_SOCIAL, MINIMAL_STATS, MINIMAL_USER, fake_page, make_api

from views.profile.profile_view import profile_view


def _walk(ctrl):
    yield ctrl
    for child in getattr(ctrl, "controls", None) or []:
        yield from _walk(child)
    content = getattr(ctrl, "content", None)
    if content is not None and not isinstance(content, str):
        yield from _walk(content)


def _texts(root) -> list[str]:
    return [c.value for c in _walk(root) if isinstance(c, ft.Text) and c.value]


def _buttons(root) -> list:
    return [c for c in _walk(root) if isinstance(c, ft.OutlinedButton)]


def _api_for_a_profile_without_email() -> MagicMock:
    user = {k: v for k, v in MINIMAL_USER.items() if k != "email"}
    return make_api(user, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)


@pytest.fixture
def server_answers_without_email(monkeypatch):
    """The account read succeeds, so the failure is the painting of the profile itself (its email row)."""
    user = {k: v for k, v in MINIMAL_USER.items() if k != "email"}
    monkeypatch.setattr("views.profile.profile_view.refresh_account", lambda page, api: user)


class TestProfileFillFailure:
    def test_a_profile_that_cannot_be_painted_shows_the_error_not_a_blank_screen(self, server_answers_without_email):
        view = profile_view(fake_page(), _api_for_a_profile_without_email())
        content = view.controls[0]
        assert any("Something went wrong" in t for t in _texts(content))
        assert any(b.content == "Try again" for b in _buttons(content))

    def test_try_again_reloads_on_a_worker_thread_instead_of_inline(self, server_answers_without_email):
        api = _api_for_a_profile_without_email()
        page = fake_page()
        view = profile_view(page, api)
        retry_button = next(b for b in _buttons(view.controls[0]) if b.content == "Try again")
        queued = []
        page.run_thread = lambda fn, *a, **k: queued.append(fn)
        api.stats.reset_mock()
        retry_button.on_click(None)
        api.stats.assert_not_called()
        assert len(queued) == 1
        assert isinstance(view.controls[0].controls[0], ft.Row), "the loading placeholder replaces the error"
