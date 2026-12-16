#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/13 22:50:30.542467

Unit tests for views/title/people_row.py — covers build_people_row:
person with no profile photo (CircleAvatar fallback), person with a profile
url that hits the disk cache (local path used), person with a profile url
not yet cached (warm() called, remote src used), person with a character
field (third column text added), and person without a character field.
Mocks cached_path and warm to control cache-hit/miss behavior.
"""

from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient
from views.title.people_row import build_people_row


def make_api(poster_src_result=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = poster_src_result
    return api


def make_person(**overrides) -> dict:
    base = {"name": "Alice Smith", "profile_url": None, "character": None}
    base.update(overrides)
    return base


class TestPeopleRowNoPhoto:
    def test_returns_container_with_row_content(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person()], api)
        assert isinstance(result, ft.Container)

    def test_no_src_uses_circle_avatar(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person(name="Bob")], api)
        row = result.content
        col = row.controls[0]
        assert isinstance(col.controls[0], ft.CircleAvatar)

    def test_circle_avatar_initial_is_first_letter_of_name(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person(name="Charlie")], api)
        col = result.content.controls[0]
        avatar = col.controls[0]
        assert avatar.content.value == "C"


class TestPeopleRowWithPhoto:
    def test_cached_path_used_as_src_when_available(self):
        api = make_api(poster_src_result="https://example.com/alice.jpg")
        with (
            patch("views.title.people_row.cached_path", return_value="/local/alice.jpg") as mock_cached,
            patch("views.title.people_row.warm") as mock_warm,
        ):
            result = build_people_row([make_person(profile_url="alice.jpg")], api)
            mock_cached.assert_called_once()
            mock_warm.assert_not_called()
            col = result.content.controls[0]
            img_container = col.controls[0]
            assert img_container.content.src == "/local/alice.jpg"

    def test_warm_called_when_not_in_disk_cache(self):
        api = make_api(poster_src_result="https://example.com/bob.jpg")
        with (
            patch("views.title.people_row.cached_path", return_value=None),
            patch("views.title.people_row.warm") as mock_warm,
        ):
            result = build_people_row([make_person(profile_url="bob.jpg")], api)
            mock_warm.assert_called_once_with("https://example.com/bob.jpg")
            col = result.content.controls[0]
            img_container = col.controls[0]
            assert img_container.content.src == "https://example.com/bob.jpg"

    def test_src_result_uses_image_not_circle_avatar(self):
        api = make_api(poster_src_result="https://example.com/img.jpg")
        with (
            patch("views.title.people_row.cached_path", return_value=None),
            patch("views.title.people_row.warm"),
        ):
            result = build_people_row([make_person(profile_url="img.jpg")], api)
            col = result.content.controls[0]
            assert isinstance(col.controls[0], ft.Container)
            assert isinstance(col.controls[0].content, ft.Image)


class TestPeopleRowCharacter:
    def test_character_adds_third_text_item_to_column(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person(name="Dana", character="Dr. Strange")], api)
        col = result.content.controls[0]
        assert len(col.controls) == 3
        assert col.controls[2].value == "Dr. Strange"

    def test_no_character_column_has_two_items(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person(name="Eve")], api)
        col = result.content.controls[0]
        assert len(col.controls) == 2

    def test_empty_people_list_returns_container_with_empty_row(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([], api)
        assert isinstance(result, ft.Container)
        assert result.content.controls == []


class TestPeopleRowWithoutAName:
    def test_a_person_without_a_name_is_skipped_instead_of_failing_the_row(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person(name=None), make_person(name="Dana")], api)
        cards = result.content.controls
        assert len(cards) == 1
        assert cards[0].controls[1].value == "Dana"

    def test_a_person_with_an_empty_name_is_skipped(self):
        api = make_api(poster_src_result=None)
        result = build_people_row([make_person(name="")], api)
        assert result.content.controls == []
