#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 05:06:57.360162
Revised: 2026/12/23 17:49:53.706534

The authenticator at sign-in, in the real web app against a live backend, in both
looks of the signed-out screens: an account with an authenticator gets the code
screen after its password, a wrong code shows the server's reason in the error
colour and keeps the screen, the right one signs in; an admin without one gets the
set-up screen with its QR code (black on white in both looks), confirms a code,
sees the recovery codes and signs in after "I saved them". Read by pixels (the
canvas has no DOM text) at the 1280x800 viewport conftest uses; the code screen
keeps reviewed baselines (login_code_{dark,light} in visual_baselines/).
"""

import io
import os
import uuid
from pathlib import Path

import httpx
import pytest
from PIL import Image

from api_client import ApiClient
from branding.themes import DEFAULT_THEME, SIGNED_OUT_LIGHT_THEME, THEMES

from .conftest import TEST_PASSWORD, register_and_login
from .visual_baseline import compare_to_baseline, settled_png
from .visual_support import open_route, premium_account, use_light_theme

pytestmark = pytest.mark.ui

THEME_OF = {"light": SIGNED_OUT_LIGHT_THEME, "dark": DEFAULT_THEME}
LOGIN_USERNAME, LOGIN_PASSWORD, LOGIN_BUTTON = (639, 423), (639, 481), (639, 559)
SETUP_CODE = (639, 618)  # the set-up screen's code field, under the QR code and the key
SAVED_THEM = (639, 694)  # the recovery codes' "I saved them" button
TURN_ON = (639, 165)  # Profile › Security's "Turn on"
SECURITY_CODE = (639, 457)  # its set-up's code field
SECURITY_SAVED = (639, 557)  # its recovery codes' "I saved them"
_SHOTS = os.environ.get("RENAR_E2E_SHOTS")  # a folder to keep the screenshots in, when set


def _rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))


def _shot(page, name: str) -> Image.Image:
    shot = Image.open(io.BytesIO(settled_png(page, seconds=4))).convert("RGB")
    if _SHOTS:
        shot.save(Path(_SHOTS) / f"{name}.png")
    return shot


def _count(shot: Image.Image, want: tuple[int, int, int], tolerance: int = 48) -> int:
    raw = shot.tobytes()  # RGB: three bytes a pixel; small anti-aliased text only has its cores near the exact colour
    return sum(
        all(abs(a - b) <= tolerance for a, b in zip(px, want, strict=True))
        for px in zip(raw[0::3], raw[1::3], raw[2::3], strict=True)
    )


def _black_modules(shot: Image.Image) -> int:
    """Pure black pixels: only the QR code has them on either signed-out look."""
    return _count(shot, (0, 0, 0), tolerance=0)


@pytest.fixture(params=sorted(THEME_OF))
def scheme_page(request, browser):
    context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme=request.param)
    page = context.new_page()
    yield request.param, page
    context.close()


def _fill(page, at, text):
    page.mouse.click(*at)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)


def _sign_in_with_password(page, live_web, username):
    page.goto(live_web)
    page.wait_for_selector("flt-glass-pane", state="attached", timeout=20000)
    page.wait_for_function("document.title === 'Renar'", timeout=20000)
    page.wait_for_timeout(1500)
    _fill(page, LOGIN_USERNAME, username)
    _fill(page, LOGIN_PASSWORD, TEST_PASSWORD)
    page.mouse.click(*LOGIN_BUTTON)
    page.wait_for_timeout(2500)


def _itest(live_backend, path, method="post"):
    body = httpx.request(method.upper(), f"{live_backend}/_itest/{path}", timeout=10).json()
    assert body.get("ok"), f"_itest/{path}: {body}"
    return body


def _current_code(live_backend, username):
    _itest(live_backend, f"reset_authenticator_step/{username}")
    return _itest(live_backend, f"authenticator_code/{username}", method="get")["code"]


def _type_and_send(page, text):
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.type(text)
    page.keyboard.press("Enter")
    page.wait_for_timeout(2500)


def test_the_code_screen_refuses_a_wrong_code_then_signs_in(scheme_page, live_web, live_backend, api_client):
    scheme, page = scheme_page
    error = _rgb(THEMES[THEME_OF[scheme]]["theme"].color_scheme.error)
    username = register_and_login(api_client, live_backend, f"Otp_{uuid.uuid4().hex[:8]}")
    _itest(live_backend, f"seed_authenticator/{username}")

    _sign_in_with_password(page, live_web, username)
    code_screen = _shot(page, f"{scheme}-code")
    assert _count(code_screen, error) < 5, f"{scheme}: an error shows before any code was typed"

    _type_and_send(page, "000000")  # the code field has the focus
    refused = _shot(page, f"{scheme}-code-wrong")
    assert _count(refused, error) > 20, f"{scheme}: no red reason for a wrong code"

    _type_and_send(page, _current_code(live_backend, username))
    signed_in = _shot(page, f"{scheme}-code-signed-in")
    assert _count(signed_in, error) < 5, f"{scheme}: the right code was refused"
    assert signed_in.tobytes() != code_screen.tobytes(), f"{scheme}: still on the code screen"


def test_an_admin_without_one_sets_it_up_then_signs_in(scheme_page, live_web, live_backend, api_client):
    scheme, page = scheme_page
    username = register_and_login(api_client, live_backend, f"Adm_{uuid.uuid4().hex[:8]}")
    _itest(live_backend, f"grant_role/{username}?role=admin")

    _sign_in_with_password(page, live_web, username)
    setup = _shot(page, f"{scheme}-setup")
    assert _black_modules(setup) > 2000, f"{scheme}: no black-on-white QR code on the set-up screen"

    page.mouse.click(*SETUP_CODE)
    _type_and_send(page, _current_code(live_backend, username))
    codes = _shot(page, f"{scheme}-setup-codes")
    assert _black_modules(codes) < 100, f"{scheme}: still on the QR step after a right code"

    page.mouse.click(*SAVED_THEM)
    page.wait_for_timeout(2500)
    signed_in = _shot(page, f"{scheme}-setup-signed-in")
    assert signed_in.getpixel(SAVED_THEM) != codes.getpixel(SAVED_THEM), f"{scheme}: 'I saved them' did not sign in"
    assert _itest(live_backend, f"authenticator_code/{username}", method="get")["code"]  # it is on now


@pytest.fixture(scope="module")
def fixed_code_account(live_backend):
    """One account with an authenticator for the baselines (the schema lives for the whole run)."""
    client = ApiClient(base_url=live_backend)
    try:
        username = register_and_login(client, live_backend, "Visual_Otp")
    finally:
        client.logout()
    _itest(live_backend, f"seed_authenticator/{username}")
    return username


@pytest.mark.visual
def test_the_code_screen_matches_its_baseline(scheme_page, live_web, fixed_code_account):
    scheme, page = scheme_page
    _sign_in_with_password(page, live_web, fixed_code_account)
    page.mouse.click(1000, 700)  # off the field, so no blinking caret
    compare_to_baseline(f"login_code_{scheme}", settled_png(page))


def _go_to_security(page) -> None:
    page.evaluate(
        "path => { history.pushState(null, '', path); dispatchEvent(new PopStateEvent('popstate')); }", "/security"
    )
    page.wait_for_timeout(2500)


def _open_security(page, live_web, username, *, light: bool = False):
    """Signs in and opens Security. The light look is picked in Profile's Theme dialog first (Security has no bottom
    navigation to get back there from), then Security is opened by its route."""
    _sign_in_with_password(page, live_web, username)
    page.mouse.click(52, 628)  # skip the welcome tour
    page.wait_for_timeout(1500)
    if light:
        use_light_theme(page)
        open_route(page, live_web, "/security")
    else:
        _go_to_security(page)


@pytest.mark.visual
def test_security_turns_on_in_place_and_matches_its_baselines(scheme_page, live_web, live_backend, api_client):
    scheme, page = scheme_page
    username = register_and_login(api_client, live_backend, f"Sec_{uuid.uuid4().hex[:8]}")
    if scheme == "light":
        premium_account(live_backend, username)  # the light look of a signed-in screen is its premium theme
    _open_security(page, live_web, username, light=scheme == "light")
    page.mouse.click(1000, 700)  # off any control, so nothing is hovered
    compare_to_baseline(f"security_off_{scheme}", settled_png(page))

    page.mouse.click(*TURN_ON)
    page.wait_for_timeout(1500)
    asked = _shot(page, f"{scheme}-security-password")
    assert _black_modules(asked) < 100, f"{scheme}: the QR code shows before the password"
    _type_and_send(page, TEST_PASSWORD)  # the password field has the focus
    setup = _shot(page, f"{scheme}-security-setup")
    assert _black_modules(setup) > 2000, f"{scheme}: no black-on-white QR code in Security"

    page.mouse.click(*SECURITY_CODE)
    _type_and_send(page, _current_code(live_backend, username))
    codes = _shot(page, f"{scheme}-security-codes")
    assert _black_modules(codes) < 100, f"{scheme}: still on the QR step after a right code"

    page.mouse.click(*SECURITY_SAVED)
    page.wait_for_timeout(2500)
    page.mouse.click(1000, 700)
    compare_to_baseline(f"security_on_{scheme}", settled_png(page))  # on, 10 recovery codes left
