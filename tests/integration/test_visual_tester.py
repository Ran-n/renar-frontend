#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 13:14:41.699750
Revised: 2026/12/23 20:03:22.108240

The closed-test tester's sailboat in the real app: drawn beside the name on Profile in dark and light, and absent for
everyone else. Looks for the badge's own violet instead of comparing with a baseline: the test usernames are random, so
the badge moves with the name's width.
"""

import colorsys
import io

import pytest
from PIL import Image

from .conftest import register_and_login
from .visual_baseline import settled_png
from .visual_support import make_tester, open_route, premium_account, sign_in_for_look

pytestmark = [pytest.mark.ui, pytest.mark.visual]

# The profile's header, where the name and its badges are.
_HEADER = (340, 60, 940, 300)
_VIOLET_HUES = (0.72, 0.80)  # of 0..1: the sailboat's gradient, #C084FC to #8E3FE0
_MIN_PIXELS = 60  # an 18 px sailboat covers about 200


def _violet_pixels(png: bytes) -> int:
    header = Image.open(io.BytesIO(png)).convert("RGB").crop(_HEADER)
    count = 0
    for amount, (red, green, blue) in header.getcolors(maxcolors=header.width * header.height):
        hue, saturation, value = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)
        if _VIOLET_HUES[0] <= hue <= _VIOLET_HUES[1] and saturation > 0.4 and value > 0.6:
            count += amount
    return count


@pytest.mark.parametrize("look", ["dark", "light"])
@pytest.mark.parametrize("is_tester", [True, False], ids=["tester", "not_a_tester"])
def test_only_a_tester_has_the_sailboat(page, live_web, live_backend, api_client, *, look, is_tester):
    username = register_and_login(api_client, live_backend)
    premium_account(live_backend, username)
    sign_in_for_look(page, live_web, username, look=look)
    if is_tester:  # after the theme pick: the tester's line moves the Theme row
        make_tester(live_backend, username)
    open_route(page, live_web, "/library")  # a reload keeps the session: Profile is only read again when entered
    open_route(page, live_web, "/profile")
    page.mouse.move(640, 400)
    page.mouse.wheel(0, -9999)  # Profile opens where it was left: picking the light theme scrolled it down
    png = settled_png(page)
    assert (_violet_pixels(png) >= _MIN_PIXELS) is is_tester
