#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/14 18:35:23.675321

Unit tests for views/title/relink_dialog.py — covers open_relink_dialog:
initial auto-search on open, empty-query early return, results rendering
(with and without matches), pick() wiring that calls update_media and fires
on_relinked, search API errors (ApiError, generic exception), set_busy/
set_status state changes, and the close button. Builds the dialog with a
fake synchronous Page (run_thread runs inline) and a MagicMock ApiClient.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from views.title.relink_dialog import open_relink_dialog


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    add_dialogs(page)
    return page


def make_api(search_results=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.poster_src.return_value = None
    api.catalog_search.return_value = search_results if search_results is not None else []
    return api


def _open(*, initial_query="Heat", search_results=None, api=None) -> tuple:
    page = fake_page()
    if api is None:
        api = make_api(search_results=search_results)
    on_relinked = MagicMock()
    open_relink_dialog(
        page,
        api,
        item_id=42,
        media_type="film",
        initial_query=initial_query,
        on_relinked=on_relinked,
    )
    dialog = page._dialogs[-1]
    return page, dialog, api, on_relinked


def _query_field(dialog):
    stack = dialog.content
    col = stack.controls[0]
    search_row = col.controls[0]
    return search_row.controls[0]


def _search_button(dialog):
    stack = dialog.content
    col = stack.controls[0]
    search_row = col.controls[0]
    return search_row.controls[1]


def _results_col(dialog):
    stack = dialog.content
    col = stack.controls[0]
    return col.controls[2]


def _close_button(dialog):
    title_row = dialog.title
    return title_row.controls[-1]


class TestRelinkDialogConstruction:
    def test_shows_dialog(self):
        _, dialog, _, _ = _open()
        assert isinstance(dialog, ft.AlertDialog)

    def test_auto_search_runs_on_open(self):
        _, _, api, _ = _open(initial_query="Heat")
        api.catalog_search.assert_called_once_with("Heat", "film", "en")

    def test_empty_initial_query_does_not_search(self):
        _, _, api, _ = _open(initial_query="")
        api.catalog_search.assert_not_called()


class TestRelinkDialogResults:
    def test_no_results_shows_no_matches_text(self):
        _, dialog, _, _ = _open(initial_query="Heat", search_results=[])
        col = _results_col(dialog)
        assert any("No matches" in (c.value or "") for c in col.controls if isinstance(c, ft.Text))

    def test_results_shown_as_containers(self):
        results = [{"title_id": 1, "title": "Heat", "year": 1995, "poster_url": None}]
        _, dialog, _, _ = _open(initial_query="Heat", search_results=results)
        col = _results_col(dialog)
        assert any(isinstance(c, ft.Container) for c in col.controls)

    def test_result_row_shows_title_text(self):
        results = [{"title_id": 7, "title": "Inception", "year": 2010, "poster_url": None}]
        _, dialog, _, _ = _open(initial_query="Inception", search_results=results)
        col = _results_col(dialog)
        texts = [
            c
            for row in col.controls
            if isinstance(row, ft.Container)
            for c in row.content.controls
            if isinstance(c, ft.Text)
        ]
        assert any("Inception" in (t.value or "") for t in texts)

    def test_result_without_year_shows_title_only(self):
        results = [{"title_id": 8, "title": "No Year Film", "year": None, "poster_url": None}]
        _, dialog, _, _ = _open(initial_query="No Year Film", search_results=results)
        col = _results_col(dialog)
        texts = [
            c
            for row in col.controls
            if isinstance(row, ft.Container)
            for c in row.content.controls
            if isinstance(c, ft.Text)
        ]
        assert any(t.value == "No Year Film" for t in texts)


class TestRelinkDialogSearch:
    def test_manual_search_via_submit_calls_catalog_search(self):
        page, dialog, api, _ = _open(initial_query="")
        qf = _query_field(dialog)
        qf.value = "Blade Runner"
        qf.on_submit(None)
        api.catalog_search.assert_called_once_with("Blade Runner", "film", "en")

    def test_search_button_click_calls_catalog_search(self):
        page, dialog, api, _ = _open(initial_query="")
        qf = _query_field(dialog)
        qf.value = "Alien"
        sb = _search_button(dialog)
        sb.on_click(None)
        api.catalog_search.assert_called_once_with("Alien", "film", "en")

    def test_search_with_empty_field_does_not_call_api(self):
        page, dialog, api, _ = _open(initial_query="")
        qf = _query_field(dialog)
        qf.value = "   "
        qf.on_submit(None)
        api.catalog_search.assert_not_called()

    def test_api_error_shows_error_text_in_results(self):
        page = fake_page()
        api = make_api()
        api.catalog_search.side_effect = ApiError(500, "Server error")
        on_relinked = MagicMock()
        open_relink_dialog(page, api, item_id=1, media_type="film", initial_query="X", on_relinked=on_relinked)
        dialog = page._dialogs[-1]
        col = _results_col(dialog)
        assert any(c.color == ft.Colors.ERROR for c in col.controls if isinstance(c, ft.Text))

    def test_generic_exception_shows_unreachable_text(self):
        page = fake_page()
        api = make_api()
        api.catalog_search.side_effect = RuntimeError("network down")
        on_relinked = MagicMock()
        open_relink_dialog(page, api, item_id=1, media_type="film", initial_query="Y", on_relinked=on_relinked)
        dialog = page._dialogs[-1]
        col = _results_col(dialog)
        assert any(c.color == ft.Colors.ERROR for c in col.controls if isinstance(c, ft.Text))


class TestRelinkDialogPick:
    def test_picking_result_calls_update_media_with_title_id(self):
        results = [{"title_id": 99, "title": "Chosen Film", "year": 2020, "poster_url": None}]
        page, dialog, api, on_relinked = _open(initial_query="Chosen Film", search_results=results)
        col = _results_col(dialog)
        result_container = next(c for c in col.controls if isinstance(c, ft.Container))
        result_container.on_click(None)
        api.update_media.assert_called_once_with(42, {"title_id": 99})

    def test_picking_result_calls_on_relinked_on_success(self):
        results = [{"title_id": 99, "title": "Chosen Film", "year": 2020, "poster_url": None}]
        page, dialog, api, on_relinked = _open(initial_query="Chosen Film", search_results=results)
        col = _results_col(dialog)
        result_container = next(c for c in col.controls if isinstance(c, ft.Container))
        result_container.on_click(None)
        on_relinked.assert_called_once()

    def test_picking_result_pops_dialog_on_success(self):
        results = [{"title_id": 99, "title": "Chosen Film", "year": 2020, "poster_url": None}]
        page, dialog, api, on_relinked = _open(initial_query="Chosen Film", search_results=results)
        col = _results_col(dialog)
        result_container = next(c for c in col.controls if isinstance(c, ft.Container))
        result_container.on_click(None)
        remaining_alert_dialogs = [d for d in page._dialogs if isinstance(d, ft.AlertDialog)]
        assert len(remaining_alert_dialogs) == 0


class TestRelinkDialogClose:
    def test_close_button_pops_dialog(self):
        page, dialog, _, _ = _open()
        close_btn = _close_button(dialog)
        assert close_btn.icon == ft.Icons.CLOSE
        close_btn.on_click(None)
        assert len(page._dialogs) == 0


class TestRelinkDialogPickError:
    def test_pick_api_error_does_not_call_on_relinked(self):
        """Lines 79-80: on_error(msg) → set_busy(False) + set_status(msg, error=True).
        api.update_media raises ApiError → run_action calls on_error instead of on_success."""
        results = [{"title_id": 5, "title": "Error Film", "year": 2000, "poster_url": None}]
        page, dialog, api, on_relinked = _open(initial_query="Error Film", search_results=results)
        api.update_media.side_effect = ApiError(500, "Internal server error")
        col = _results_col(dialog)
        result_container = next(c for c in col.controls if isinstance(c, ft.Container))
        result_container.on_click(None)
        on_relinked.assert_not_called()

    def test_pick_generic_exception_does_not_call_on_relinked(self):
        results = [{"title_id": 6, "title": "Net Film", "year": 2001, "poster_url": None}]
        page, dialog, api, on_relinked = _open(initial_query="Net Film", search_results=results)
        api.update_media.side_effect = ConnectionError("network down")
        col = _results_col(dialog)
        result_container = next(c for c in col.controls if isinstance(c, ft.Container))
        result_container.on_click(None)
        on_relinked.assert_not_called()


class TestRelinkDialogSearch401:
    def test_401_on_search_calls_logout(self):
        """Line 136: handle_401(page, api, err) returns True for 401 → api.logout called, work() returns."""
        page = fake_page()
        api = make_api()
        api.catalog_search.side_effect = ApiError(401, "Unauthorized")
        on_relinked = MagicMock()
        open_relink_dialog(page, api, item_id=1, media_type="film", initial_query="X", on_relinked=on_relinked)
        api.logout.assert_called_once()


class TestRelinkDialogLatestSearchWins:
    def test_an_older_search_answering_late_is_dropped(self):
        page, dialog, api, _ = _open(initial_query="")
        field = _query_field(dialog)

        def slow(*args):
            api.catalog_search.side_effect = lambda *a: []
            field.on_submit(None)
            return [{"title_id": 1, "title": "Old", "year": None, "poster_url": None}]

        api.catalog_search.side_effect = slow
        field.value = "Alien"
        field.on_submit(None)
        assert _results_col(dialog).controls[0].value == "No matches found"

    def test_titles_are_searched_in_the_users_language(self):
        """Regression: results came back in English whatever the app said."""
        page = fake_page()
        page._renar_lang = "gl"
        api = make_api()
        open_relink_dialog(page, api, item_id=1, media_type="film", initial_query="X", on_relinked=MagicMock())
        api.catalog_search.assert_called_once_with("X", "film", "gl")


def _texts(control) -> list[str]:
    """Every Text value under `control`, depth first."""
    found = [control.value] if isinstance(control, ft.Text) else []
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            found += _texts(child)
    return found


class TestRelinkDuplicateIsWorded:
    def test_a_title_already_in_the_library_names_it_in_plain_words(self):
        results = [{"title_id": 7, "title": "Dune", "year": 1984, "poster_url": None}]
        page, dialog, api, on_relinked = _open(initial_query="Dune", search_results=results)
        api.update_media.side_effect = ApiError(
            409,
            "You already have 'Dune' tracked in your library under that catalog match — remove one of the two "
            "duplicate entries instead of relinking.",
        )
        result_container = next(c for c in _results_col(dialog).controls if isinstance(c, ft.Container))
        result_container.on_click(None)
        assert (
            "You already have 'Dune' in your library under that catalog match. "
            "Remove one of the two duplicate entries instead." in _texts(dialog)
        )
        on_relinked.assert_not_called()
