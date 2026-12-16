#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:31:44.672646
Revised: 2026/12/14 19:31:44.672646

A person's counts read with each number in its own words, so "1" is singular whatever the other counts are, in every
language.
"""

import pytest

from i18n.translations import TRANSLATIONS
from views.social.people_counts import profile_counts, search_row_counts


def _in(lang: str):
    return lambda s: TRANSLATIONS[lang].get(s, s)


def test_a_profile_with_one_of_each_is_singular_everywhere():
    """Regression: one saved title read "1 gardados" next to a singular follower count."""
    user = {"followers": 1, "following": 1, "items": 1}
    assert profile_counts(user, str) == "1 follower · 1 following · 1 saved"
    assert profile_counts(user, _in("gl")) == "1 seguidor · 1 seguindo · 1 gardado"
    assert profile_counts(user, _in("eo")) == "1 sekvanto · 1 sekvata · 1 konservita"


def test_many_of_each_is_plural():
    user = {"followers": 3, "following": 0, "items": 12}
    assert profile_counts(user, str) == "3 followers · 0 following · 12 saved"
    assert profile_counts(user, _in("es")) == "3 seguidores · 0 siguiendo · 12 guardados"


def test_a_search_row_mixes_one_and_many():
    assert search_row_counts({"followers": 1, "items": 5}, _in("pt")) == "5 guardados · 1 seguidor"
    assert search_row_counts({"followers": 2, "items": 1}, _in("pt")) == "1 guardado · 2 seguidores"


@pytest.mark.parametrize("lang", ["gl", "pt", "es", "eo"])
def test_every_locale_translates_every_count(lang):
    line = profile_counts({"followers": 2, "following": 2, "items": 2}, _in(lang))
    assert not any(word in line for word in ("followers", "following", "saved"))
