#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/23 00:09:00.683621
Revised: 2026/11/24 10:11:56.370002

The signed-out screens (sign in, create account, confirm e-mail opened
without an account) in both looks, in the real web app. Before sign-in
no theme is chosen, so the screens follow the OS: a browser asking for a
light scheme must get the light look and one asking for dark the dark look
(branding/themes.py's match_signed_out_theme). Guards against a screen that
only ever renders one way: each screen's background has to match the
scheme, and its title text has to stay readable on it (WCAG contrast of at
least 4.5:1 between the background and the darkest/lightest title pixel).
1280x800 viewport, as conftest's ``page`` fixture.
"""

import io

import pytest
from PIL import Image

pytestmark = pytest.mark.ui

BACKGROUND = (20, 20)  # an empty corner
TITLE_BOX = (440, 200, 840, 310)  # "Renar" + the screen title, on sign in and create account
CONFIRM_BOX = (340, 300, 940, 500)  # "Please log in again to continue." and its button
REGISTER_LINK = (639, 614)  # "add person" icon below the login button


def _luminance(rgb) -> float:
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _check_look(page, scheme: str, screen: str, box=TITLE_BOX) -> None:
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    background = shot.getpixel(BACKGROUND)
    light = _luminance(background) > 0.5
    assert light == (scheme == "light"), f"{screen} in a {scheme} browser has background {background}"
    title = shot.crop(box).get_flattened_data()
    best = max(_contrast(px, background) for px in title)
    assert best >= 4.5, f"{screen} title contrast is only {best:.1f}:1 in {scheme}"


@pytest.fixture(params=["light", "dark"])
def scheme_page(request, browser):
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=request.param)
    page = context.new_page()
    yield request.param, page
    context.close()


def _open(page, url: str) -> None:
    page.goto(url)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)


@pytest.mark.parametrize("scheme_page", ["light"], indirect=True)
def test_startup_never_shows_the_other_look(scheme_page, live_web):
    """Every frame from the first paint to the sign-in screen: a light browser
    must not see a dark loading screen on the way. Dark isn't checked: the
    browser's own blank page is white before the app paints."""
    _scheme, page = scheme_page
    page.goto(live_web)
    seen = set()
    for _ in range(40):
        seen.add(Image.open(io.BytesIO(page.screenshot())).convert("RGB").getpixel(BACKGROUND))
        page.wait_for_timeout(100)
    assert all(_luminance(color) > 0.5 for color in seen), f"startup backgrounds: {seen}"


def test_confirm_email_follows_the_os_scheme(scheme_page, live_web):
    scheme, page = scheme_page
    _open(page, f"{live_web}/confirm-email")
    _check_look(page, scheme, "confirm e-mail", CONFIRM_BOX)


def test_a_switch_while_signed_out_repaints_the_screen(scheme_page, live_web):
    scheme, page = scheme_page
    other = "dark" if scheme == "light" else "light"
    _open(page, live_web)
    _check_look(page, scheme, "sign in")
    for wanted in (other, scheme):
        page.emulate_media(color_scheme=wanted)
        page.wait_for_timeout(1500)
        _check_look(page, wanted, f"sign in, switched to {wanted},")


def test_signed_out_screens_follow_the_os_scheme(scheme_page, live_web):
    scheme, page = scheme_page
    _open(page, live_web)
    _check_look(page, scheme, "sign in")
    page.mouse.click(*REGISTER_LINK)
    page.wait_for_timeout(1500)
    _check_look(page, scheme, "create account")
