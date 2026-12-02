#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:46:37.572644
Revised: 2026/11/29 22:29:48.037745

The Breren mark bundled for Profile → About: the file is the original, byte for
byte, and the dark and light copies differ from it only in their colours (the
<style> block and the stroke/fill of each element). Their geometry is unchanged.
"""

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "src" / "renar_frontend" / "assets"
BUNDLED = ASSETS / "breren-logo.svg"
DARK = ASSETS / "breren-logo-dark.svg"
LIGHT = ASSETS / "breren-logo-light.svg"
# SHA-256 of the original mark, as published in the Breren site's repository (public/icons/breren-logo.svg).
# Committed here so the check runs everywhere, with no sibling checkout needed.
ORIGINAL_SHA256 = "eeabe35faf24957582d3f887fa3485c131a35437674aaec1c93cc6f181923031"

_STYLE = re.compile(r"  <style>.*?</style>", re.DOTALL)
_COLOUR_ATTRIBUTE = re.compile(r' (?:stroke|fill)="#[0-9a-fA-F]{6}"')
_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_ELEMENT = re.compile(r'<(?:path|circle) class="(\w+)"[^>]*?(?:stroke|fill)="(#[0-9a-fA-F]{6})"')

COLOURS = {
    DARK: {"outer": "#b0a696", "middle": "#a39d95", "inner": "#928878", "hut": "#c9944f"},
    LIGHT: {"outer": "#33302e", "middle": "#4a4542", "inner": "#635d59", "hut": "#6b4423"},
}


def _geometry(path: Path) -> str:
    """The file with its style block and its element colours taken out."""
    text = _STYLE.sub("<style/>", path.read_text(encoding="utf-8"))
    return _COLOUR_ATTRIBUTE.sub("", text)


def _style(path: Path) -> str:
    return _STYLE.search(path.read_text(encoding="utf-8")).group(0)


def test_the_bundled_mark_is_the_original_byte_for_byte():
    assert hashlib.sha256(BUNDLED.read_bytes()).hexdigest() == ORIGINAL_SHA256


@pytest.mark.parametrize("copy", [DARK, LIGHT])
def test_a_copy_differs_from_the_mark_only_in_its_colours(copy):
    assert _geometry(copy) == _geometry(BUNDLED)


@pytest.mark.parametrize("copy", [DARK, LIGHT])
def test_each_copy_carries_its_colours_in_its_style_block(copy):
    style = _style(copy)
    for colour in COLOURS[copy].values():
        assert colour in style
    assert "@media" not in _COMMENT.sub("", style)


@pytest.mark.parametrize("copy", [DARK, LIGHT])
def test_each_element_carries_its_colour_as_an_attribute(copy):
    found = _ELEMENT.findall(copy.read_text(encoding="utf-8"))
    assert len(found) == 9  # three ramparts and six huts
    for cls, colour in found:
        assert colour == COLOURS[copy][cls]


def test_the_dark_copy_says_why_it_exists():
    style = _style(DARK)
    assert "flutter_svg" in style
    assert "media queries" in style


def test_the_bundled_mark_keeps_its_media_query_for_browsers():
    assert "@media (prefers-color-scheme: dark)" in BUNDLED.read_text(encoding="utf-8")


@pytest.mark.parametrize("svg", [BUNDLED, DARK, LIGHT])
def test_each_file_is_well_formed_xml(svg):
    """A stray markup character inside the <style> block makes the whole file unreadable
    to the renderer, so every copy must parse as XML."""
    assert ET.fromstring(svg.read_bytes()).tag.endswith("svg")
