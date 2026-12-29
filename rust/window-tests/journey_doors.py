#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:21.891371
Revised: 2026/12/29 09:26:05.038674

Coming in: a wrong password, signing up with the check for people, the tour, the ways to confirm or correct an address,
and signing out.
"""

import json

from window_backend import PASSWORD, Backend
from window_proxy import Canned, Proxy
from window_reader import Reader
from window_stage import Stage


def _wrong_password(reader: Reader, backend: Backend) -> None:
    backend.sign_up("door_other")
    reader.type("Username or email", "door_other")
    reader.type("Password", "not-the-password")
    reader.press("Log in")
    reader.page.locator(".problem:not(:empty):visible").wait_for()
    reader.check()


def _check_for_people(proxy: Proxy) -> None:
    """The check is another company's page, so the test server has it switched off: the proxy plays it."""
    rules = {
        "registration_open": True,
        "invite_only": False,
        "turnstile_site_key": "made-up",
        "email_confirmation_enabled": True,
    }
    proxy.canned |= {
        "GET /auth/registration-status": Canned(json.dumps(rules).encode()),
        "POST /auth/turnstile-session": Canned(b'{"session_id": "made-up"}'),
        "GET /auth/turnstile-token/made-up": Canned(b'{"token": "made-up"}'),
        "GET /auth/turnstile-widget/made-up": Canned(b"<!DOCTYPE html><p>You are a person</p>", "text/html"),
    }


def _sign_up(stage: Stage) -> None:
    reader, backend = stage.reader, stage.backend
    _check_for_people(stage.proxy)
    reader.press("No account? Register")
    reader.sees_screen("SignUp")
    reader.type("Username", "door_reader")
    reader.type("Email", "door_reader@example.org")
    reader.type("Password (min 8 chars)", PASSWORD)
    reader.sees("Verified: you're human")
    reader.press_on(reader.here.locator(".consent input"))
    code = backend.code_of(lambda: reader.press("Register"))
    reader.sees_screen("ConfirmEmail")
    reader.press("Wrong email? Edit")
    reader.type("Email", "door_reader2@example.org")
    code = backend.code_of(lambda: reader.press("Save"))
    reader.type("6-digit code", code)
    reader.wrote("POST", "/auth/confirm-email", lambda: reader.press("Confirm"))
    account = backend.sign_in("door_reader")
    reader.holds(lambda: account.me["email_confirmed"], "a confirmed address")
    assert account.me["email"] == "door_reader2@example.org"
    _tour(reader)
    reader.holds(lambda: account.me["has_seen_welcome"], "that the tour was seen")


def _tour(reader: Reader) -> None:
    reader.sees_screen("Welcome")
    while reader.is_there("Next"):
        reader.press("Next")
    reader.press("Get Started")
    reader.sees_screen("Home")


def sign_out(reader: Reader) -> None:
    reader.tab("Profile")
    reader.press("Sign out")
    reader.sees_screen("SignIn")


def _late_confirmation(stage: Stage) -> None:
    """Signed in with an address that isn't confirmed yet."""
    reader, backend = stage.reader, stage.backend
    backend.register("door_later")
    account = backend.sign_in("door_later")
    account.send("PATCH", "/auth/profile", {"has_seen_welcome": True, "language": "en"})
    reader.sign_in(account, PASSWORD)
    reader.press("Confirm your email address")
    reader.sees_screen("ConfirmEmail")
    backend.code_of(lambda: reader.press("Send code"))
    reader.press("Wrong email? Edit")
    reader.type("Email", "door_later2@example.org")
    reader.press("Save")
    reader.sees("Enter your password")
    reader.type("Current password", PASSWORD)
    code = backend.code_of(lambda: reader.press("Save"))
    reader.type("6-digit code", code)
    reader.wrote("POST", "/auth/confirm-email-session", lambda: reader.press("Confirm"))
    reader.holds(lambda: account.me["email_confirmed"], "the second account's address confirmed")
    reader.sees_screen("Home")


def _refused_until_confirmed(stage: Stage) -> None:
    """An account that waited too long can't sign in until its address is confirmed."""
    reader, backend = stage.reader, stage.backend
    backend.register("door_late")
    backend.hook("/_contract/age_account/door_late", days=8)
    reader.type("Username or email", "door_late")
    reader.type("Password", PASSWORD)
    reader.press("Log in")
    reader.sees_screen("ConfirmEmail")
    backend.code_of(lambda: reader.press("Send code"))
    reader.press("Wrong email? Edit")
    reader.type("Email", "door_late2@example.org")
    code = backend.code_of(lambda: reader.press("Save"))
    reader.type("6-digit code", code)
    reader.wrote("POST", "/auth/confirm-email", lambda: reader.press("Confirm"))
    reader.holds(lambda: backend.sign_in("door_late").me["email_confirmed"], "the third account's address confirmed")


def play(stage: Stage) -> None:
    _wrong_password(stage.reader, stage.backend)
    _sign_up(stage)
    # the same person after a new start
    stage.reader.reopen()
    stage.reader.sees_screen("Home")
    sign_out(stage.reader)
    _late_confirmation(stage)
    sign_out(stage.reader)
    _refused_until_confirmed(stage)
