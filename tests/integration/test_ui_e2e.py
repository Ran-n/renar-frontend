#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 14:45:55.146660
Revised: 2026/08/19 12:15:26.183605

End-to-end tests driving the real Flet web renderer with Playwright,
against a live backend (see tests/integration/conftest.py). The canvas is
a Flutter surface, not real DOM, so interaction is by pixel coordinate
against a screenshot — see
memory/renar-frontend-ui-verification-workflow.md for the pitfalls this
follows (fixed viewport, Windows-path screenshots, signup instead of a
fixture account since none exists yet).
"""

import pytest

pytestmark = pytest.mark.ui


def test_web_server_serves_the_flet_canvas(page, live_web):
    page.goto(live_web)
    # flt-glass-pane is attached (not necessarily "visible" per Playwright's
    # definition — Flutter draws to it via canvas, it never gets normal CSS
    # visibility) as soon as the Flutter engine has booted; page.title() is
    # set by main.py's page setup, which only runs after that boot — the
    # two together confirm the app, not just the loading shell, is up.
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    assert page.title() == "Renar"
