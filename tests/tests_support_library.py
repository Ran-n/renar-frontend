#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:41:53.236015
Revised: 2026/11/30 21:41:53.236015

Test support for the library views: GET /media answered the way a server
answers that allows each page the size asked for.
"""

from unittest.mock import MagicMock


def pages_as_asked(api: MagicMock):
    """A ``list_media_page`` stand-in for ``api``: the entries come from the
    mock's ``list_media`` (so tests keep setting ``list_media.return_value``
    and ``side_effect``), and the allowed size is the one asked for, as from a
    server below its plan cap."""

    def page(query):
        return api.list_media(query), 60 if query.limit is None else query.limit

    return page
