#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:41:03.811195
Revised: 2026/12/14 19:41:20.559672
"""

from unittest.mock import MagicMock

import pytest
from test_lists_view import make_item
from tests_support_stale_loads import list_named, page_with_queue, texts_of

from api_client import ApiClient
from views.library.lists_view import list_detail_view, lists_view, open_add_to_list_dialog

_COMMIT = "views.lazy_list._commit"


@pytest.fixture(autouse=True)
def _commit_inline(monkeypatch):
    monkeypatch.setattr(_COMMIT, lambda pg, mutate: mutate())


class TestListDetailOvertaken:
    def test_an_older_detail_load_does_not_paint_over_a_newer_one(self):
        queue: list = []
        page = page_with_queue(queue)
        page.session.store.set("list_id", 1)
        api = MagicMock(spec=ApiClient)
        content = list_detail_view(page, api).controls[0]
        load = queue.pop(0)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        calls: list = []

        def get_list(list_id):
            calls.append(list_id)
            if len(calls) == 1:
                load()  # the same list, reloaded while this fetch runs: it has two items now
                return {"id": 1, "name": "Old", "items": []}
            return {"id": 1, "name": "New", "items": [make_item(id=1), make_item(id=2)]}

        api.get_list.side_effect = get_list
        load()
        assert len(content.controls) == 2  # the two rows of the newer answer, not the empty-list line


class TestListsOvertaken:
    def test_an_older_list_load_does_not_paint_over_a_newer_one(self):
        queue: list = []
        page = page_with_queue(queue)
        api = MagicMock(spec=ApiClient)
        content = lists_view(page, api).controls[0]
        load = queue.pop(0)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        calls: list = []

        def lists():
            calls.append(None)
            if len(calls) == 1:
                load()  # a newer load (say after a create) finishes while this one is still fetching
                return [list_named("Old")]
            return [list_named("New")]

        api.lists.side_effect = lists
        load()
        shown = texts_of(content)
        assert "New" in shown
        assert "Old" not in shown

    def test_an_older_picker_load_does_not_paint_over_a_newer_one(self):
        queue: list = []
        page = page_with_queue(queue)
        api = MagicMock(spec=ApiClient)
        open_add_to_list_dialog(page, api, lambda msg, error=False: None, "film", 949, "Heat")
        load = queue.pop(0)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        calls: list = []

        def lists():
            calls.append(None)
            if len(calls) == 1:
                load()
                return [list_named("Old")]
            return [list_named("New")]

        api.all_lists.side_effect = lists  # the picker reads every page of the lists
        load()
        dialog_text = texts_of(page._dialogs[-1].content)
        assert "New" in dialog_text
        assert "Old" not in dialog_text
