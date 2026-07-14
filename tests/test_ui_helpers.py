#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:13.392075
Revised: 2026/07/12 03:02:13.392075

Tests for the navigation helpers in views/ui.py: open_user_profile and
back_button. Both only touch page.session/page.views/page.navigate, so a
minimal fake Page is enough — no running Flet app needed.
"""

from types import SimpleNamespace

import flet as ft

from views.ui import back_button, open_user_profile


class FakeStore:
    def __init__(self):
        self.data = {}

    def set(self, key, value):
        self.data[key] = value


class FakePage:
    def __init__(self, view_routes: list[str]):
        self.session = SimpleNamespace(store=FakeStore())
        self.views = [SimpleNamespace(route=r) for r in view_routes]
        self.navigated: list[str] = []

    def navigate(self, route: str) -> None:
        self.navigated.append(route)


def test_open_user_profile_stores_id_and_navigates():
    page = FakePage(["/social"])
    open_user_profile(page, 42)
    assert page.session.store.data["profile_user_id"] == 42
    assert page.navigated == ["/user"]


def test_back_button_pops_to_previous_view():
    page = FakePage(["/library", "/title", "/user"])
    btn = back_button(page, fallback="/social")
    assert isinstance(btn, ft.IconButton)
    btn.on_click(None)
    assert [v.route for v in page.views] == ["/library", "/title"]
    assert page.navigated == ["/title"]


def test_back_button_uses_fallback_when_history_is_empty():
    page = FakePage(["/user"])  # deep link: /user is the only view
    btn = back_button(page, fallback="/social")
    btn.on_click(None)
    assert [v.route for v in page.views] == ["/user"]  # nothing popped
    assert page.navigated == ["/social"]
