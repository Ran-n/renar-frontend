#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/22 02:00:00.000000
Revised: 2026/12/16 00:10:16.559934

Rendered sign-up consent checkbox, in the real web app, in both looks the
sign-in screens have: a browser asking for a light scheme gets Gruvbox
light, one asking for dark gets Gruvbox soft (no theme is chosen before
sign-in, so they follow the OS; see branding/themes.py). Register starts
dimmed and disabled, ticking "I'm 14 or older and I accept the Terms…"
lights it up, and unticking dims it again. Pixel checks at fixed
coordinates (1280x800 viewport, as conftest's ``page`` fixture). The
background check for the signed-out screens is in
test_e2e_signed_out_themes.py.
"""

import io

import pytest
from PIL import Image

pytestmark = pytest.mark.ui

CHECKBOX = (500, 541)
REGISTER = (560, 614)  # on the button's fill, clear of its icon
BACKGROUND = (20, 20)  # an empty corner
# per browser scheme: the screen background (the theme's own bgcolor, Gruvbox
# light bg0 #fbf1c7 and Gruvbox bg0 #282828, which every view paints since
# 2026-12-10, see docs/design-decisions.md "Every screen paints its theme's own
# background") and the enabled Register fill (the theme's yellow primary)
LOOKS = {
    "light": {"bg": (251, 241, 199), "primary": (181, 118, 20)},
    "dark": {"bg": (40, 40, 40), "primary": (250, 189, 47)},
}


def _pixel(page, xy):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel(xy)


def _near(rgb, want) -> bool:
    return all(abs(a - b) <= 12 for a, b in zip(rgb, want, strict=True))


@pytest.fixture(params=sorted(LOOKS))
def scheme_page(request, browser):
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=request.param)
    page = context.new_page()
    yield request.param, page
    context.close()


def test_register_is_dimmed_until_the_consent_box_is_ticked(scheme_page, live_web):
    scheme, page = scheme_page
    look = LOOKS[scheme]
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)
    page.mouse.click(639, 614)  # "add person" icon below the login button
    page.wait_for_timeout(1500)

    background = _pixel(page, BACKGROUND)
    assert _near(background, look["bg"]), f"{scheme} sign-up background is {background}"
    assert not _near(_pixel(page, REGISTER), look["primary"]), "Register should start dimmed"
    page.mouse.click(*CHECKBOX)
    page.wait_for_timeout(600)
    assert _near(_pixel(page, REGISTER), look["primary"]), "ticking the box should enable Register"
    page.mouse.click(*CHECKBOX)
    page.wait_for_timeout(600)
    assert not _near(_pixel(page, REGISTER), look["primary"]), "unticking should dim Register again"
