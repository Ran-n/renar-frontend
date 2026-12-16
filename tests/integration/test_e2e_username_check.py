#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/09 21:35:15.921252
Revised: 2026/12/11 16:55:46.412342

The signup's live username line in the real web app against a live backend,
in both looks the signed-out screens have (light: Gruvbox light, dark:
Gruvbox): typing a free name shows "Available" in the theme's green, typing a
taken one in another case shows "Taken" in the error colour. Read by pixels
in the strip under the username field (the canvas has no DOM text), at the
1280x800 viewport conftest uses. The visual test keeps reviewed baselines of
both lines in both looks (signup_username_{available,taken}_{dark,light} in
visual_baselines/, compared like test_visual.py's).
"""

import io
import os
import uuid
from pathlib import Path

import pytest
from PIL import Image

from api_client import ApiClient
from branding.themes import DEFAULT_THEME, SIGNED_OUT_LIGHT_THEME, THEMES

from .conftest import register_and_login
from .visual_baseline import compare_to_baseline, settled_png

pytestmark = pytest.mark.ui

SIGNUP_ICON = (639, 614)  # "add person" icon below the login button
USERNAME = (639, 357)  # the signup's username field (where it sits once the line shows)
LINE = (476, 388, 800, 412)  # the line right under it: left, top, right, bottom
THEME_OF = {"light": SIGNED_OUT_LIGHT_THEME, "dark": DEFAULT_THEME}
_SHOTS = os.environ.get("RENAR_E2E_SHOTS")  # a folder to keep the screenshots in, when set


def _rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))


def _count(page, want: tuple[int, int, int], name: str) -> int:
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    if _SHOTS:
        shot.save(Path(_SHOTS) / f"{name}.png")
    strip = shot.crop(LINE)
    pixels = (strip.getpixel((x, y)) for x in range(strip.width) for y in range(strip.height))
    # small anti-aliased text: only its cores come near the exact colour
    return sum(all(abs(a - b) <= 48 for a, b in zip(px, want, strict=True)) for px in pixels)


@pytest.fixture(params=sorted(THEME_OF))
def scheme_page(request, browser):
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=request.param)
    page = context.new_page()
    yield request.param, page
    context.close()


def _open_signup(page, live_web):
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)
    page.mouse.click(*SIGNUP_ICON)
    page.wait_for_timeout(1500)


def _type_name(page, name):
    page.mouse.click(*USERNAME)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(name)
    page.wait_for_timeout(2000)  # the 0.5 s pause, the request and the repaint


def test_the_line_says_available_then_taken(scheme_page, live_web, live_backend, api_client):
    scheme, page = scheme_page
    theme = THEMES[THEME_OF[scheme]]
    green = _rgb(theme["accents"]["green"])
    error = _rgb(theme["theme"].color_scheme.error)
    taken = register_and_login(api_client, live_backend, f"Taken_{uuid.uuid4().hex[:8]}")

    _open_signup(page, live_web)

    _type_name(page, f"free_{uuid.uuid4().hex[:8]}")
    assert _count(page, green, f"{scheme}-available") > 10, f"{scheme}: no green 'Available' under the username"

    _type_name(page, taken.lower())
    assert _count(page, error, f"{scheme}-taken") > 10, f"{scheme}: no red 'Taken' under the username"
    assert _count(page, green, f"{scheme}-taken-green") < 5, f"{scheme}: 'Available' still shown for a taken name"


@pytest.fixture(scope="module")
def fixed_taken_name(live_backend):
    """One fixed taken name for the baselines (the schema lives for the whole run)."""
    client = ApiClient(base_url=live_backend)
    try:
        return register_and_login(client, live_backend, "Visual_Taken")
    finally:
        client.logout()


@pytest.mark.visual
@pytest.mark.parametrize("answer", ["available", "taken"])
def test_the_line_matches_its_baseline(scheme_page, live_web, fixed_taken_name, answer):
    scheme, page = scheme_page
    _open_signup(page, live_web)
    _type_name(page, "visual_free_name" if answer == "available" else fixed_taken_name.lower())
    page.mouse.click(1000, 700)  # off the field, so no blinking caret
    compare_to_baseline(f"signup_username_{answer}_{scheme}", settled_png(page))
