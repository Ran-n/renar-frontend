#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:21:47.135233
Revised: 2026/12/13 23:21:55.771454

A server's error detail in the user's language (i18n/server_text.py): a known detail is translated, a technical one is
shown in its plainer alias, one with a value keeps the value, and anything else has no words, so callers show their
generic line.
"""

from types import SimpleNamespace

import pytest

from i18n import tr
from i18n.server_details import SERVER_DETAIL_ALIASES, SERVER_DETAIL_PATTERNS
from i18n.server_text import server_text
from i18n.translations import TRANSLATIONS


def translator(lang: str):
    return tr(SimpleNamespace(_renar_lang=lang))


def test_a_known_detail_is_translated():
    assert server_text("Incorrect code", translator("es")) == "Código incorrecto"


def test_a_technical_detail_is_shown_in_its_alias():
    assert server_text("watched_at is more than 5 minutes ahead of the server", translator("gl")) == (
        "Esa data está no futuro"
    )


def test_an_episode_not_aired_yet_keeps_its_number_and_date():
    detail = "S01E05 has not aired yet (air date: 2027-01-04)"
    assert server_text(detail, translator("eo")) == "S01E05 ankoraŭ ne elsendiĝis (elsenda dato: 2027-01-04)"


def test_a_ready_export_drops_the_english_countdown():
    detail = "You already have a ready export. You can request a new one in 6 days, 2 hours (2026-12-19 10:00 UTC)."
    assert server_text(detail, translator("es")) == "Ya tienes una exportación lista. Puedes pedir otra más tarde."


def test_an_import_of_the_wrong_kind_names_both_kinds():
    detail = "This looks like a TV Time export, not Renar."
    assert server_text(detail, translator("pt")) == "Isto parece uma exportação de TV Time, não de Renar."


def test_a_detail_the_app_has_no_words_for_is_none():
    assert server_text("Unknown ranking metric: speed", translator("gl")) is None


def test_a_pattern_matches_only_the_whole_detail():
    assert server_text("Oops. A list holds at most 5 titles", translator("en")) is None


@pytest.mark.parametrize("lang", sorted(TRANSLATIONS))
def test_every_alias_and_pattern_key_is_translated(lang):
    table = TRANSLATIONS[lang]
    keys = [*SERVER_DETAIL_ALIASES.values(), *(key for _pattern, key in SERVER_DETAIL_PATTERNS)]
    assert [key for key in keys if key not in table] == []


@pytest.mark.parametrize(
    ("detail", "shown"),
    [
        ("password: String should have at least 8 characters", "La contraseña debe tener al menos 8 caracteres"),
        ("password: Password must be at most 72 bytes", "Esa contraseña es demasiado larga"),
        (
            "username: String should have at most 50 characters",
            "El nombre de usuario puede tener como máximo 50 caracteres",
        ),
        (
            "email: value is not a valid email address: An email address must have an @-sign.",
            ("Esa dirección de correo no es válida"),
        ),
    ],
)
def test_a_refused_sign_up_field_is_named_in_the_users_language(detail, shown):
    assert server_text(detail, translator("es")) == shown


def test_a_refused_field_whose_message_the_app_knows_shows_that_message():
    assert server_text("username: Username must not contain @", translator("en")) == "Username must not contain @"


def test_a_refused_field_with_an_unknown_message_has_no_words():
    assert server_text("username: Input should be a valid string", translator("gl")) is None
