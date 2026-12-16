#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:11:12.316625
Revised: 2026/12/14 18:12:12.283581

Text typed while a request is on its way is not lost when the request succeeds. The profile's field shows the stored
value after its save only while it still holds what was sent; a comment box is cleared after a send only while it still
holds the text that was sent.
"""

from unittest.mock import MagicMock, patch

import flet as ft
from test_comments_widget import fake_page as comments_page
from test_edit_profile_view import fake_page as profile_page
from test_edit_profile_view import make_api as profile_api

from api_client import ApiClient
from views.profile.edit_profile_view import edit_profile_view
from views.title.comments_widget import build_comments


def _username_row(view) -> ft.Row:
    return next(c for c in view.controls[0].controls if isinstance(c, ft.Row))


def test_a_field_typed_over_while_its_save_is_on_its_way_keeps_the_typed_text():
    captured: dict = {}
    with patch(
        "views.profile.edit_profile_view.run_action",
        lambda *a, **k: captured.update(on_success=k["on_success"]),
    ):
        view = edit_profile_view(profile_page(), profile_api())
        field, save_icon = _username_row(view).controls[0], _username_row(view).controls[1]
        field.value = "a new name"
        save_icon.on_click(None)  # the save goes out; its answer is not back yet
        field.value = "a new name, typed later"
        captured["on_success"]()
    assert field.value == "a new name, typed later"


def test_a_field_left_as_sent_shows_the_stored_value_after_its_save():
    captured: dict = {}
    with patch(
        "views.profile.edit_profile_view.run_action",
        lambda *a, **k: captured.update(on_success=k["on_success"]),
    ):
        view = edit_profile_view(profile_page(), profile_api())
        field, save_icon = _username_row(view).controls[0], _username_row(view).controls[1]
        stored = field.value
        field.value = "a new name"
        save_icon.on_click(None)
        captured["on_success"]()
    assert field.value == stored


def _section(api: MagicMock):
    api.image_src.return_value = None
    api.comments.return_value = []
    return build_comments(comments_page(), api, MagicMock(), "film", None, "Test")


def test_a_comment_typed_while_it_is_sent_stays_in_the_box():
    api = MagicMock(spec=ApiClient)
    section = _section(api)
    field, send = section.controls[0].controls[0], section.controls[0].controls[2]
    field.value = "Hello world"

    def post(thread, text):
        field.value = "the next thought"  # typed while the send is on its way

    api.post_comment.side_effect = post
    send.on_click(None)
    assert field.value == "the next thought"


def test_a_comment_sent_as_typed_clears_the_box():
    api = MagicMock(spec=ApiClient)
    section = _section(api)
    field, send = section.controls[0].controls[0], section.controls[0].controls[2]
    field.value = "Hello world"
    send.on_click(None)
    api.post_comment.assert_called_once()
    assert field.value == ""
