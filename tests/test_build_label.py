#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.982368
Revised: 2026/11/29 22:29:47.982368

The Profile label of a build channel: the stamped "unknown" is translated like the other labels.
"""

from licenses import build_label


def _translate(text: str) -> str:
    return f"<{text}>"


def test_the_stamped_unknown_channel_gets_the_translated_unknown():
    assert build_label("unknown", _translate) == "<Unknown>"


def test_a_blank_channel_is_unknown():
    assert build_label("   ", _translate) == "<Unknown>"


def test_another_channel_name_is_title_cased():
    assert build_label("nightly", lambda text: text) == "Nightly"
