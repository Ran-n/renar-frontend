#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:35:41.277203
Revised: 2026/12/14 19:35:55.595101

The book page field when a page is typed while the last one is still saving: the typed page is kept and sent next,
the callers hear of every save that landed, and a refusal stays with the text it refers to.
"""

from test_book_pages import _api, _entry, _page

from api_client import ApiError
from views.title.book_progress import PageProgress


class TestPageProgressTypedDuringTheSave:
    """What the field and the callers see when a page is typed while the last one is still saving."""

    def _progress(self, typed: str, second=None):
        api = _api()
        saved = []
        progress = PageProgress(_page(), api, _entry(status="planned"), on_saved=saved.append)

        def answer(entry_id, body):
            if body["pages_read"] == 80:
                progress.field.value = typed
                progress.save()  # the blur, during the first save
                return _entry(pages_read=80, status="watching")
            if second is not None:
                raise second
            return _entry(pages_read=body["pages_read"])

        api.update_media.side_effect = answer
        progress.field.value = "80"
        progress.save(True)
        return progress, saved

    def test_a_failed_second_save_still_reports_the_first_and_keeps_the_typed_page(self):
        """Regression: the second save failed, so on_saved never ran for the first: the book stayed "Planned"."""
        progress, saved = self._progress("90", second=ApiError(500, "boom"))
        assert [(e["pages_read"], e["status"]) for e in saved] == [(80, "watching")]
        assert progress.field.value == "90"
        assert progress.field.error_text

    def test_an_unreadable_page_typed_meanwhile_stays_with_its_refusal(self):
        """Regression: the first save's answer overwrote "-" with 80 and the refusal stayed under the wrong value."""
        progress, saved = self._progress("-")
        assert progress.field.value == "-"
        assert progress.field.error_text == "Enter a page number"
        assert [e["pages_read"] for e in saved] == [80]

    def test_a_page_typed_while_the_save_is_on_its_way_is_kept_and_sent_next(self):
        """Regression: Enter saved 80, the reader typed 90 and left the field during the request; the answer put 80
        back in the field and 90 was lost without a word."""
        api = _api()
        saved = []
        progress = PageProgress(_page(), api, _entry(), on_saved=saved.append)

        def answer(entry_id, body):
            if body["pages_read"] == 80:
                progress.field.value = "90"
                progress.save()  # the blur, refused while the first save is on its way
            return _entry(pages_read=body["pages_read"])

        api.update_media.side_effect = answer
        progress.field.value = "80"
        progress.save(True)
        assert [c.args[1]["pages_read"] for c in api.update_media.call_args_list] == [80, 90]
        assert progress.field.value == "90"
        assert progress.entry["pages_read"] == 90
        # on_saved may rebuild the page around a new field: it runs once, for the page on screen, after the last save
        assert [e["pages_read"] for e in saved] == [90]
