#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.968381
Revised: 2026/11/29 22:29:47.968381

The Home screen's resize handler: a resize repaints the loaded rows while Home is on
show, and the handler drops itself once the user has left the screen.
"""

from test_home_view import TV_ITEM, fake_full_page, make_home_api

from views.home.home_view import home_view


def _home(items):
    page = fake_full_page()
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    home_view(page, make_home_api(items=items))
    return page


def test_a_resize_on_home_repaints_the_loaded_rows():
    page = _home([TV_ITEM])
    jobs = []
    page.run_thread = lambda fn, *a, **k: jobs.append(fn)
    page.on_resize(None)
    assert len(jobs) == 1
    assert page.on_resize is not None  # still on Home: the handler stays


def test_leaving_home_drops_the_resize_handler_without_repainting():
    page = _home([TV_ITEM])
    jobs = []
    page.run_thread = lambda fn, *a, **k: jobs.append(fn)
    page.route = "/library"
    page.on_resize(None)
    assert page.on_resize is None
    assert jobs == []
