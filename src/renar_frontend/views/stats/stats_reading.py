#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:34:14.037573
Revised: 2026/12/10 10:34:14.037573


Stats' reading cards (TODO 64): books read, reading now and pages read,
drawn from the backend's GET /stats keys ``books_read``, ``books_reading``
and ``pages_read``. A server without those keys hides the row and logs one
WARNING; the release gate means the app shouldn't meet such a server.
"""

import logging

import flet as ft

from views.stats.stats_shared import stat_card

_log = logging.getLogger(__name__)

READING_KEYS = ("books_read", "books_reading", "pages_read")
_warned = {"missing": False}


def reading_controls(stats: dict, acc: dict, translate) -> list[ft.Control]:
    """The reading row, as a list to extend the stats page with (empty when the payload has no reading keys)."""
    try:
        books_read, books_reading, pages_read = (stats[key] for key in READING_KEYS)
    except KeyError as missing:
        if not _warned["missing"]:
            _warned["missing"] = True
            _log.warning("GET /stats has no %s; the reading cards are hidden", missing)
        return []
    return [
        ft.Row(
            [
                stat_card(str(books_read), translate("Books read"), ft.Icons.MENU_BOOK, acc["aqua"]),
                stat_card(str(books_reading), translate("Reading now"), ft.Icons.AUTO_STORIES, acc["red"]),
                stat_card(str(pages_read), translate("Pages read"), ft.Icons.LAYERS, acc["yellow"]),
            ],
            spacing=12,
        )
    ]
