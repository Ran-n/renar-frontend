#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:13.392075
Revised: 2026/12/14 04:34:25.379993

Tests for the navigation helpers in views/ui.py: open_user_profile and
back_button. Both only touch page.session/page.views/page.navigate, so a
minimal fake Page is enough — no running Flet app needed.
"""

import asyncio
from types import SimpleNamespace

import flet as ft

from views.ui import back_button, go_back, open_user_profile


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

    def run_task(self, handler) -> None:
        asyncio.run(handler())  # the page's loop, run to completion here

    async def push_route(self, route: str) -> None:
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


def test_go_back_pops_to_previous_view():
    page = FakePage(["/title", "/user"])
    go_back(page, fallback="/social")
    assert [v.route for v in page.views] == ["/title"]
    assert page.navigated == ["/title"]


def test_go_back_uses_fallback_when_history_is_empty():
    page = FakePage(["/user"])
    go_back(page, fallback="/social")
    assert [v.route for v in page.views] == ["/user"]
    assert page.navigated == ["/social"]


class TestTagPill:
    """Display-only labels are filled pills, not ft.Chip: since Flet 1.0 a
    chip with no tap handler is drawn disabled (outline only, dimmed text),
    which is what the genre list looked like after the upgrade."""

    def test_is_a_filled_container_with_readable_text(self):
        from views.ui import tag_pill

        pill = tag_pill("Drama · 3")
        assert isinstance(pill, ft.Container)
        assert not isinstance(pill, ft.Chip)
        assert pill.bgcolor == ft.Colors.SURFACE_CONTAINER_HIGHEST
        assert pill.content.value == "Drama · 3"
        assert pill.content.color == ft.Colors.ON_SURFACE
        assert pill.on_click is None

    def test_size_is_passed_to_the_text(self):
        from views.ui import tag_pill

        assert tag_pill("x", size=11).content.size == 11
        assert tag_pill("x").content.size is None
