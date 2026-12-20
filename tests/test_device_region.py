#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:07.072542
Revised: 2026/12/20 17:57:07.072542

Unit tests for device_region.py: the countries of the device's languages, which order the watch platforms.
"""

import asyncio
import logging
from types import SimpleNamespace

import pytest

from device_region import device_countries


def _page(answer) -> SimpleNamespace:
    async def get_device_info():
        if isinstance(answer, Exception):
            raise answer
        return answer

    return SimpleNamespace(get_device_info=get_device_info)


def _device(*countries) -> SimpleNamespace:
    return SimpleNamespace(locales=[SimpleNamespace(country_code=code) for code in countries])


@pytest.mark.parametrize(
    ("device", "countries"),
    [
        (_device("ES"), ("ES",)),
        (_device("US", "ES", "US"), ("US", "ES")),
        (_device(None, "", "419", "es", "ES"), ("ES",)),  # a language alone, a world region, a malformed one
        (_device("AA", "BB", "CC", "DD", "EE", "FF"), ("AA", "BB", "CC", "DD", "EE")),
        (_device(), ()),
        (SimpleNamespace(locales=None), ()),
        (None, ()),
    ],
)
def test_the_distinct_countries_in_the_device_s_order(device, countries):
    assert asyncio.run(device_countries(_page(device))) == countries


def test_a_device_that_cannot_tell_has_none_and_is_logged(caplog):
    with caplog.at_level(logging.WARNING):
        assert asyncio.run(device_countries(_page(RuntimeError("no answer")))) == ()
    assert "could not read the device's languages" in caplog.text
