#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 10:00:00.000000
Revised: 2026/12/09 10:00:00.000000

Bundled assets read while views are built are read once, not on every build:
the second call is answered from the cache, with the same bytes as the first.
"""

import pytest

from renar_frontend.branding import _asset_b64
from renar_frontend.views.profile.about_rows import _svg_data
from renar_frontend.views.profile.import_view import _tvtime_logo_b64
from renar_frontend.views.profile.legal_view import _tmdb_logo_b64


@pytest.mark.parametrize(
    ("reader", "call"),
    [
        (_asset_b64, lambda: _asset_b64("badge_verified.svg")),
        (_svg_data, lambda: _svg_data("breren-logo-dark.svg")),
        (_tvtime_logo_b64, _tvtime_logo_b64),
        (_tmdb_logo_b64, _tmdb_logo_b64),
    ],
)
def test_the_second_read_is_answered_from_the_cache(reader, call):
    reader.cache_clear()
    first = call()
    second = call()
    assert first and first == second
    assert reader.cache_info().hits == 1
