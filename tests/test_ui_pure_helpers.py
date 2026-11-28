#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:00:27.372089
Revised: 2026/11/25 14:05:22.955480

Tests for views/ui.py helpers that only touch page state/session (not a
real control tree) — complements tests/test_ui_helpers.py, which already
covers open_user_profile/back_button with the same FakePage approach.
"""

from api_client import ApiError
from views.ui import (
    handle_401,
    is_valid_hex_color,
    navigate_safe,
)


class TestIsValidHexColor:
    def test_accepts_lowercase_six_digit_hex(self):
        assert is_valid_hex_color("#a1b2c3") is True

    def test_accepts_uppercase_six_digit_hex(self):
        assert is_valid_hex_color("#A1B2C3") is True

    def test_rejects_missing_hash(self):
        assert is_valid_hex_color("a1b2c3") is False

    def test_rejects_three_digit_shorthand(self):
        assert is_valid_hex_color("#abc") is False

    def test_rejects_eight_digit_with_alpha(self):
        assert is_valid_hex_color("#a1b2c3ff") is False

    def test_rejects_non_hex_characters(self):
        assert is_valid_hex_color("#zzzzzz") is False

    def test_rejects_empty_string(self):
        assert is_valid_hex_color("") is False

    def test_rejects_trailing_whitespace(self):
        assert is_valid_hex_color("#a1b2c3 ") is False


class FakePage:
    def __init__(self):
        self.run_task_calls: list = []

    def run_task(self, coro_fn) -> None:
        self.run_task_calls.append(coro_fn)


class FakeApi:
    def __init__(self):
        self.logged_out = False

    def logout(self) -> None:
        self.logged_out = True


class TestNavigateSafe:
    def test_schedules_navigation_via_run_task(self):
        page = FakePage()
        navigate_safe(page, "/library")
        assert len(page.run_task_calls) == 1


class TestHandle401:
    def test_401_logs_out_and_navigates_returns_true(self):
        page = FakePage()
        api = FakeApi()
        handled = handle_401(page, api, ApiError(401, "Not authenticated"))
        assert handled is True
        assert api.logged_out is True
        assert len(page.run_task_calls) == 1

    def test_non_401_is_left_for_the_caller(self):
        page = FakePage()
        api = FakeApi()
        handled = handle_401(page, api, ApiError(404, "Not found"))
        assert handled is False
        assert api.logged_out is False
        assert page.run_task_calls == []
