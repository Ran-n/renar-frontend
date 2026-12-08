#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/09 00:02:18.842337

Tests for views/profile/legal_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient
from views.profile.legal_view import PRIVACY_POLICY_URL, TERMS_OF_SERVICE_URL, _tmdb_logo_b64, legal_view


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


def _policy_rows(view: ft.View) -> list[ft.Control]:
    card_column = view.controls[0].controls[1].content
    return [c for c in card_column.controls if not isinstance(c, (ft.Column, ft.Divider))]


def _row_texts(ctrl: ft.Control) -> list[str]:
    row = ctrl.content if isinstance(ctrl, ft.Container) else ctrl
    return [c.value for c in row.controls if isinstance(c, ft.Text)]


class TestPolicyLinks:
    def test_urls_are_the_hosted_https_pages(self):
        assert PRIVACY_POLICY_URL == "https://renar.app/privacy/"
        assert TERMS_OF_SERVICE_URL == "https://renar.app/terms/"

    def test_there_are_exactly_two_policy_rows(self):
        assert len(_policy_rows(legal_view(fake_page(), MagicMock(spec=ApiClient)))) == 2

    @pytest.mark.parametrize(
        ("index", "label", "url"),
        [(0, "Privacy Policy", PRIVACY_POLICY_URL), (1, "Terms of Service", TERMS_OF_SERVICE_URL)],
    )
    def test_each_policy_row_opens_its_own_page(self, index, label, url):
        page = fake_page()
        row = _policy_rows(legal_view(page, MagicMock(spec=ApiClient)))[index]
        assert isinstance(row, ft.Container)
        assert label in _row_texts(row)
        with patch("views.profile.legal_view.open_url") as opened:
            row.on_click(None)
        opened.assert_called_once_with(page, url)

    @pytest.mark.parametrize(
        ("lang", "index", "url"),
        [
            ("es", 0, "https://renar.app/es/privacy/"),
            ("es", 1, "https://renar.app/es/terms/"),
            ("gl", 1, "https://renar.app/terms/"),
        ],
    )
    def test_rows_open_the_page_in_the_app_language_when_translated(self, lang, index, url):
        page = fake_page()
        page._renar_lang = lang
        row = _policy_rows(legal_view(page, MagicMock(spec=ApiClient)))[index]
        with patch("views.profile.legal_view.open_url") as opened:
            row.on_click(None)
        opened.assert_called_once_with(page, url)

    def test_no_row_says_coming_soon(self):
        rows = _policy_rows(legal_view(fake_page(), MagicMock(spec=ApiClient)))
        assert not any("coming soon" in text for row in rows for text in _row_texts(row))


class TestTmdbLogo:
    def test_tmdb_logo_b64_ioerror_returns_none(self):
        _tmdb_logo_b64.cache_clear()  # read once per run: clear so this read really happens
        try:
            with patch("pathlib.Path.read_bytes", side_effect=OSError("missing")):
                assert _tmdb_logo_b64() is None
        finally:
            _tmdb_logo_b64.cache_clear()
