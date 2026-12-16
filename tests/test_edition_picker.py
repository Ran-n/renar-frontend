#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.289699
Revised: 2026/12/14 19:12:11.620549


A book's edition (book_labels.py's edition wording and
views/title/edition_picker.py, TODO 66): the line and its tag, the list's
paging and language order, choosing an edition (PATCH
edition_id), and the empty and error paths.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from book_labels import edition_line, edition_tag, language_name
from views.title import edition_picker
from views.title.edition_picker import EditionPicker


def _tr(text: str) -> str:
    return text


def _edition(eid: str, language: str = "spa", **overrides) -> dict:
    base = {
        "edition_id": eid,
        "publisher": "Minotauro",
        "publish_year": 2002,
        "page_count": 576,
        "language": language,
        "poster_url": None,
        "isbn_13": None,
        "isbn_10": None,
    }
    base.update(overrides)
    return base


def _entry(**overrides) -> dict:
    base = {
        "id": 7,
        "media_type": "book",
        "title_id": "OL1W",
        "edition": {
            "edition_id": "OL9M",
            "publisher": "Minotauro",
            "publish_year": 2002,
            "page_count": 576,
        },
        "edition_source": "guess",
        "edition_pages": None,
    }
    base.update(overrides)
    return base


def _page() -> SimpleNamespace:
    return SimpleNamespace(
        route="/title",
        _renar_lang="en",
        theme_mode=ft.ThemeMode.DARK,
        platform=ft.PagePlatform.WINDOWS,
        width=480,
        height=800,
        update=lambda: None,
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        navigate=MagicMock(),
        session=SimpleNamespace(store=SimpleNamespace(set=lambda k, v: None, get=lambda k: None)),
    )


def _api(pages: list[list[dict]]) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    api.catalog_editions.side_effect = pages + [[]] * 5
    return api


def _texts(control) -> list[str]:
    found = []
    if isinstance(control, ft.Text) and isinstance(control.value, str):
        found.append(control.value)
    for child in getattr(control, "controls", None) or []:
        found.extend(_texts(child))
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        found.extend(_texts(content))
    return found


class TestOnePageIsSingular:
    def test_the_edition_line_says_one_page(self):
        """Regression: the edition line said '1 pages'."""
        edition = {"edition_id": "OL9M", "publisher": "Minotauro", "publish_year": 2002, "page_count": 1}
        assert edition_line(_entry(edition=edition), _tr) == "Edition: Minotauro · 2002 · 1 page"

    def test_an_edition_row_of_one_page_says_one_page(self):
        picker = EditionPicker(_page(), _api([[]]), _entry(), on_chosen=lambda e: None)
        texts = _texts(picker._row(_edition("OL2M", page_count=1)))
        assert any("1 page" in text and "1 pages" not in text for text in texts), texts


class TestEditionWording:
    def test_a_guessed_edition_is_tagged_guessed(self):
        assert edition_tag(_entry()) == "Guessed"

    def test_a_picked_edition_has_no_tag(self):
        assert edition_tag(_entry(edition_source="picked")) is None

    def test_an_isbn_edition_is_tagged_scanned(self):
        assert edition_tag(_entry(edition_source="isbn")) == "Scanned"

    def test_the_line_names_the_chosen_edition(self):
        assert edition_line(_entry(), _tr) == "Edition: Minotauro · 2002 · 576 pages"

    def test_the_readers_own_count_wins_in_the_line(self):
        line = edition_line(_entry(edition_pages=480), _tr)
        assert line == "Edition: Minotauro · 2002 · 576 pages · 480 pages (your count)"

    def test_no_edition_asks_for_one(self):
        assert edition_line(_entry(edition=None), _tr) == "Choose your edition"

    def test_languages_are_named_in_their_own_words(self):
        assert language_name("spa") == "Español"
        assert language_name("xyz") == "xyz"
        assert language_name(None) == ""


class TestPicker:
    def test_opening_loads_the_first_page_in_the_app_language(self):
        api = _api([[_edition("OL1M")]])
        picker = EditionPicker(_page(), api, _entry(), on_chosen=lambda e: None)
        picker._on_toggle()
        api.catalog_editions.assert_called_once_with("OL1W", language="en", offset=0)

    def test_other_languages_get_a_header_once(self):
        rows = [_edition("OL1M", language="eng"), _edition("OL2M", language="spa"), _edition("OL3M", language="fra")]
        picker = EditionPicker(_page(), _api([rows]), _entry(), on_chosen=lambda e: None)
        picker._on_toggle()
        texts = _texts(picker.control())
        assert texts.count("Other languages") == 1

    def test_a_full_page_offers_show_more_and_the_next_page_follows_on(self):
        first = [_edition(f"OL{i}M") for i in range(edition_picker.EDITIONS_PAGE)]
        second = [_edition("OL999M", language="eng")]
        api = _api([first, second])
        picker = EditionPicker(_page(), api, _entry(), on_chosen=lambda e: None)
        picker._on_toggle()
        assert picker._more.visible is True
        picker._on_more()
        api.catalog_editions.assert_called_with("OL1W", language="en", offset=edition_picker.EDITIONS_PAGE)
        assert picker._more.visible is False

    def test_an_empty_list_says_so(self):
        picker = EditionPicker(_page(), _api([[]]), _entry(), on_chosen=lambda e: None)
        picker._on_toggle()
        assert "No editions listed" in _texts(picker.control())

    def test_choosing_sends_the_edition_id_and_hands_back_the_entry(self):
        api = _api([[_edition("OL1M")]])
        updated = _entry(edition={"edition_id": "OL1M"}, edition_source="picked")
        api.update_media.return_value = updated
        chosen = []
        picker = EditionPicker(_page(), api, _entry(), on_chosen=chosen.append)
        picker._save({"edition_id": "OL1M"})
        api.update_media.assert_called_once_with(7, {"edition_id": "OL1M"})
        assert chosen == [updated]

    def test_a_failed_first_page_shows_the_error_with_try_again_not_a_blank_list(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_editions.side_effect = ApiError(502, "Open Library is unavailable")
        picker = EditionPicker(_page(), api, _entry(), on_chosen=lambda e: None)
        with patch.object(edition_picker, "make_notifier") as notifier:
            picker._load_page()
        notifier.assert_not_called()  # the error is the list's own line, not a toast
        (failure,) = picker._rows.controls
        assert isinstance(failure, ft.Column)
        assert isinstance(failure.controls[1], ft.OutlinedButton)  # Try again

    def test_try_again_loads_the_first_page_once_more(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_editions.side_effect = [ApiError(502, "down"), [_edition("OL1M")]]
        picker = EditionPicker(_page(), api, _entry(), on_chosen=lambda e: None)
        picker._load_page()
        (failure,) = picker._rows.controls
        failure.controls[1].on_click(None)
        assert api.catalog_editions.call_count == 2
        assert picker._loaded == [_edition("OL1M")]


class TestShowMoreBusy:
    """A second "Show more" tap while a page loads loads nothing extra, and the button is dimmed meanwhile."""

    def test_a_second_tap_while_a_page_loads_asks_for_no_second_page(self):
        api = MagicMock(spec=ApiClient)
        api.poster_src.return_value = None
        offsets = []
        seen = {}
        picker = None

        def slow(title_id, language, offset):
            offsets.append(offset)
            seen["disabled_while_loading"] = picker._more.disabled
            picker._on_more(None)  # the double tap, before the first page has come back
            return [_edition("OL1M")]

        api.catalog_editions.side_effect = slow
        picker = EditionPicker(_page(), api, _entry(), on_chosen=lambda e: None)
        picker._on_more(None)
        assert offsets == [0]
        assert seen["disabled_while_loading"] is True
        assert picker._more.disabled is False
        assert len(picker._loaded) == 1

    def test_a_failed_page_re_enables_the_button(self):
        api = MagicMock(spec=ApiClient)
        api.catalog_editions.side_effect = ApiError(500, "boom")
        picker = EditionPicker(_page(), api, _entry(), on_chosen=lambda e: None)
        with patch.object(edition_picker, "make_notifier"):
            picker._on_more(None)
        assert picker._more.disabled is False


class TestQuickChoicesOfEditions:
    """Two quick taps on different editions: the second is sent once the first is answered, and only the newest answer
    redraws the picker (the server answers in no fixed order)."""

    def test_the_second_tap_is_sent_after_the_first_and_only_its_answer_redraws(self):
        api = MagicMock(spec=ApiClient)
        api.token = None
        first = _entry(edition={"edition_id": "OL1M"}, edition_source="picked")
        second = _entry(edition={"edition_id": "OL2M"}, edition_source="picked")
        sent = []
        chosen = []
        picker = EditionPicker(_page(), api, _entry(), on_chosen=chosen.append)

        def update(item_id, body):
            sent.append(body)
            if len(sent) == 1:
                picker._save({"edition_id": "OL2M"})  # the second tap lands while the first is on its way
                return first
            return second

        api.update_media.side_effect = update
        picker._save({"edition_id": "OL1M"})
        assert sent == [{"edition_id": "OL1M"}, {"edition_id": "OL2M"}]
        assert chosen == [second]

    def test_a_newer_failed_choice_puts_back_the_edition_the_server_holds(self):
        api = MagicMock(spec=ApiClient)
        api.token = None
        first = _entry(edition={"edition_id": "OL1M"}, edition_source="picked")
        sent = []
        chosen = []
        picker = EditionPicker(_page(), api, _entry(), on_chosen=chosen.append)

        def update(item_id, body):
            sent.append(body)
            if len(sent) == 1:
                picker._save({"edition_id": "OL2M"})  # the second tap lands while the first is on its way
                return first
            raise ApiError(500, "boom")

        api.update_media.side_effect = update
        with patch.object(edition_picker, "make_notifier", return_value=MagicMock()):
            picker._save({"edition_id": "OL1M"})
        assert len(sent) == 2
        assert chosen == [first]  # the server holds OL1M: the picker shows it, not the original

    def test_a_failed_choice_is_shown_and_does_not_redraw_the_picker(self):
        api = MagicMock(spec=ApiClient)
        api.token = None
        api.update_media.side_effect = ApiError(500, "boom")
        chosen = []
        notifier = MagicMock()
        picker = EditionPicker(_page(), api, _entry(), on_chosen=chosen.append)
        with patch.object(edition_picker, "make_notifier", return_value=notifier):
            picker._save({"edition_id": "OL1M"})
        notifier.assert_called_once()
        assert notifier.call_args.kwargs == {"error": True}
        assert chosen == []
