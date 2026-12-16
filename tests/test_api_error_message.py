#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/14 18:36:43.904114

What a user is shown for a failed API call (views/ui.py: api_error_message,
run_action) and the accent text style built on halo_style. A server detail
is translated, a non-JSON body never reaches the screen, a transport failure
says the server is unreachable, and any other exception is logged with its
traceback and shown as a generic line.
"""

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import httpx
import pytest

from api_client import ApiError, StaleSessionError
from branding import needs_halo
from i18n import tr
from views.ui import accent_text_style, api_error_message, countdown_pill, gone_line, halo_style, run_action


def page_in(lang: str = "en"):
    return SimpleNamespace(_renar_lang=lang, run_thread=lambda fn, *a, **k: fn(*a, **k))


def translator(lang: str = "en"):
    return tr(page_in(lang))


def test_a_server_detail_the_app_knows_is_shown():
    assert api_error_message(ApiError(409, "Title already in this list"), translator()) == "Title already in this list"


def test_a_server_detail_the_app_has_no_words_for_gets_the_generic_line(caplog):
    with caplog.at_level(logging.WARNING, logger="views.ui"):
        message = api_error_message(ApiError(400, "Bad request here"), translator("gl"))
    assert "400" in message
    assert "Bad request here" not in message
    assert any("no words in the app" in record.getMessage() for record in caplog.records)


def test_a_validation_error_list_never_reaches_the_screen_in_english():
    message = api_error_message(ApiError(422, "Field required; Input should be a valid integer"), translator("es"))
    assert "Field required" not in message
    assert "422" in message


def test_a_technical_server_detail_is_shown_in_plainer_words():
    assert api_error_message(ApiError(422, "watched_at is before 1900"), translator()) == "That date is before 1900"


def test_a_server_detail_with_a_value_keeps_the_value_in_the_users_language():
    message = api_error_message(ApiError(409, "A list holds at most 500 titles"), translator("pt"))
    assert message == "Uma lista tem no máximo 500 títulos"


def test_a_known_server_detail_is_translated():
    message = api_error_message(ApiError(500, "Something went wrong"), translator("gl"))
    assert message == "Algo saíu mal"


def test_an_answer_without_detail_gets_the_generic_line_with_its_status():
    message = api_error_message(ApiError(502, ""), translator())
    assert message == "The server returned an error (HTTP 502). Please try again."


def test_the_generic_line_is_translated_too():
    message = api_error_message(ApiError(502, ""), translator("eo"))
    assert "502" in message
    assert message != "The server returned an error (HTTP 502). Please try again."


def test_a_transport_failure_says_the_server_cannot_be_reached(caplog):
    with caplog.at_level(logging.WARNING, logger="views.ui"):
        message = api_error_message(httpx.ConnectError("refused"), translator())
    assert message == "Cannot reach server"
    assert any("server unreachable" in record.getMessage() for record in caplog.records)


def test_a_specific_unreachable_line_overrides_the_default():
    message = api_error_message(httpx.ReadTimeout("slow"), translator(), "Cannot reach the backend")
    assert message == "Cannot reach the backend"


def test_an_unexpected_exception_is_logged_with_its_traceback_and_shown_generically(caplog):
    with caplog.at_level(logging.ERROR, logger="views.ui"):
        message = api_error_message(KeyError("bug"), translator())
    assert message == "Something went wrong"
    record = next(r for r in caplog.records if r.getMessage() == "unexpected failure")
    assert record.exc_info is not None
    assert record.exc_info[0] is KeyError


def test_a_stale_session_answer_is_never_shown_as_a_detail():
    message = api_error_message(StaleSessionError(), translator())
    assert message == "Your session has ended. Please try again."


def test_run_action_shows_a_transport_failure_as_the_callers_line():
    api = MagicMock()
    shown = []
    run_action(
        page_in(),
        api,
        MagicMock(side_effect=httpx.ConnectError("refused")),
        on_error=shown.append,
        unreachable_msg="Cannot reach server — is the backend running?",
    )
    assert shown == ["Cannot reach server — is the backend running?"]


def test_run_action_shows_any_other_exception_as_something_went_wrong(caplog):
    api = MagicMock()
    shown = []
    with caplog.at_level(logging.ERROR, logger="views.ui"):
        run_action(
            page_in(),
            api,
            MagicMock(side_effect=ValueError("bug")),
            on_error=shown.append,
            unreachable_msg="Cannot reach server",
        )
    assert shown == ["Something went wrong"]
    assert any(record.exc_info is not None for record in caplog.records)


def test_run_action_routes_an_api_error_detail_to_on_error():
    api = MagicMock()
    shown = []
    run_action(
        page_in(),
        api,
        MagicMock(side_effect=ApiError(409, "Title already in this list")),
        on_error=shown.append,
        unreachable_msg="Cannot reach server",
    )
    assert shown == ["Title already in this list"]


def test_run_action_success_calls_on_success_not_on_error():
    succeeded = []
    shown = []
    run_action(
        page_in(),
        MagicMock(),
        MagicMock(return_value=None),
        on_error=shown.append,
        unreachable_msg="Cannot reach server",
        on_success=lambda: succeeded.append(True),
    )
    assert succeeded == [True]
    assert shown == []


# ---------- accent text ----------


@pytest.mark.parametrize("color", ["#ffffff", "#000000", "#808080"])
def test_accent_text_style_keeps_the_colour(color):
    style = accent_text_style(color)
    assert style.color == color


def test_accent_text_style_adds_the_halo_only_where_it_is_needed():
    for color in ("#000000", "#ffffff", "#f5f5f5", "#101010"):
        halo = halo_style(color)
        style = accent_text_style(color)
        assert (style.shadow is not None) == (halo is not None)
        assert needs_halo(color) == (halo is not None)
    saturated = "#fe8019"
    assert halo_style(saturated) is None
    assert accent_text_style(saturated).shadow is None


def test_the_context_goes_into_the_one_log_line(caplog):
    with caplog.at_level(logging.INFO, logger="views.ui"):
        api_error_message(ApiError(502, ""), translator(), context="explore movie trending")
    assert any("(explore movie trending)" in record.getMessage() for record in caplog.records)


def test_a_user_colour_is_lifted_before_it_is_drawn_as_text(monkeypatch):
    monkeypatch.setattr("views.ui.text_user_colour", lambda colour: "#123456" if colour else colour)
    pill = countdown_pill("TODAY", "#ff0000")
    assert pill.content.color == "#123456"
    assert pill.bgcolor == ft.Colors.with_opacity(0.12, "#ff0000")
    assert accent_text_style("#ff0000").color == "#123456"


# ---------- refusals of the server sweep ----------


def test_a_404_shows_the_callers_gone_line():
    message = gone_line(ApiError(404, "Not found"), translator("gl"), "That was deleted meanwhile.")
    assert message == "Iso eliminouse entretanto."


def test_the_gone_line_is_only_for_a_404():
    assert gone_line(ApiError(409, "Title already in this list"), translator(), "That was deleted meanwhile.") is None


def test_run_action_passes_the_gone_line_for_a_404():
    shown = []
    run_action(
        page_in(),
        MagicMock(),
        MagicMock(side_effect=ApiError(404, "User not found")),
        on_error=shown.append,
        unreachable_msg="Cannot reach server",
        gone="That was deleted meanwhile.",
    )
    assert shown == ["That was deleted meanwhile."]


@pytest.mark.parametrize(
    ("status", "detail", "shown"),
    [
        (409, "An import is already running", "Another import is still running. Try again when it has finished."),
        (413, "File too large", "That file is too large to import."),
        (413, "This file is too large to import.", "That file is too large to import."),
        (404, "No rewatch to undo", "There is no rewatch to undo."),
        (422, "a film or book thread has no season or episode", "Films and books have no seasons or episodes."),
        (
            409,
            "You already have this title tracked in your library under that catalog match",
            "This title is already in your library. Refresh and try again.",
        ),
    ],
)
def test_the_refusals_of_the_sweep_read_in_plain_words(status, detail, shown):
    assert api_error_message(ApiError(status, detail), translator()) == shown
