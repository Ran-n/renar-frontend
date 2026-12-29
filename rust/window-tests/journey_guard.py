#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:22.643337
Revised: 2026/12/29 10:17:28.216563

What guards an account: its password, the authenticator from turning it on to turning it off, and deleting the account
or thinking better of it.
"""

from window_backend import PASSWORD, Account, Backend
from window_reader import Reader
from window_stage import Stage

_NEW = "made-up-pass-78"


def _password(reader: Reader, backend: Backend, name: str) -> Account:
    reader.tab("Profile")
    reader.press("Change password")
    reader.type("Current password", PASSWORD)
    reader.type("New password (min 8 chars)", _NEW)
    reader.wrote("POST", "/auth/change_password", lambda: reader.press("Save"))
    return backend.sign_in(name, _NEW)


def _keep_codes(reader: Reader) -> None:
    reader.sees("Recovery codes")
    reader.press("Copy")
    reader.press("I saved them")


def _turn_on(reader: Reader, backend: Backend, account: Account) -> None:
    reader.press("Security")
    reader.sees_screen("Security")
    reader.press("Turn on")
    reader.type("Current password", _NEW)
    reader.wrote("POST", "/auth/authenticator/begin", lambda: reader.press("Next"))
    reader.type("Code", backend.authenticator_code(account.name))
    reader.press("Turn on")
    _keep_codes(reader)
    reader.holds(account.is_signed_out, "the end of the sessions on other devices")
    account.sign_in(_NEW)
    reader.holds(lambda: account.ask("/auth/authenticator")["enabled"], "an authenticator")
    reader.press("New recovery codes")
    reader.type("Code", backend.authenticator_code(account.name))
    reader.wrote("POST", "/auth/authenticator/recovery-codes", lambda: reader.press("Confirm"))
    _keep_codes(reader)


def _sign_in_with_a_code(reader: Reader, backend: Backend, account: Account) -> None:
    reader.tab("Profile")
    reader.press("Sign out")
    reader.type("Username or email", account.name)
    reader.type("Password", _NEW)
    reader.press("Log in")
    reader.sees_screen("Authenticator")
    reader.type("Code", backend.authenticator_code(account.name))
    reader.wrote("POST", "/auth/login/code", lambda: reader.press("Sign in"))
    reader.sees_screen("Home")


def _change_email(reader: Reader, backend: Backend, account: Account) -> None:
    reader.tab("Profile")
    reader.press("Edit profile")
    reader.type("Email", "guard_moved@example.org")
    reader.press("Save changes")
    reader.type("Current password", _NEW)
    reader.press("Send code")
    reader.sees("Enter the code")
    reader.type("Authenticator code", backend.authenticator_code(account.name))
    code = backend.code_of(lambda: reader.press("Send code"))
    reader.sees_screen("ConfirmEmail")
    reader.type("6-digit code", code)
    reader.press("Confirm")
    reader.holds(lambda: account.me["email"] == "guard_moved@example.org", "the new address")
    reader.sees_screen("EditProfile")
    reader.back()


def _turn_off(reader: Reader, backend: Backend, account: Account) -> None:
    reader.tab("Profile")
    reader.press("Security")
    reader.press("Turn off")
    reader.type("Code", backend.authenticator_code(account.name))
    reader.wrote("POST", "/auth/authenticator/disable", lambda: reader.press("Confirm"))
    reader.holds(lambda: not account.ask("/auth/authenticator")["enabled"], "no authenticator")


def _delete_and_come_back(reader: Reader, account: Account) -> None:
    reader.tab("Profile")
    reader.press("Edit profile")
    reader.press("Delete account…")
    reader.type(f'Type "{account.name}" to confirm', account.name)
    reader.wrote("DELETE", "/auth/me", lambda: reader.press("Delete forever"))
    reader.holds(lambda: account.me["deletion_requested_at"], "the account's end")
    reader.sees_screen("Profile")
    reader.wrote("POST", "/auth/me/cancel-deletion", lambda: reader.press("Cancel"))
    reader.holds(lambda: not account.me["deletion_requested_at"], "the account staying")


def _made_to_have_one(reader: Reader, backend: Backend) -> None:
    """Who helps to run Renar can't sign in without an authenticator, and sets it up on the way."""
    backend.sign_up("guard_helper")
    backend.hook("/_itest/grant_role/guard_helper", role="moderator")
    reader.tab("Profile")
    reader.press("Sign out")
    reader.type("Username or email", "guard_helper")
    reader.type("Password", PASSWORD)
    reader.press("Log in")
    reader.sees_field("Code")
    reader.type("Code", backend.authenticator_code("guard_helper"))
    reader.wrote("POST", "/auth/authenticator/confirm", lambda: reader.press("Turn on"))
    _keep_codes(reader)
    reader.sees_screen("Home")


def play(stage: Stage) -> None:
    reader, backend = stage.reader, stage.backend
    stage.enter("guard_reader")
    account = _password(reader, backend, "guard_reader")
    _turn_on(reader, backend, account)
    _sign_in_with_a_code(reader, backend, account)
    _change_email(reader, backend, account)
    _turn_off(reader, backend, account)
    _delete_and_come_back(reader, account)
    _made_to_have_one(reader, backend)
