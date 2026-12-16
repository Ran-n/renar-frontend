#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 18:21:11.650888
Revised: 2026/12/14 18:21:11.650888

The guard's numeric settings from the environment: a whole number is used, unset or blank is the default, and a value
that is not a number is logged as an error naming the variable, with the default used. The web server must still start.
"""

import logging

import pytest

import anti_abuse

NAME = "RENAR_TEST_GUARD_NUMBER"


def test_a_whole_number_is_used(monkeypatch):
    monkeypatch.setenv(NAME, "42")
    assert anti_abuse._env_int(NAME, 7) == 42


@pytest.mark.parametrize("value", [None, "", "   "])
def test_unset_or_blank_is_the_default(monkeypatch, value):
    if value is None:
        monkeypatch.delenv(NAME, raising=False)
    else:
        monkeypatch.setenv(NAME, value)
    assert anti_abuse._env_int(NAME, 7) == 7


@pytest.mark.parametrize("value", ["ten", "1.5", "600 per minute"])
def test_a_value_that_is_not_a_number_uses_the_default_and_logs_an_error(monkeypatch, caplog, value):
    monkeypatch.setenv(NAME, value)
    with caplog.at_level(logging.ERROR, logger=anti_abuse.__name__):
        assert anti_abuse._env_int(NAME, 7) == 7
    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert NAME in errors[0].getMessage()
    assert "using the default 7" in errors[0].getMessage()
