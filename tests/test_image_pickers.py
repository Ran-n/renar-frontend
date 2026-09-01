#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/08/27 00:00:00.000000

Unit tests for views/title/image_pickers.py — covers the three picker
openers (poster, backdrop, episode still) and the _encode_image helper.
Each picker delegates to open_alternate_image_picker in views/ui.py; that
function is mocked here so tests verify the parameter mapping contract
without needing a real Flutter dialog. Uses a MagicMock ApiClient and a
minimal fake Page.
"""

import base64
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient
from views.title.image_pickers import (
    _encode_image,
    open_backdrop_picker,
    open_episode_still_picker,
    open_poster_picker,
)


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    page.show_dialog = lambda d: None
    page.pop_dialog = lambda: None
    return page


def make_item(**overrides) -> dict:
    base = {
        "id": 1,
        "media_type": "film",
        "tmdb_id": 101,
        "poster_url": None,
        "backdrop_url": None,
        "custom_poster_url": None,
        "custom_backdrop_url": None,
        "custom_poster_source_url": None,
        "custom_backdrop_source_url": None,
    }
    base.update(overrides)
    return base


class TestEncodeImage:
    def test_returns_base64_string(self):
        raw = b"hello"
        result = _encode_image(raw)
        assert isinstance(result, str)
        assert base64.b64decode(result) == raw

    def test_empty_bytes_returns_empty_string(self):
        assert _encode_image(b"") == ""


class TestOpenPosterPicker:
    def test_delegates_to_open_alternate_image_picker(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        on_changed = MagicMock()
        item = make_item()
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_poster_picker(page, api, item, on_changed)
            mock_picker.assert_called_once()

    def test_no_tmdb_alternates_when_no_tmdb_id(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        item = make_item(tmdb_id=None)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_poster_picker(page, api, item, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["tmdb_alternates"] is None

    def test_no_clear_custom_when_no_custom_poster(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        item = make_item(custom_poster_url=None)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_poster_picker(page, api, item, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["clear_custom"] is None

    def test_clear_custom_provided_when_custom_poster_set(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        item = make_item(custom_poster_url="http://example.com/poster.jpg")
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_poster_picker(page, api, item, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["clear_custom"] is not None


class TestOpenBackdropPicker:
    def test_delegates_to_open_alternate_image_picker(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_backdrop_picker(page, api, make_item(), MagicMock())
            mock_picker.assert_called_once()

    def test_no_tmdb_alternates_when_no_tmdb_id(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        item = make_item(tmdb_id=None)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_backdrop_picker(page, api, item, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["tmdb_alternates"] is None

    def test_no_clear_custom_when_no_custom_backdrop(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        item = make_item(custom_backdrop_url=None)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_backdrop_picker(page, api, item, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["clear_custom"] is None

    def test_clear_custom_provided_when_custom_backdrop_set(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        item = make_item(custom_backdrop_url="http://example.com/backdrop.jpg")
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_backdrop_picker(page, api, item, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["clear_custom"] is not None


class TestOpenEpisodeStillPicker:
    def test_delegates_to_open_alternate_image_picker(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_episode_still_picker(page, api, 1, 101, 1, 1, None, None, None, MagicMock())
            mock_picker.assert_called_once()

    def test_no_clear_custom_when_no_custom_still(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_episode_still_picker(page, api, 1, 101, 1, 1, None, None, None, MagicMock())
            _, kwargs = mock_picker.call_args
            assert kwargs["clear_custom"] is None

    def test_clear_custom_provided_when_custom_still_set(self):
        page = fake_page()
        api = MagicMock(spec=ApiClient)
        with patch("views.title.image_pickers.open_alternate_image_picker") as mock_picker:
            open_episode_still_picker(
                page, api, 1, 101, 1, 1, "http://custom.jpg", "http://source.jpg", None, MagicMock()
            )
            _, kwargs = mock_picker.call_args
            assert kwargs["clear_custom"] is not None
