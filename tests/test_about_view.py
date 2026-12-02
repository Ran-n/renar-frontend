#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/11/30 07:03:06.234637

Tests for views/profile/about_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient
from views.profile.about_view import about_view


class FakePage(SimpleNamespace):
    """SimpleNamespace subclass so branding.py's WeakKeyDictionary can hold it."""

    __hash__ = object.__hash__


def fake_page(theme_mode=ft.ThemeMode.DARK) -> FakePage:
    page = FakePage()
    page._renar_lang = "en"
    page.theme_mode = theme_mode
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.views = []
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    return page


def make_api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    return api


class TestAboutViewConstruction:
    def test_route_is_about(self):
        view = about_view(fake_page(), make_api())
        assert view.route == "/about"

    def test_has_appbar_with_back_button(self):
        view = about_view(fake_page(), make_api())
        assert view.appbar is not None
        assert view.appbar.leading is not None

    def test_has_single_column_control(self):
        view = about_view(fake_page(), make_api())
        assert len(view.controls) == 1
        assert isinstance(view.controls[0], ft.Column)

    def test_dark_theme_creates_view(self):
        view = about_view(fake_page(ft.ThemeMode.DARK), make_api())
        assert view is not None

    def test_light_theme_creates_view(self):
        view = about_view(fake_page(ft.ThemeMode.LIGHT), make_api())
        assert view is not None

    def test_content_has_hero_card_and_cards(self):
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        assert len(content.controls) >= 3

    def test_appbar_brand_ref_starts_with_zero_opacity(self):
        view = about_view(fake_page(), make_api())
        appbar_title = view.appbar.title
        assert isinstance(appbar_title, ft.Container)
        assert appbar_title.opacity == 0

    def test_scroll_mode_is_auto(self):
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        assert content.scroll == ft.ScrollMode.AUTO

    def test_content_has_on_scroll_handler(self):
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        assert content.on_scroll is not None

    def test_footer_text_present(self):
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        footer = content.controls[-1]
        assert isinstance(footer, ft.Container)
        assert isinstance(footer.content, ft.Text)
        assert "journey" in footer.content.value

    def test_on_content_scroll_updates_refs(self):
        """Halfway down the collapse range the hero is half faded and 6% smaller,
        and the app bar brand is half shown."""
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        hero = content.controls[0]
        brand = view.appbar.title
        with patch.object(ft.Control, "update", lambda self, *a, **k: None):
            content.on_scroll(SimpleNamespace(pixels=45.0))
        assert hero.opacity == pytest.approx(0.5)
        assert hero.scale == pytest.approx(0.94)
        assert brand.opacity == pytest.approx(0.5)

    def test_on_content_scroll_clamps_at_the_collapsed_end(self):
        """Past the collapse range the hero is gone and the brand is fully shown."""
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        hero = content.controls[0]
        brand = view.appbar.title
        with patch.object(ft.Control, "update", lambda self, *a, **k: None):
            content.on_scroll(SimpleNamespace(pixels=10_000.0))
        assert hero.opacity == 0
        assert hero.scale == pytest.approx(0.88)
        assert brand.opacity == 1

    def test_on_content_scroll_back_at_the_top_restores_the_hero(self):
        view = about_view(fake_page(), make_api())
        content = view.controls[0]
        hero = content.controls[0]
        brand = view.appbar.title
        with patch.object(ft.Control, "update", lambda self, *a, **k: None):
            content.on_scroll(SimpleNamespace(pixels=10_000.0))
            content.on_scroll(SimpleNamespace(pixels=0.0))
        assert hero.opacity == 1
        assert hero.scale == 1
        assert brand.opacity == 0
