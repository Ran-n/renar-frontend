#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:15.045468
Revised: 2026/12/14 19:35:41.874749


The book screens (TODO 63): the page field (parse and save), the quick page
batch on Home, Home's book card and the book page itself, which must never
call TMDB. The API is a MagicMock(spec=ApiClient); threads run inline.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import httpx
import pytest

from api_client import ApiClient, ApiError
from i18n import TitleNames
from views.home import quick_pages
from views.home.book_home_card import BookCard
from views.home.quick_pages import QuickPages
from views.title import book_section
from views.title.book_page import _BookLoad, book_page_view, is_book_context
from views.title.book_progress import PageProgress, parse_page
from views.title.book_section import BookSection


def _page(ctx: dict | None = None) -> SimpleNamespace:
    store: dict = {"title_ctx": ctx}
    return SimpleNamespace(
        route="/title",
        _renar_lang="en",
        theme_mode=ft.ThemeMode.DARK,
        width=480,
        height=800,
        update=lambda: None,
        run_thread=lambda fn, *a, **k: fn(*a, **k),
        run_task=lambda fn, *a, **k: None,
        show_dialog=lambda d: None,
        platform=ft.PagePlatform.WINDOWS,
        navigate=MagicMock(),
        session=SimpleNamespace(store=SimpleNamespace(set=store.__setitem__, get=store.get)),
    )


def _entry(**overrides) -> dict:
    base = {
        "id": 7,
        "media_type": "book",
        "title": "Minotaur",
        "status": "watching",
        "pages_read": 50,
        "pages_total": 500,
        "edition_pages": None,
        "poster_url": None,
        "authors": [{"name": "Ada Author"}],
        "title_id": 1,
    }
    base.update(overrides)
    return base


def _api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    api.catalog_details.return_value = {"overview": "A labyrinth.", "genres": ["Myth"]}
    return api


def _texts(control) -> list[str]:
    found = []
    if isinstance(control, ft.Text) and isinstance(control.value, str):
        found.append(control.value)
    if isinstance(getattr(control, "content", None), str):
        found.append(control.content)
    for child in getattr(control, "controls", None) or []:
        found.extend(_texts(child))
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        found.extend(_texts(content))
    return found


class TestBookHeaderPageCount:
    def test_a_book_of_one_page_says_one_page(self):
        """Regression: the book header said '1 pages'."""
        section = BookSection(_page(), _api(), reload=lambda: None)
        header = section._header({"title": "Pamphlet", "page_count": 1, "authors": []}, None, {})
        assert "1 page" in _texts(header)
        assert "1 pages" not in _texts(header)

    def test_a_book_of_many_pages_keeps_the_plural(self):
        section = BookSection(_page(), _api(), reload=lambda: None)
        header = section._header({"title": "Dune", "page_count": 412, "authors": []}, None, {})
        assert "412 pages" in _texts(header)


class TestParsePage:
    @pytest.mark.parametrize(("text", "pages"), [("0", 0), (" 50 ", 50), ("1200", 1200)])
    def test_a_whole_number_is_a_page(self, text, pages):
        assert parse_page(text) == pages

    @pytest.mark.parametrize("text", ["", "-3", "12.5", "abc", None, "1234567"])
    def test_anything_else_is_refused(self, text):
        assert parse_page(text) is None


class TestPageProgressSave:
    def test_enter_sends_the_page_once(self):
        api = _api()
        api.update_media.return_value = _entry(pages_read=80)
        saved = []
        progress = PageProgress(_page(), api, _entry(), on_saved=saved.append)
        progress.field.value = "80"
        progress.save()
        api.update_media.assert_called_once_with(7, {"pages_read": 80})
        assert saved and saved[0]["pages_read"] == 80

    def test_an_unchanged_value_sends_nothing(self):
        api = _api()
        progress = PageProgress(_page(), api, _entry(), on_saved=lambda e: None)
        progress.field.value = "50"
        progress.save()
        api.update_media.assert_not_called()

    def test_a_negative_value_is_refused_without_a_request(self):
        api = _api()
        page = _page()
        progress = PageProgress(page, api, _entry(), on_saved=lambda e: None)
        progress.field.value = "-4"
        progress.save()
        api.update_media.assert_not_called()
        assert progress.field.error_text == "Enter a page number"

    def test_a_422_shows_the_server_message(self):
        api = _api()
        api.update_media.side_effect = ApiError(422, "Provide title_id, or media_type and title")
        progress = PageProgress(_page(), api, _entry(), on_saved=lambda e: None)
        progress.field.value = "60"
        progress.save()
        assert progress.field.error_text == "Provide title_id, or media_type and title"

    def test_the_bar_is_capped_at_the_whole(self):
        progress = PageProgress(_page(), _api(), _entry(pages_read=900), on_saved=lambda e: None)
        assert progress.bar.visible is True
        assert progress.bar.value == 1.0

    def test_no_total_hides_the_bar(self):
        progress = PageProgress(_page(), _api(), _entry(pages_total=None), on_saved=lambda e: None)
        assert progress.bar.visible is False


class TestQuickPages:
    def test_taps_inside_the_idle_wait_send_one_request(self):
        api = _api()
        api.update_media.return_value = _entry(pages_read=85)
        quick = QuickPages(_page(), api, _entry(), on_answer=lambda e, ok: None)
        assert quick.tap(10) == 60
        assert quick.tap(25) == 85
        quick.flush()
        api.update_media.assert_called_once_with(7, {"pages_read": 85})

    def test_the_idle_wait_is_six_tenths_of_a_second(self):
        with patch.object(quick_pages.threading, "Timer") as timer:
            quick = QuickPages(_page(), _api(), _entry(), on_answer=lambda e, ok: None)
            quick.tap(10)
        assert timer.call_args.args[0] == 0.6

    def test_a_tap_never_passes_the_known_length(self):
        quick = QuickPages(_page(), _api(), _entry(pages_read=490), on_answer=lambda e, ok: None)
        assert quick.tap(25) == 500

    def test_a_failed_save_puts_the_shown_page_back(self):
        api = _api()
        api.update_media.side_effect = ApiError(500, "boom")
        quick = QuickPages(_page(), api, _entry(), on_answer=lambda e, ok: None)
        quick.tap(10)
        quick.flush()
        assert quick.shown == 50


class TestHomeBookCard:
    def test_a_book_in_progress_shows_its_page_and_percent(self):
        card = BookCard(_page(), _api(), _entry(), on_changed=lambda: None)
        texts = _texts(card.control())
        assert "Page 50 of 500 · 10%" in texts

    def test_never_offers_mark_as_watched(self):
        texts = _texts(BookCard(_page(), _api(), _entry(), on_changed=lambda: None).control())
        assert "Mark as watched" not in texts
        assert "Mark next episode watched" not in texts
        assert "+10" in texts and "+25" in texts

    def test_the_last_page_offers_mark_as_read_instead(self):
        texts = _texts(BookCard(_page(), _api(), _entry(pages_read=500), on_changed=lambda: None).control())
        assert "Mark as read" in texts
        assert "+10" not in texts

    def test_no_total_shows_the_page_alone(self):
        texts = _texts(BookCard(_page(), _api(), _entry(pages_total=None), on_changed=lambda: None).control())
        assert "Page 50" in texts

    def test_the_title_follows_the_account_title_setting(self):
        entry = _entry(display_title="Localized", original_title="Original")
        with patch("views.library.library_view.get_title_names", return_value=TitleNames.ORIGINAL):
            texts = _texts(BookCard(_page(), _api(), entry, on_changed=lambda: None).control())
        assert "Original" in texts
        assert "Minotaur" not in texts and "Localized" not in texts


class TestBookPage:
    def test_a_book_context_is_recognised_by_type(self):
        assert is_book_context({"item_id": 1, "media_type": "book"})
        assert is_book_context({"catalog": {"media_type": "book"}})
        assert not is_book_context({"item_id": 1, "media_type": "film"})

    def test_the_page_shows_authors_pages_and_description_and_no_credits(self):
        api = _api()
        api.get_media.return_value = _entry()
        page = _page({"item_id": 7, "media_type": "book", "back": "/library"})
        view = book_page_view(page, api)
        texts = _texts(view.controls[0])
        assert "Ada Author" in texts
        assert "A labyrinth." in texts
        assert "Myth" in texts
        api.catalog_details.assert_called_once_with(1, language="en")
        api.catalog_credits.assert_not_called()

    def test_a_book_from_explore_not_in_the_library_offers_to_add_it(self):
        api = _api()
        api.get_media_by_title.return_value = None
        catalog = {"title_id": 9, "title": "Dune Notes", "media_type": "book", "authors": []}
        page = _page({"catalog": catalog, "back": "/explore"})
        view = book_page_view(page, api)
        assert "Add to library" in _texts(view.controls[0])
        api.get_media_by_title.assert_called_once_with(9)

    def test_a_failed_load_shows_the_error_and_no_book(self):
        api = _api()
        api.get_media.side_effect = ApiError(404, "Not found")
        view = book_page_view(_page({"item_id": 7, "media_type": "book"}), api)
        assert any("Not found" in t for t in _texts(view.controls[0]))


class TestReadAgain:
    def test_a_finished_book_offers_read_again_and_records_a_new_read(self):
        api = _api()
        reloads = []
        section = BookSection(_page(), api, reload=lambda: reloads.append(1))
        controls = section.controls(_entry(status="completed", title_id=None), {}, {})
        again = next(c for c in controls if isinstance(c, ft.TextButton) and _texts(c) == ["Read again"])
        again.on_click(SimpleNamespace(control=again))
        api.rewatch.assert_called_once_with(7)
        assert reloads == [1]

    def test_a_book_not_yet_finished_offers_no_read_again(self):
        controls = BookSection(_page(), _api(), reload=lambda: None).controls(
            _entry(status="watching", title_id=None), {}, {}
        )
        assert not any(_texts(c) == ["Read again"] for c in controls)


class TestQuickTapsDuringTheSave:
    """A tap made while a save is on the wire is kept, sent after it, and never undone by the save's answer."""

    def test_a_tap_made_while_the_save_is_in_flight_is_kept_and_sent_next(self):
        api = _api()
        saved = []
        quick = QuickPages(_page(), api, _entry(), on_answer=lambda e, ok: saved.append(e) if ok else None)
        sent = []

        def answer(entry_id, body):
            sent.append(body["pages_read"])
            if len(sent) == 1:
                quick.tap(25)  # the reader taps again while the first save is on its way
                return _entry(pages_read=body["pages_read"])
            return _entry(pages_read=body["pages_read"])

        api.update_media.side_effect = answer
        with patch.object(quick_pages.threading, "Timer"):
            quick.tap(10)
            quick.flush()
            assert quick.shown == 85
            assert saved == []  # the first answer is not the page on screen: its own on_saved waits
            quick.flush()
        assert sent == [60, 85]
        assert quick.shown == 85
        assert [e["pages_read"] for e in saved] == [85]

    def test_a_failed_save_keeps_a_tap_made_meanwhile(self):
        api = _api()
        quick = QuickPages(_page(), api, _entry(), on_answer=lambda e, ok: None)

        def fail(entry_id, body):
            quick.tap(25)
            raise ApiError(500, "boom")

        api.update_media.side_effect = fail
        with patch.object(quick_pages.threading, "Timer"):
            quick.tap(10)
            quick.flush()
        assert quick.shown == 85

    def test_a_save_with_no_tap_after_it_shows_the_servers_answer(self):
        api = _api()
        api.update_media.return_value = _entry(pages_read=60)
        saved = []
        quick = QuickPages(_page(), api, _entry(), on_answer=lambda e, ok: saved.append(e) if ok else None)
        with patch.object(quick_pages.threading, "Timer"):
            quick.tap(10)
            quick.flush()
        assert quick.shown == 60
        assert len(saved) == 1


class TestOneShotRequests:
    """A one-shot button or field sends once: a tap, or Enter then blur, during the first request is refused."""

    def test_a_second_read_again_while_the_first_is_on_its_way_is_refused(self):
        api = _api()
        reloads = []
        section = BookSection(_page(), api, reload=lambda: reloads.append(1))
        controls = section.controls(_entry(status="completed", title_id=None), {}, {})
        again = next(c for c in controls if isinstance(c, ft.TextButton) and _texts(c) == ["Read again"])

        def rewatch(item_id):
            again.on_click(SimpleNamespace(control=again))  # the second tap, before the first answer
            return {}

        api.rewatch.side_effect = rewatch
        again.on_click(SimpleNamespace(control=again))
        assert api.rewatch.call_count == 1
        assert reloads == [1]

    def test_enter_then_blur_on_the_rating_sends_one_request(self):
        api = _api()
        section = BookSection(_page(), api, reload=lambda: None)
        controls = section.controls(_entry(rating=None, status="watching", title_id=None), {}, {})
        rating = next(c for c in controls if isinstance(c, ft.TextField) and c.label == "Rating")
        rating.value = "60"

        def blur_while_saving(entry_id, body):
            rating.on_blur(SimpleNamespace())  # the blur of the same edit, while Enter's save is on its way
            return _entry(rating=60)

        api.update_media.side_effect = blur_while_saving
        rating.on_submit(SimpleNamespace())
        api.update_media.assert_called_once_with(7, {"rating": 60})


class TestQuickFailureRepaint:
    """A failed quick save puts the page back on the card, not only in the batch."""

    def test_the_card_repaints_the_page_it_really_has(self):
        api = _api()
        api.update_media.side_effect = ApiError(500, "boom")
        card = BookCard(_page(), api, _entry(), on_changed=lambda: None)
        with patch.object(quick_pages.threading, "Timer"):
            card._quick_tap(10)()  # shows 60
            card._quick.flush()  # the save fails
        assert card._line.value == "Page 50 of 500 · 10%"
        assert card._progress.field.value == "50"

    def test_a_failed_save_hands_back_the_page_it_has(self):
        api = _api()
        api.update_media.side_effect = ApiError(500, "boom")
        answers = []
        quick = QuickPages(_page(), api, _entry(), on_answer=lambda e, ok: answers.append((e["pages_read"], ok)))
        with patch.object(quick_pages.threading, "Timer"):
            quick.tap(10)
            quick.flush()
        assert answers == [(50, False)]


class TestBookLoadRetryAndNewestWins:
    def test_an_older_load_does_not_paint_over_a_newer_one(self):
        body = ft.Column()
        api = _api()
        loader = _BookLoad(_page({"item_id": 7}), api, ctx={"item_id": 7}, body=body)
        loader._section = MagicMock()
        loader._section.controls.side_effect = lambda entry, catalog, details: [ft.Text(str(entry["pages_read"]))]
        calls = []

        def get_media(item_id):
            calls.append(item_id)
            if len(calls) == 1:
                loader.load()  # a newer load runs and paints while this older one is still fetching
                return _entry(pages_read=99)  # the older answer lands last
            return _entry(pages_read=60)

        api.get_media.side_effect = get_media
        loader.load()
        assert [t.value for t in body.controls] == ["60"]

    def test_a_failed_load_shows_its_error_with_try_again_and_the_retry_loads_again(self):
        body = ft.Column()
        api = _api()
        api.get_media.side_effect = [ApiError(500, "boom"), _entry()]
        loader = _BookLoad(_page({"item_id": 7}), api, ctx={"item_id": 7}, body=body)
        loader._section = MagicMock()
        loader._section.controls.return_value = [ft.Text("the book")]
        loader.load()
        failure = body.controls[0]
        assert isinstance(failure, ft.Column)
        assert isinstance(failure.controls[1], ft.OutlinedButton)
        failure.controls[1].on_click(None)
        assert [t.value for t in body.controls] == ["the book"]
        assert api.get_media.call_count == 2


class TestBookActionFailures:
    """A failed book action (an unreachable server included) shows one translated line; nothing escapes the thread."""

    def test_an_unreachable_server_is_shown_once_and_no_reload_follows(self):
        api = _api()
        api.rewatch.side_effect = httpx.ConnectError("refused")
        reloads = []
        notifier = MagicMock()
        with patch.object(book_section, "make_notifier", return_value=notifier):
            section = BookSection(_page(), api, reload=lambda: reloads.append(1))
        again = next(
            c
            for c in section.controls(_entry(status="completed", title_id=None), {}, {})
            if isinstance(c, ft.TextButton) and _texts(c) == ["Read again"]
        )
        again.on_click(SimpleNamespace(control=again))
        notifier.assert_called_once_with("Cannot reach server", error=True)
        assert reloads == []

    def test_a_dropped_connection_on_a_rating_is_shown_in_the_field(self):
        api = _api()
        api.update_media.side_effect = httpx.ConnectError("down")
        section = BookSection(_page(), api, reload=lambda: None)
        field = ft.TextField(value="50")
        section._save_rating(_entry(rating=None), field, False)
        assert field.error_text == "Cannot reach server"

    def test_an_expired_session_on_a_note_sends_to_login_and_shows_nothing(self):
        api = _api()
        api.update_media.side_effect = ApiError(401, "expired")
        page = _page()
        notifier = MagicMock()
        with patch.object(book_section, "make_notifier", return_value=notifier):
            section = BookSection(page, api, reload=lambda: None)
            section._save_notes(_entry(notes=None), SimpleNamespace(value="new"))
        notifier.assert_not_called()
        api.logout.assert_called_once()
