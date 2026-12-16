#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:24:06.217338
Revised: 2026/12/14 19:24:06.217338

New-episode notifications in the reader's language: the server's English title and
body are read back and said through the translation table; other notifications and
unknown shapes are shown as they came.
"""

import pytest

from i18n.translations import TRANSLATIONS
from views.social.notification_text import notification_body, notification_title


def _episode(title: str, body: str) -> dict:
    return {"kind": "new_episode", "title": title, "body": body}


def _in(lang: str):
    return lambda s: TRANSLATIONS[lang].get(s, s)


def test_a_new_episode_reads_in_galician():
    n = _episode("New episode: Severance", "S02E03 · Who Is Alive? · aired 2026-12-01")
    assert notification_title(n, _in("gl")) == "Novo episodio: Severance"
    assert notification_body(n, _in("gl")) == "S02E03 · Who Is Alive? · emitido o 2026-12-01"


def test_an_unnamed_episode_is_named_in_the_readers_language():
    n = _episode("New episode: Dark", "S01E04 · Episode 4 · aired 2026-12-01")
    assert notification_body(n, _in("eo")) == "S01E04 · Epizodo 4 · elsendita je 2026-12-01"


def test_an_episode_name_with_the_separator_is_kept_whole():
    n = _episode("New episode: X", "S01E01 · Part 1 · The Start · aired 2026-12-01")
    assert notification_body(n, _in("es")) == "S01E01 · Part 1 · The Start · emitido el 2026-12-01"


@pytest.mark.parametrize("lang", ["gl", "pt", "es", "eo"])
def test_english_reads_as_the_server_wrote_it_and_every_locale_translates(lang):
    n = _episode("New episode: Dark", "S01E04 · Secrets · aired 2026-12-01")
    assert notification_title(n, lambda s: s) == "New episode: Dark"
    assert notification_body(n, lambda s: s) == "S01E04 · Secrets · aired 2026-12-01"
    assert notification_title(n, _in(lang)) != "New episode: Dark"
    assert "aired" not in notification_body(n, _in(lang))


def test_a_legal_notice_and_an_unknown_shape_are_shown_as_they_came():
    legal = {"kind": "legal_update", "title": "New episode: not really", "body": "S01E01 · x · aired 2026-12-01"}
    assert notification_title(legal, _in("gl")) == legal["title"]
    assert notification_body(legal, _in("gl")) == legal["body"]
    odd = _episode("A new season", "Something else")
    assert notification_title(odd, _in("gl")) == "A new season"
    assert notification_body(odd, _in("gl")) == "Something else"
