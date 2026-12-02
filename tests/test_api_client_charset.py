#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.978347
Revised: 2026/11/29 22:29:47.978347

The charset a server names for a file name: a known text charset is used, anything else
falls back to UTF-8 with a logged warning, so one bad header never breaks the download.
"""

import logging

from api_client import _attachment_filename, _text_charset


def test_a_known_text_charset_is_used():
    assert _text_charset("utf-8") == "utf-8"
    assert _text_charset("iso-8859-1") == "iso-8859-1"


def test_a_missing_charset_is_utf8():
    assert _text_charset(None) == "utf-8"
    assert _text_charset("") == "utf-8"


def test_an_unknown_charset_falls_back_to_utf8_and_is_logged(caplog):
    with caplog.at_level(logging.WARNING, logger="api_client"):
        assert _text_charset("no-such-charset") == "utf-8"
    assert "no-such-charset" in caplog.text


def test_a_codec_that_is_not_a_text_encoding_is_refused():
    # codecs.lookup accepts base64, but it can't decode text
    assert _text_charset("base64") == "utf-8"


def test_an_attachment_with_an_unknown_charset_still_gets_its_name():
    header = "attachment; filename*=no-such-charset''na%C3%AFve.7z"
    assert _attachment_filename(header) == "naïve.7z"
