#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:57:27.338124
Revised: 2026/11/30 08:44:07.531351

views/profile/license_view.py: the /license page shows the full text of the
project's LICENSE, scrollable, and says so when the text can't be read.
"""

import logging
from unittest.mock import MagicMock, patch

import flet as ft
from tests_support_license import fake_license_page, shown_texts

from api_client import ApiClient
from views.profile import license_view as license_mod


class TestLicenseView:
    def test_the_route_and_title(self):
        view = license_mod.license_view(fake_license_page(), MagicMock(spec=ApiClient))
        assert view.route == "/license"
        assert view.appbar.title.value == "License"

    def test_the_full_license_text_is_shown(self):
        view = license_mod.license_view(fake_license_page(), MagicMock(spec=ApiClient))
        body = shown_texts(view.controls[0])
        assert any("PayBack License (PBL)" in text and "Version 2.0" in text for text in body)

    def test_the_text_is_scrollable(self):
        view = license_mod.license_view(fake_license_page(), MagicMock(spec=ApiClient))
        assert view.controls[0].scroll == ft.ScrollMode.AUTO

    def test_an_unreadable_license_says_so_and_is_logged(self, caplog):
        with (
            patch.object(license_mod, "load_app_license", side_effect=OSError("gone")),
            caplog.at_level(logging.ERROR, logger="views.profile.license_view"),
        ):
            view = license_mod.license_view(fake_license_page(), MagicMock(spec=ApiClient))
        assert shown_texts(view.controls[0]) == ["Could not load the license text."]
        assert caplog.records


class TestLoadingOffTheUiLoop:
    """The LICENSE text is read on a worker thread behind a loading row; a failure replaces that row."""

    def test_the_text_is_read_on_a_worker_thread_not_by_the_builder(self):
        page = fake_license_page()
        jobs = []
        page.run_thread = lambda fn, *a, **k: jobs.append(fn)
        with patch.object(license_mod, "load_app_license") as load:
            license_mod.license_view(page, MagicMock(spec=ApiClient))
        load.assert_not_called()
        assert jobs == [license_mod._load_into]

    def test_while_the_text_loads_the_column_shows_a_loading_row(self):
        page = fake_license_page()
        page.run_thread = lambda fn, *a, **k: None
        view = license_mod.license_view(page, MagicMock(spec=ApiClient))
        column = view.controls[0]
        assert len(column.controls) == 1
        assert isinstance(column.controls[0], ft.Row)

    def test_the_loaded_text_replaces_the_loading_row(self):
        page = fake_license_page()
        page.run_thread = lambda fn, *a, **k: None
        view = license_mod.license_view(page, MagicMock(spec=ApiClient))
        license_mod._load_into(page, view.controls[0], lambda text: text)
        assert any("PayBack License (PBL)" in text for text in shown_texts(view.controls[0]))
