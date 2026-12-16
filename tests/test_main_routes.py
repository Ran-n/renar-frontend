#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:23:04.000000
Revised: 2026/12/14 01:22:58.798281


main.py's route table has no legacy aliases: the project has no users before 1.0,
so "/detail" and "/catalog" (once aliases of "/title") are gone from the routes and
from the server events' route lists, and nothing navigates to them.
"""

from main import _EVENT_ROUTES, _routes

LEGACY_ALIASES = ("/detail", "/catalog")


def test_the_legacy_detail_and_catalog_routes_are_gone():
    routes = _routes()
    for alias in LEGACY_ALIASES:
        assert alias not in routes


def test_no_server_event_names_the_legacy_routes():
    for names in _EVENT_ROUTES.values():
        for alias in LEGACY_ALIASES:
            assert alias not in names
