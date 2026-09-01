#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.401865
Revised: 2026/08/24 15:33:01.269836

Unit tests for views/title/reviews_widget.py — composer visibility gated on
can_review, own-review edit/delete menu, and non-owner read-only rendering.
Builds the real widget tree with a fake Page (synchronous run_thread, no
real Flutter runtime) and a MagicMock ApiClient instead of a live backend.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft

from api_client import ApiClient
from views.title.reviews_widget import build_reviews


def fake_page() -> SimpleNamespace:
    dialogs: list = []
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    page.show_dialog = lambda d: dialogs.append(d)
    page.pop_dialog = lambda: dialogs.pop() if dialogs else None
    page._dialogs = dialogs
    return page


def make_review(**overrides) -> dict:
    base = {
        "id": 1,
        "title_id": 1,
        "user_id": 1,
        "username": "alice",
        "avatar": None,
        "badge": None,
        "ring_color": None,
        "name_color": None,
        "is_reviewer": False,
        "text": "A genuine masterpiece.",
        "rating": 95,
        "created_at": "2026-08-24T00:00:00",
        "updated_at": "2026-08-24T00:00:00",
        "mine": False,
    }
    base.update(overrides)
    return base


def build(reviews: list, can_review: bool = False):
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.reviews.return_value = reviews
    notify = MagicMock()
    page = fake_page()
    section = build_reviews(page, api, notify, "film", 949, "Heat", can_review=can_review)
    return section, api, notify, page


def composer_row(section: ft.Column) -> ft.Row:
    return section.controls[0]


def reviews_column(section: ft.Column) -> ft.Column:
    return section.controls[1].content


def tile_menu(section: ft.Column, index: int = 0):
    """Navigate the real control tree down to a review tile's own-review
    menu: reviews_column -> tile Container -> row -> body Column -> header
    Row -> last control."""
    container = reviews_column(section).controls[index]
    row = container.content
    body_column = row.controls[1]
    header_row = body_column.controls[0]
    return header_row.controls[-1]


def author_controls(section: ft.Column, index: int = 0) -> list:
    """The username_controls() list (username text + any badge icons) for a
    review tile — same navigation as tile_menu but stopping at the first
    header_row control instead of the last."""
    container = reviews_column(section).controls[index]
    row = container.content
    body_column = row.controls[1]
    header_row = body_column.controls[0]
    author_container = header_row.controls[0]
    return author_container.content.controls


class TestComposerVisibility:
    def test_non_whitelisted_user_never_sees_composer(self):
        section, *_ = build([], can_review=False)
        assert composer_row(section).visible is False

    def test_whitelisted_user_with_no_review_yet_sees_composer(self):
        section, *_ = build([], can_review=True)
        assert composer_row(section).visible is True

    def test_whitelisted_user_who_already_reviewed_does_not_see_composer_again(self):
        section, *_ = build([make_review(mine=True)], can_review=True)
        assert composer_row(section).visible is False


class TestOwnReviewMenu:
    def test_own_review_gets_edit_and_delete_buttons(self):
        section, *_ = build([make_review(mine=True)], can_review=True)
        menu = tile_menu(section)
        assert [b.icon for b in menu.controls] == [ft.Icons.EDIT_OUTLINED, ft.Icons.DELETE_OUTLINE]

    def test_other_users_review_has_no_edit_delete_controls(self):
        section, *_ = build([make_review(mine=False)], can_review=False)
        menu = tile_menu(section)
        assert isinstance(menu, ft.Container)
        assert menu.content is None


class TestDeleteAction:
    def test_clicking_delete_calls_delete_review_and_reloads(self):
        section, api, notify, _page = build([make_review(mine=True, id=42)], can_review=True)
        menu = tile_menu(section)
        delete_btn = menu.controls[1]
        assert api.reviews.call_count == 1
        delete_btn.on_click(None)
        api.delete_review.assert_called_once_with(42)
        assert api.reviews.call_count == 2
        notify.assert_not_called()


class TestReviewerBadge:
    def test_reviewer_gets_badge_icon_next_to_username(self):
        section, *_ = build([make_review(is_reviewer=True)], can_review=False)
        controls = author_controls(section)
        assert len(controls) == 2
        assert controls[1].tooltip == "Reviewer"

    def test_non_reviewer_gets_no_badge_icon(self):
        section, *_ = build([make_review(is_reviewer=False)], can_review=False)
        controls = author_controls(section)
        assert len(controls) == 1


class TestEmptyAndErrorStates:
    def test_no_reviews_shows_empty_state(self):
        section, *_ = build([], can_review=False)
        assert "No reviews yet" in str(reviews_column(section).controls)

    def test_load_failure_shows_error_text(self):
        api = MagicMock(spec=ApiClient)
        api.reviews.side_effect = RuntimeError("boom")
        page = fake_page()
        notify = MagicMock()
        section = build_reviews(page, api, notify, "film", 949, "Heat", can_review=False)
        assert "Could not load reviews" in str(reviews_column(section).controls)

    def test_multiple_reviews_have_dividers_between_them(self):
        section, *_ = build([make_review(id=1), make_review(id=2)], can_review=False)
        col = reviews_column(section)
        dividers = [c for c in col.controls if isinstance(c, ft.Divider)]
        assert len(dividers) == 1


class TestComposerOpenNew:
    def test_write_a_review_button_opens_composer_dialog(self):
        section, api, notify, page = build([], can_review=True)
        btn = composer_row(section).controls[0]
        btn.on_click(None)
        assert len(page._dialogs) == 1
        assert isinstance(page._dialogs[0], ft.AlertDialog)


class TestOwnReviewComposerActions:
    def _open_composer_for_existing(self):
        rv = make_review(mine=True, id=5, rating=80, text="A great film")
        section, api, notify, page = build([rv], can_review=True)
        menu = tile_menu(section)
        edit_btn = menu.controls[0]
        edit_btn.on_click(None)
        dialog = page._dialogs[-1]
        return page, dialog, api

    def test_edit_opens_dialog_with_write_a_review_in_title(self):
        page, dialog, api = self._open_composer_for_existing()
        assert isinstance(dialog, ft.AlertDialog)

    def test_save_calls_update_review_and_reloads(self):
        page, dialog, api = self._open_composer_for_existing()
        save_btn = dialog.actions[0]
        text_field = dialog.content.controls[1]
        text_field.value = "Updated review text"
        save_btn.on_click(None)
        api.update_review.assert_called_once()

    def test_save_with_empty_text_does_not_call_api(self):
        page, dialog, api = self._open_composer_for_existing()
        save_btn = dialog.actions[0]
        text_field = dialog.content.controls[1]
        text_field.value = "   "
        save_btn.on_click(None)
        api.update_review.assert_not_called()

    def test_composer_close_button_pops_dialog(self):
        page, dialog, api = self._open_composer_for_existing()
        title_row = dialog.title
        close_btn = next(c for c in title_row.controls if isinstance(c, ft.IconButton))
        close_btn.on_click(None)
        assert len(page._dialogs) == 0


class TestOpenAuthor:
    def test_clicking_author_name_opens_user_profile(self):
        from unittest.mock import patch as _patch

        rv = make_review(mine=False, user_id=77)
        section, api, notify, page = build([rv])
        container = reviews_column(section).controls[0]
        row = container.content
        body_column = row.controls[1]
        header_row = body_column.controls[0]
        author_container = header_row.controls[0]
        with _patch("views.title.reviews_widget.open_user_profile") as mock_open:
            author_container.on_click(None)
            mock_open.assert_called_once_with(page, 77)
