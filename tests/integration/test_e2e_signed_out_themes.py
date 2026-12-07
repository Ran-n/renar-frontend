#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/23 00:09:00.683621
Revised: 2026/12/07 16:22:45.417215

The signed-out screens (sign in, create account, confirm e-mail opened
without an account) in both looks, in the real web app. Before sign-in
no theme is chosen, so the screens follow the OS: a browser asking for a
light scheme must get the light look and one asking for dark the dark look
(branding/themes.py's match_signed_out_theme). Guards against a screen that
only ever renders one way: each screen's background has to match the
scheme, and its title text has to stay readable on it (WCAG contrast of at
least 4.5:1 between the background and the darkest/lightest title pixel).

The welcome tour after the first sign-in follows the same rule with no theme
chosen: each of its pages is checked in both looks (text 4.5:1, dots and the
Next label's fill 3:1 and 4.5:1), and a device switch while it is open repaints
the same page in place. Set RENAR_TOUR_SHOTS to a folder to keep its screenshots.
1280x800 viewport, as conftest's ``page`` fixture.
"""

import io
import os
from pathlib import Path

import pytest
from PIL import Image

from .conftest import TEST_PASSWORD, register_and_login

pytestmark = pytest.mark.ui

BACKGROUND = (20, 20)  # an empty corner
TITLE_BOX = (440, 200, 840, 310)  # "Renar" + the screen title, on sign in and create account
CONFIRM_BOX = (340, 300, 940, 500)  # "Please log in again to continue." and its button
REGISTER_LINK = (639, 614)  # "add person" icon below the login button
LOGO_BOX = (596, 170, 684, 258)  # the sign-in mark, above "Renar"


def _luminance(rgb) -> float:
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# Size reason: over the limits until BACKLOG B63 splits it.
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


def _cold_start(browser, url: str, scheme: str) -> Image.Image:
    """The sign-in screen of a page opened fresh in `scheme`, the reference a switched page must match. Taken once the
    background has settled: a slow start still shows the splash (its own colour) for a moment."""
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=scheme)
    try:
        page = context.new_page()
        _open(page, url)
        previous = None
        for _ in range(20):
            shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
            background = shot.getpixel(BACKGROUND)
            if background == previous and (_luminance(background) > 0.5) == (scheme == "light"):
                return shot
            previous = background
            page.wait_for_timeout(500)
        return shot
    finally:
        context.close()


# Size reason: over the limits until BACKLOG B63 splits it.
def _check_matches_cold_start(page, browser, url: str, scheme: str) -> None:
    """After a switch, the background equals a cold start's, and the mark has at least 3:1 contrast with it."""
    switched = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    cold = _cold_start(browser, url, scheme)
    background = cold.getpixel(BACKGROUND)
    assert switched.getpixel(BACKGROUND) == background, f"switched to {scheme}: background is not a cold start's"
    mark = switched.crop(LOGO_BOX).get_flattened_data()
    best = max(_contrast(px, background) for px in mark)
    assert best >= 3.0, f"switched to {scheme}: logo contrast is only {best:.1f}:1"


def test_a_switch_while_signed_out_repaints_the_screen(scheme_page, live_web, browser):
    scheme, page = scheme_page
    other = "dark" if scheme == "light" else "light"
    _open(page, live_web)
    _check_look(page, scheme, "sign in")
    for wanted in (other, scheme):
        page.emulate_media(color_scheme=wanted)
        page.wait_for_timeout(1500)
        _check_look(page, wanted, f"sign in, switched to {wanted},")
        _check_matches_cold_start(page, browser, live_web, wanted)


def test_signed_out_screens_follow_the_os_scheme(scheme_page, live_web):
    scheme, page = scheme_page
    _open(page, live_web)
    _check_look(page, scheme, "sign in")
    page.mouse.click(*REGISTER_LINK)
    page.wait_for_timeout(1500)
    _check_look(page, scheme, "create account")


# The welcome tour after sign-in: seven pages, Next moves on. Positions are the layout at 1280x800: the intro has no
# hint line, so its text sits lower than the others'. The dots are 8 px circles, 16 px apart, centred on x=640.
TOUR_PAGES = 7
TOUR_NEXT = (1200, 628)  # the Next button on every page
TOUR_TITLE_Y = {"intro": 372, "tab": 324}
TOUR_DESC_Y = {"intro": 427, "tab": 379}
TOUR_DOTS_Y = {"intro": 531, "tab": 483}
TOUR_DOT_X = [592 + 16 * i for i in range(TOUR_PAGES)]
# The page ground: clear of the spotlight on every page (the Home hole is top left, the tab holes at the bottom).
TOUR_BACKGROUND = (20, 420)
TOUR_NEXT_FILL = (1192, 616)  # inside the Next button, above its label


def _tour_kind(index: int) -> str:
    return "intro" if index == 0 else "tab"


def _shots_dir(name: str, tmp_path) -> Path:
    """Where the tour's screenshots go: RENAR_TOUR_SHOTS when set (the Done-when evidence), else the test's tmp dir."""
    base = os.environ.get("RENAR_TOUR_SHOTS")
    path = Path(base, name) if base else tmp_path / name
    path.mkdir(parents=True, exist_ok=True)
    return path


# Size reason: over the limits until BACKLOG B63 splits it.
def _sign_in_to_tour(page, live_web, live_backend, api_client) -> None:
    """Sign a fresh account in through the sign-in screen: the first sign-in lands on the welcome tour."""
    username = register_and_login(api_client, live_backend)
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)
    for x, y, text in ((639, 423, username), (639, 481, TEST_PASSWORD)):
        page.mouse.click(x, y)
        page.keyboard.press("Control+A")
        page.keyboard.press("Delete")
        page.keyboard.type(text)
    page.mouse.click(639, 559)  # Log in
    page.wait_for_timeout(3000)


def _tour_shot(page) -> Image.Image:
    page.mouse.move(2, 790)  # off the Next button, so its hover tint isn't what gets measured
    page.wait_for_timeout(300)
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def _check_tour_page(shot: Image.Image, scheme: str, index: int) -> None:  # noqa: PLR0914 until BACKLOG B63 splits it
    """One tour page in `scheme`: its background is that look's, the title and description text reach 4.5:1 on it, and
    every dot (the current one and the others) reaches 3:1."""
    background = shot.getpixel(TOUR_BACKGROUND)
    assert (_luminance(background) > 0.5) == (scheme == "light"), (
        f"tour page {index} in {scheme}: background {background}"
    )
    kind = _tour_kind(index)
    title_y, desc_y = TOUR_TITLE_Y[kind], TOUR_DESC_Y[kind]
    title = shot.crop((300, title_y - 20, 980, title_y + 20)).get_flattened_data()
    best = max(_contrast(px, background) for px in title)
    assert best >= 4.5, f"tour page {index} in {scheme}: title contrast is only {best:.1f}:1"
    desc = shot.crop((300, desc_y - 12, 980, desc_y + 12)).get_flattened_data()
    best = max(_contrast(px, background) for px in desc)
    assert best >= 4.5, f"tour page {index} in {scheme}: description contrast is only {best:.1f}:1"
    fill = shot.getpixel(TOUR_NEXT_FILL)
    label = shot.crop((1196, 620, 1240, 636)).get_flattened_data()
    best = max(_contrast(px, fill) for px in label)
    assert best >= 4.5, f"tour page {index} in {scheme}: the Next label is only {best:.1f}:1 on its button"
    if index >= 2:  # a tab page: the selected tab is in its pill
        pill_x = 128 + 256 * (index - 2)  # the tab's centre: five equal columns, the first tab at x=128
        icon_fill = shot.getpixel((pill_x - 16, 712))  # inside the pill, left of the icon
        icon = shot.crop((pill_x - 15, 708, pill_x + 15, 730)).get_flattened_data()
        best = max(_contrast(px, icon_fill) for px in icon)
        assert best >= 3.0, f"tour page {index} in {scheme}: the selected tab's icon is only {best:.1f}:1"
    for dot, x in enumerate(TOUR_DOT_X):
        ratio = _contrast(shot.getpixel((x, TOUR_DOTS_Y[kind])), background)
        assert ratio >= 3.0, f"tour page {index} in {scheme}: dot {dot} contrast is only {ratio:.1f}:1"


def _text_mask(shot: Image.Image, background, box) -> list[bool]:
    return [_contrast(px, background) >= 2.0 for px in shot.crop(box).get_flattened_data()]


def test_the_tour_follows_the_device_before_a_theme_is_chosen(
    scheme_page, live_web, live_backend, api_client, tmp_path
):
    scheme, page = scheme_page
    _sign_in_to_tour(page, live_web, live_backend, api_client)
    shots = _shots_dir(scheme, tmp_path)
    for index in range(TOUR_PAGES):
        shot = _tour_shot(page)
        shot.save(shots / f"tour_{index}.png")
        _check_tour_page(shot, scheme, index)
        if index < TOUR_PAGES - 1:
            page.mouse.click(*TOUR_NEXT)
            page.wait_for_timeout(1200)


def test_a_switch_on_the_tour_repaints_the_same_page(scheme_page, live_web, live_backend, api_client, tmp_path):
    """The device switches while the tour is open: the colours change in place. The page stays the same (the title
    text is at the same place and has the same shape), so the tour is not restarted."""
    scheme, page = scheme_page
    other = "dark" if scheme == "light" else "light"
    _sign_in_to_tour(page, live_web, live_backend, api_client)
    for _ in range(2):
        page.mouse.click(*TOUR_NEXT)
        page.wait_for_timeout(1200)
    shots = _shots_dir(f"{scheme}-to-{other}", tmp_path)
    before = _tour_shot(page)
    _check_tour_page(before, scheme, 2)
    before.save(shots / "tour_2_before.png")

    page.emulate_media(color_scheme=other)
    page.wait_for_timeout(1500)
    after = _tour_shot(page)
    after.save(shots / "tour_2_after.png")
    _check_tour_page(after, other, 2)

    box = (300, TOUR_TITLE_Y["tab"] - 20, 980, TOUR_TITLE_Y["tab"] + 20)
    before_mask = _text_mask(before, before.getpixel(TOUR_BACKGROUND), box)
    after_mask = _text_mask(after, after.getpixel(TOUR_BACKGROUND), box)
    assert any(before_mask), "the title text is not on the page before the switch"
    differing = sum(a != b for a, b in zip(before_mask, after_mask, strict=True))
    assert differing <= 0.02 * len(before_mask), f"the title text moved on the switch: {differing} pixels differ"
