#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/08/28 16:45:48.921375

Tests for views/profile/legal_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient
from views.profile.legal_view import _tmdb_logo_b64, legal_view


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.navigate = lambda route: None
    page.views = []
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))
    return page


class TestLegalView:
    def test_route_is_legal(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        assert view.route == "/legal"

    def test_has_appbar_with_legal_title(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        assert view.appbar is not None
        assert view.appbar.title.value == "Legal"

    def test_has_single_column_control(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        assert len(view.controls) == 1
        assert isinstance(view.controls[0], ft.Column)

    def test_content_has_two_cards(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        content = view.controls[0]
        assert len(content.controls) == 2

    def test_first_card_contains_tmdb_attribution(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        content = view.controls[0]
        card = content.controls[0]
        texts = []

        def collect(ctrl):
            if isinstance(ctrl, ft.Text) and ctrl.value:
                texts.append(ctrl.value)
            for c in getattr(ctrl, "controls", []) or []:
                collect(c)
            ch = getattr(ctrl, "content", None)
            if ch:
                collect(ch)

        collect(card)
        assert any("TMDB" in t for t in texts) or any("Content data" in t for t in texts)

    def test_second_card_has_policies(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        content = view.controls[0]
        card = content.controls[1]
        texts = []

        def collect(ctrl):
            if isinstance(ctrl, ft.Text) and ctrl.value:
                texts.append(ctrl.value)
            for c in getattr(ctrl, "controls", []) or []:
                collect(c)
            ch = getattr(ctrl, "content", None)
            if ch:
                collect(ch)

        collect(card)
        assert any("Policies" in t for t in texts) or any("Privacy" in t for t in texts)

    def test_scroll_mode_is_auto(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        assert view.controls[0].scroll == ft.ScrollMode.AUTO

    def test_appbar_has_back_button(self):
        view = legal_view(fake_page(), MagicMock(spec=ApiClient))
        assert view.appbar.leading is not None


class TestTmdbLogo:
    def test_tmdb_logo_b64_ioerror_returns_none(self):
        with patch("pathlib.Path.read_bytes", side_effect=OSError("missing")):
            assert _tmdb_logo_b64() is None
