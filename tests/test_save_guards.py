#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:37:49.140522
Revised: 2026/12/14 01:37:49.140522
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
from test_custom_theme_builder_view import EDIT_CTX, build_view

from api_client import ApiError
from views.single_action import SingleAction

_BUSY = "The server is busy, please try again"
_SAVE = "views.profile.custom_theme_builder_view.save_custom_theme"


def _page() -> SimpleNamespace:
    return SimpleNamespace(_renar_lang="en", run_thread=lambda fn, *a, **k: fn(*a, **k), update=lambda: None)


def _label(ctrl) -> object:
    content = getattr(ctrl, "content", None)
    return getattr(content, "value", content)


def _find_save_button(ctrl) -> ft.FilledButton | None:
    if isinstance(ctrl, ft.FilledButton) and _label(ctrl) == "Save theme":
        return ctrl
    children = list(getattr(ctrl, "controls", None) or [])
    if getattr(ctrl, "content", None) is not None:
        children.append(ctrl.content)
    for child in children:
        if not isinstance(child, str):
            found = _find_save_button(child)
            if found is not None:
                return found
    return None


class TestThemeSaveOnce:
    def _view(self):
        view, _api, page = build_view(edit_ctx=EDIT_CTX)
        queue: list = []
        page.run_task = queue.append  # saves are queued, so a second tap can land while the first is pending
        return _find_save_button(view), queue

    def test_a_second_click_while_the_save_is_pending_makes_no_second_save(self):
        save_btn, queue = self._view()
        with patch(_SAVE, new_callable=AsyncMock) as save:
            save.return_value = EDIT_CTX
            save_btn.on_click(None)
            save_btn.on_click(None)
            assert len(queue) == 1
            asyncio.run(queue[0]())
        assert save.call_count == 1

    def test_a_failed_save_frees_the_next_try(self):
        save_btn, queue = self._view()
        with patch(_SAVE, new_callable=AsyncMock) as save:
            save.side_effect = [RuntimeError("disk full"), EDIT_CTX]
            save_btn.on_click(None)
            asyncio.run(queue.pop(0)())
            save_btn.on_click(None)
            assert len(queue) == 1  # the second try was let through
            asyncio.run(queue[0]())
        assert save.call_count == 2


class TestSingleActionSlot:
    def test_claim_refuses_a_second_claim_until_release(self):
        once = SingleAction(_page(), MagicMock(), lambda msg: None)
        assert once.claim() is True
        assert once.busy is True
        assert once.claim() is False
        once.release()
        assert once.busy is False
        assert once.claim() is True

    def test_on_error_given_to_run_is_used_instead_of_the_constructor_one(self):
        seen: dict = {}
        once = SingleAction(_page(), MagicMock(), lambda msg: seen.setdefault("constructor", msg))

        def boom():
            raise ApiError(500, _BUSY)

        once.run(boom, on_success=lambda: None, on_error=lambda msg: seen.setdefault("per_call", msg))
        assert "constructor" not in seen
        assert seen["per_call"] == _BUSY
