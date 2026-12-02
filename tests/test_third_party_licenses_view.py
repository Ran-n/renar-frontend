#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:57:27.742800
Revised: 2026/11/30 08:44:14.105044

views/profile/third_party_licenses_view.py: /licenses lists every bundled package
in two groups, sorted by name, each row expanding to the package's full notice.
"""

import logging
from unittest.mock import MagicMock, patch

import flet as ft
from tests_support_license import fake_license_page, shown_texts

from api_client import ApiClient
from license_data import AppLicense, Licenses, Notice
from views.profile import third_party_licenses_view as third_mod


def _notice(name: str, text: str = "terms", license_name: str = "MIT") -> Notice:
    return Notice(name, "1.0", license_name, text)


class TestThirdPartyRows:
    def test_python_then_flutter_each_under_a_header_in_the_stamps_order(self):
        # the stamp holds each group sorted by name already (license_python / license_flutter sort it)
        licenses = Licenses(
            app=AppLicense("PayBack License (PBL)", "2.0", "x"),
            python=[_notice("Alpha"), _notice("zeta")],
            flutter=[_notice("bee"), _notice("yak")],
        )
        rows = third_mod._rows(licenses, lambda text: text)
        labels = [row["header"] if "header" in row else row["notice"].name for row in rows]
        assert labels == [
            "App code (Python)",
            "Alpha",
            "zeta",
            "Engine and plugins (Flutter/Dart)",
            "bee",
            "yak",
        ]

    def test_a_row_shows_name_version_and_license(self):
        tile = third_mod._notice_row(_notice("httpx", license_name="BSD-3-Clause"), lambda text: text)
        assert isinstance(tile, ft.ExpansionTile)
        assert tile.title.value == "httpx"
        assert tile.subtitle.value == "1.0 · BSD-3-Clause"

    def test_expanding_a_row_shows_the_full_notice(self):
        tile = third_mod._notice_row(_notice("httpx", text="The full notice text"), lambda text: text)
        assert shown_texts(tile.controls[0]) == ["The full notice text"]

    def test_a_package_with_no_identified_license_reads_unknown(self):
        tile = third_mod._notice_row(_notice("odd", license_name=""), lambda text: text)
        assert tile.subtitle.value == "1.0 · Unknown"

    def test_a_header_row_is_a_text_block_not_a_tile(self):
        row = third_mod._row({"header": "App code (Python)"}, lambda text: text)
        assert shown_texts(row) == ["APP CODE (PYTHON)"]


class TestThirdPartyView:
    def test_the_route_and_title(self):
        empty = Licenses(AppLicense("a", "1", ""), [], [])
        with (
            patch.object(third_mod, "load_licenses", return_value=empty),
            patch.object(third_mod, "fill_chunked"),
        ):
            view = third_mod.third_party_licenses_view(fake_license_page(), MagicMock(spec=ApiClient))
        assert view.route == "/licenses"
        assert view.appbar.title.value == "Third-party licenses"

    def test_the_rows_are_filled_in_chunks_from_the_list_module(self):
        licenses = Licenses(AppLicense("a", "1", ""), [_notice("alpha")], [_notice("beta")])
        with (
            patch.object(third_mod, "load_licenses", return_value=licenses),
            patch.object(third_mod, "fill_chunked") as fill,
        ):
            third_mod.third_party_licenses_view(fake_license_page(), MagicMock(spec=ApiClient))
        page, column, items, builder = fill.call_args.args
        assert [row.get("header") for row in items] == [
            "App code (Python)",
            None,
            "Engine and plugins (Flutter/Dart)",
            None,
        ]
        assert [row["notice"].name for row in items if "notice" in row] == ["alpha", "beta"]
        assert isinstance(column, ft.Column)
        assert callable(builder)

    def test_an_unreadable_list_says_so_and_is_logged(self, caplog):
        with (
            patch.object(third_mod, "load_licenses", side_effect=ValueError("bad stamp")),
            patch.object(third_mod, "fill_chunked") as fill,
            caplog.at_level(logging.ERROR, logger="views.profile.third_party_licenses_view"),
        ):
            view = third_mod.third_party_licenses_view(fake_license_page(), MagicMock(spec=ApiClient))
        fill.assert_not_called()
        assert shown_texts(view.controls[0]) == ["Could not load the license text."]
        assert caplog.records


class TestLoadingOffTheUiLoop:
    """The stamp is read on a worker thread, behind a loading row; a failure replaces that row with its message."""

    def test_the_stamp_is_read_on_a_worker_thread_not_by_the_builder(self):
        page = fake_license_page()
        jobs = []
        page.run_thread = lambda fn, *a, **k: jobs.append(fn)
        with patch.object(third_mod, "load_licenses") as load:
            third_mod.third_party_licenses_view(page, MagicMock(spec=ApiClient))
        load.assert_not_called()
        assert jobs == [third_mod._load_into]

    def test_while_the_stamp_loads_the_column_shows_a_loading_row(self):
        page = fake_license_page()
        page.run_thread = lambda fn, *a, **k: None
        view = third_mod.third_party_licenses_view(page, MagicMock(spec=ApiClient))
        column = view.controls[0]
        assert len(column.controls) == 1
        assert isinstance(column.controls[0], ft.Row)

    def test_an_unreadable_stamp_replaces_the_loading_row_with_the_error(self, caplog):
        page = fake_license_page()
        with (
            patch.object(third_mod, "load_licenses", side_effect=OSError("gone")),
            caplog.at_level(logging.ERROR, logger="views.profile.third_party_licenses_view"),
        ):
            view = third_mod.third_party_licenses_view(page, MagicMock(spec=ApiClient))
        assert shown_texts(view.controls[0]) == ["Could not load the license text."]
        assert caplog.records
