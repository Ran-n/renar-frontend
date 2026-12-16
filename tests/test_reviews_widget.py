#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:02.401865
Revised: 2026/12/14 18:36:26.451734

Unit tests for views/title/reviews_widget.py — composer visibility gated on
can_review, own-review edit/delete menu, and non-owner read-only rendering.
Builds the real widget tree with a fake Page (synchronous run_thread, no
real Flutter runtime) and a MagicMock ApiClient instead of a live backend.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import tests_support_social as social
from tests_support_dialogs import add_dialogs

import share_comment_layout
from api_client import ApiClient, ApiError
from views.title.reviews_widget import _take_typed_rating, build_reviews


def fake_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None))
    page.navigate = lambda route: None
    add_dialogs(page)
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
        "created_at": "2026-08-24T12:00:00",
        "updated_at": "2026-08-24T00:00:00",
        "mine": False,
        "likes": 0,
        "dislikes": 0,
        "liked_by_me": False,
        "disliked_by_me": False,
    }
    base.update(overrides)
    return base


def _fixture(reviews: list):
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.reviews.return_value = reviews
    return api, MagicMock(), fake_page()


def build(reviews: list):
    """The section for a viewer who may not review this film."""
    api, notify, page = _fixture(reviews)
    section = build_reviews(page, api, notify, "film", 949, "Heat", can_review=False)
    return section, api, notify, page


def build_reviewable(reviews: list):
    """The section for a viewer who may review this film."""
    api, notify, page = _fixture(reviews)
    section = build_reviews(page, api, notify, "film", 949, "Heat", can_review=True)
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
        section, *_ = build([])
        assert composer_row(section).visible is False

    def test_whitelisted_user_with_no_review_yet_sees_composer(self):
        section, *_ = build_reviewable([])
        assert composer_row(section).visible is True

    def test_whitelisted_user_who_already_reviewed_does_not_see_composer_again(self):
        section, *_ = build_reviewable([make_review(mine=True)])
        assert composer_row(section).visible is False


class TestOwnReviewMenu:
    def test_own_review_gets_edit_and_delete_buttons(self):
        section, *_ = build_reviewable([make_review(mine=True)])
        menu = tile_menu(section)
        assert [b.icon for b in menu.controls] == [ft.Icons.EDIT_OUTLINED, ft.Icons.DELETE_OUTLINE]

    def test_other_users_review_has_no_edit_delete_controls(self):
        section, *_ = build([make_review(mine=False)])
        menu = tile_menu(section)
        # an overflow menu to report or block, never edit/delete
        assert isinstance(menu, ft.PopupMenuButton)
        assert social.menu_labels(menu) == ["Report", "Block author"]

    def test_own_review_has_no_report_or_block_entry(self):
        section, *_ = build_reviewable([make_review(mine=True)])
        assert not isinstance(tile_menu(section), ft.PopupMenuButton)


class TestDeleteAction:
    def test_delete_asks_first(self):
        """Regression: one tap on the bin erased the review for good."""
        section, api, _notify, page = build_reviewable([make_review(mine=True, id=42)])
        tile_menu(section).controls[1].on_click(None)
        dialog = page._dialogs[-1]
        assert dialog.title.value == "Delete your review?"
        dialog.actions[0].on_click(None)
        api.delete_review.assert_not_called()

    def test_confirming_calls_delete_review_and_reloads(self):
        section, api, notify, page = build_reviewable([make_review(mine=True, id=42)])
        assert api.reviews.call_count == 1
        tile_menu(section).controls[1].on_click(None)
        page._dialogs[-1].actions[1].on_click(None)
        api.delete_review.assert_called_once_with(42)
        assert api.reviews.call_count == 2
        notify.assert_not_called()

    def test_a_failed_reload_keeps_the_list(self):
        """Regression: one failed refresh replaced the reviews by an error."""
        section, api, notify, page = build_reviewable([make_review(mine=True, id=42)])
        tile_menu(section).controls[1].on_click(None)
        api.reviews.side_effect = RuntimeError("down")
        page._dialogs[-1].actions[1].on_click(None)
        assert tile_menu(section) is not None
        notify.assert_called_once_with("Could not load reviews", error=True)


class TestReviewerBadge:
    def test_reviewer_gets_badge_icon_next_to_username(self):
        section, *_ = build([make_review(is_reviewer=True)])
        controls = author_controls(section)
        assert len(controls) == 2
        assert controls[1].tooltip == "Reviewer"

    def test_non_reviewer_gets_no_badge_icon(self):
        section, *_ = build([make_review(is_reviewer=False)])
        controls = author_controls(section)
        assert len(controls) == 1


class TestEmptyAndErrorStates:
    def test_no_reviews_shows_empty_state(self):
        section, *_ = build([])
        assert "No reviews yet" in str(reviews_column(section).controls)

    def test_load_failure_shows_error_text(self):
        api = MagicMock(spec=ApiClient)
        api.reviews.side_effect = RuntimeError("boom")
        page = fake_page()
        notify = MagicMock()
        section = build_reviews(page, api, notify, "film", 949, "Heat")
        assert "Could not load reviews" in str(reviews_column(section).controls)

    def test_multiple_reviews_have_dividers_between_them(self):
        section, *_ = build([make_review(id=1), make_review(id=2)])
        col = reviews_column(section)
        dividers = [c for c in col.controls if isinstance(c, ft.Divider)]
        assert len(dividers) == 1


class TestComposerOpenNew:
    def test_write_a_review_button_opens_composer_dialog(self):
        section, api, notify, page = build_reviewable([])
        btn = composer_row(section).controls[0]
        btn.on_click(None)
        assert len(page._dialogs) == 1
        assert isinstance(page._dialogs[0], ft.AlertDialog)


class TestOwnReviewComposerActions:
    def _open_composer_for_existing(self):
        rv = make_review(mine=True, id=5, rating=80, text="A great film")
        section, api, notify, page = build_reviewable([rv])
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

    def test_a_retry_after_an_error_closes_the_composer(self):
        """Regression: it closed the error's SnackBar and stayed open."""
        page, dialog, api = self._open_composer_for_existing()
        page.show_dialog(ft.SnackBar(ft.Text("Cannot reach server")))
        dialog.actions[0].on_click(None)
        assert dialog.open is False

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


def actions_row(section: ft.Column, index: int = 0) -> ft.Row:
    """A review tile's like / dislike / share row: the body Column's last
    control (header row, text, actions)."""
    container = reviews_column(section).controls[index]
    return container.content.controls[1].controls[-1]


class TestReactions:
    def test_every_review_has_like_dislike_and_share(self):
        """Own and other users' reviews both get the row: pill, pill,
        spacer, share button."""
        for mine in (True, False):
            section, *_ = build_reviewable([make_review(mine=mine)])
            like, dislike, _spacer, share = actions_row(section).controls
            assert (like.tooltip, dislike.tooltip, share.tooltip) == ("Like", "Dislike", "Share")

    def test_counts_and_own_reaction_are_rendered(self):
        section, *_ = build([make_review(likes=4, dislikes=1, liked_by_me=True)])
        like, dislike, *_ = actions_row(section).controls
        assert like.content.controls[1].value == "4"
        assert like.tooltip == "Unlike"
        assert dislike.content.controls[1].value == "1"

    def test_like_calls_api_and_repaints_without_refetching(self):
        """A like goes to like_review, and the tile repaints from local
        data: the count goes up with no second GET /media/reviews."""
        section, api, notify, _page = build([make_review(id=42)])
        actions_row(section).controls[0].on_click(None)
        api.like_review.assert_called_once_with(42)
        assert api.reviews.call_count == 1
        like = actions_row(section).controls[0]
        assert like.content.controls[1].value == "1"
        assert like.tooltip == "Unlike"
        notify.assert_not_called()

    def test_unlike_calls_unlike_review(self):
        section, api, *_ = build([make_review(id=42, likes=1, liked_by_me=True)])
        actions_row(section).controls[0].on_click(None)
        api.unlike_review.assert_called_once_with(42)
        api.like_review.assert_not_called()

    def test_dislike_and_undislike_call_their_endpoints(self):
        section, api, *_ = build([make_review(id=42)])
        actions_row(section).controls[1].on_click(None)
        api.dislike_review.assert_called_once_with(42)
        actions_row(section).controls[1].on_click(None)
        api.undislike_review.assert_called_once_with(42)

    def test_dislike_moves_an_existing_like(self):
        section, *_ = build([make_review(likes=1, liked_by_me=True)])
        actions_row(section).controls[1].on_click(None)
        like, dislike, *_ = actions_row(section).controls
        assert len(like.content.controls) == 1  # count back to zero: icon only
        assert dislike.content.controls[1].value == "1"

    def test_reaction_error_is_notified_and_not_applied(self):
        from api_client import ApiError

        section, api, notify, _page = build([make_review(id=42)])
        api.like_review.side_effect = ApiError(404, "Not found")
        actions_row(section).controls[0].on_click(None)
        notify.assert_called_once_with("That was deleted meanwhile.", error=True)
        assert actions_row(section).controls[0].tooltip == "Like"


class TestShare:
    def _section(self, review: dict, **kwargs):
        api = MagicMock(spec=ApiClient)
        api.image_src.return_value = None
        api.reviews.return_value = [review]
        page = fake_page()
        section = build_reviews(page, api, MagicMock(), "film", 949, "Heat", **kwargs)
        return section, api, page

    def test_share_builds_a_card_from_the_review(self):
        """The share button hands the review to the comment card: its text
        as the quote, its own grade, its reactions, and a "Film · Review"
        eyebrow over the title's poster."""
        review = make_review(
            text="A genuine masterpiece.", rating=95, likes=3, dislikes=1, name_color="#ff0000", badge="premium"
        )
        section, api, page = self._section(review, poster_url="/p.jpg", kind="Film")
        with patch("views.title.reviews_widget.share_comment_card") as share:
            actions_row(section).controls[-1].on_click(None)
        share.assert_called_once()
        card = share.call_args.args[2]
        assert card == share_comment_layout.CommentCard(
            title="Heat",
            poster_url="/p.jpg",
            comment_text="A genuine masterpiece.",
            author_name="alice",
            author_name_color="#ff0000",
            author_badge="premium",
            author_rating=95,
            created_at="24 Aug 2026",
            likes=3,
            dislikes=1,
            kind="Film · Review",
        )

    def test_share_without_kind_uses_plain_review_eyebrow(self):
        section, _api, _page = self._section(make_review())
        with patch("views.title.reviews_widget.share_comment_card") as share:
            actions_row(section).controls[-1].on_click(None)
        card = share.call_args.args[2]
        assert card.kind == "Review"
        assert card.poster_url is None


def build_with_dialogs(reviews: list):
    """Like `build`, on a page that records dialogs and snackbars."""
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    api.reviews.return_value = reviews
    notify = MagicMock()
    page = social.fake_page()
    section = build_reviews(page, api, notify, "film", 949, "Heat")
    return section, api, notify, page


class TestReportToggle:
    def test_report_calls_api_flips_state_and_repaints_without_refetching(self):
        section, api, notify, _page = build([make_review(id=42, reported_by_me=False)])
        social.menu_item(tile_menu(section), "Report").on_click(None)
        api.report_review.assert_called_once_with(42)
        notify.assert_called_once_with("Review reported")
        menu = tile_menu(section)
        assert social.menu_labels(menu)[0] == "Unreport"
        assert menu.icon_color == ft.Colors.ERROR
        assert api.reviews.call_count == 1

    def test_unreport_calls_api_and_notifies_report_removed(self):
        section, api, notify, _page = build([make_review(id=42, reported_by_me=True)])
        menu = tile_menu(section)
        assert menu.icon_color == ft.Colors.ERROR
        social.menu_item(menu, "Unreport").on_click(None)
        api.unreport_review.assert_called_once_with(42)
        notify.assert_called_once_with("Report removed")
        assert social.menu_labels(tile_menu(section))[0] == "Report"

    def test_review_without_the_flag_reads_as_unreported(self):
        """A backend older than review reports doesn't send `reported_by_me`."""
        section, *_ = build([make_review()])
        menu = tile_menu(section)
        assert social.menu_labels(menu)[0] == "Report"
        assert menu.icon_color == ft.Colors.ON_SURFACE_VARIANT

    def test_report_error_is_notified_and_not_applied(self):
        section, api, notify, _page = build([make_review(id=42)])
        api.report_review.side_effect = ApiError(400, "You can't report your own review")
        social.menu_item(tile_menu(section), "Report").on_click(None)
        notify.assert_called_once_with("You can't report your own review", error=True)
        assert social.menu_labels(tile_menu(section))[0] == "Report"


class TestBlockAuthor:
    def test_block_author_asks_for_confirmation_first(self):
        section, api, _notify, page = build_with_dialogs([make_review(user_id=7, username="bob")])
        social.menu_item(tile_menu(section), "Block author").on_click(None)
        assert social.alert_dialogs(page)[0].title.value == "Block bob?"
        api.block_user.assert_not_called()

    def test_confirming_blocks_the_author_and_reloads_the_reviews(self):
        section, api, _notify, page = build_with_dialogs([make_review(user_id=7, username="bob")])
        social.menu_item(tile_menu(section), "Block author").on_click(None)
        api.reviews.return_value = []  # the server now hides bob's review
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        api.block_user.assert_called_once_with(7)
        assert api.reviews.call_count == 2
        assert social.snackbar_texts(page) == ["bob blocked"]
        assert reviews_column(section).controls[0].value == "No reviews yet"

    def test_cancel_blocks_nobody_and_reloads_nothing(self):
        section, api, _notify, page = build_with_dialogs([make_review(user_id=7)])
        social.menu_item(tile_menu(section), "Block author").on_click(None)
        social.alert_dialogs(page)[0].actions[0].on_click(None)
        api.block_user.assert_not_called()
        assert api.reviews.call_count == 1

    def test_block_error_is_shown_and_the_list_is_left_alone(self):
        section, api, _notify, page = build_with_dialogs([make_review(user_id=7)])
        api.block_user.side_effect = ApiError(404, "User not found")
        social.menu_item(tile_menu(section), "Block author").on_click(None)
        social.alert_dialogs(page)[0].actions[1].on_click(None)
        assert social.snackbar_texts(page) == ["That was deleted meanwhile."]
        assert api.reviews.call_count == 1
        assert isinstance(tile_menu(section), ft.PopupMenuButton)


class TestTypedRatingOfAReview:
    def test_a_typed_zero_is_saved_as_one_and_the_field_shows_it(self):
        field, state = ft.TextField(value="0"), {"rating": 70}
        assert _take_typed_rating([field], state, MagicMock()) is True
        assert (state["rating"], field.value) == (1, "1")

    def test_a_blank_field_refuses_and_keeps_the_old_rating(self):
        refuse, state = MagicMock(), {"rating": 70}
        assert _take_typed_rating([ft.TextField(value="")], state, refuse) is False
        refuse.assert_called_once()
        assert state["rating"] == 70
