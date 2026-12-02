#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/11/29 16:25:48.971213

Dates in the UI come from a translatable template ("{day} {month} {year}"),
so a language can order the day, month and year its own way. Every locale
keeps the day-month-year order for now, with its own month abbreviations.
"""

from datetime import date
from types import SimpleNamespace

import pytest

from i18n import tr
from media_labels import format_date


def _translator(lang: str):
    return tr(SimpleNamespace(_renar_lang=lang))


def test_english_dates_read_day_month_year():
    assert format_date(date(2010, 1, 5), _translator("en")) == "05 Jan 2010"


@pytest.mark.parametrize(("lang", "month"), [("gl", "xan"), ("pt", "jan"), ("es", "ene"), ("eo", "jan")])
def test_each_locale_uses_its_own_month_name(lang, month):
    assert format_date(date(2010, 1, 5), _translator(lang)) == f"05 {month} 2010"


def test_the_order_of_the_fields_comes_from_the_translation():
    def reordered(text: str) -> str:
        if text == "{day} {month} {year}":
            return "{year}-{month}-{day}"
        return text

    assert format_date(date(2010, 1, 5), reordered) == "2010-Jan-05"
