#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 10:52:54.426915
Revised: 2026/12/22 12:31:34.535385

When the last confirmation code went out, and to which address: what lets the
code screen take up a code sent elsewhere (another screen, an earlier run).
This stamp is the only record of it.
"""

import asyncio
import logging
import time
from dataclasses import dataclass

import flet as ft
import flet_secure_storage as fss

_log = logging.getLogger(__name__)

# One lock for the stored code's writes and removals: a save can't land after the removal of a sign-out. A save
# scheduled before a forget is skipped (see _generation).
_stored_lock = asyncio.Lock()

_SENT_AT_KEY = "renar.confirm_code_sent_at"
# The address (or username) the code went to: kept in the device's secure storage. The plain preferences held it under
# this same name before; that copy is removed, never read.
_EMAIL_KEY = "renar.confirm_code_email"

# Between the owners of one code: no address or username has a line break.
_OWNER_SEPARATOR = "\n"


def typed_address(email: str) -> str:
    """An e-mail address as typed, without any whitespace: no address has one, and keyboards such as SwiftKey add a
    space after every full stop ("ana. lopez@…"), which the server would refuse. Only for addresses: a username may
    hold a space ("ana lopez" and "analopez" are two accounts)."""
    return "".join(email.split())


def sign_in_name(typed: str) -> str:
    """What the "Username or email" field sends: an address loses every space, a username only its ends."""
    return typed_address(typed) if "@" in typed else typed.strip()


def normalized(email: str) -> str:
    """As the server stores it. Also compares usernames, so inner spaces stay (see typed_address)."""
    return email.strip().lower()


def stamp_code_sent(page: ft.Page, *owners: str) -> float:
    """Remember that a code was just sent, for this run and the next. `owners`:
    the address it went to, and what else finds it."""
    sent_at = time.time()
    address = _OWNER_SEPARATOR.join(map(normalized, owners))
    page._persisted_confirm_code = {"sent_at": sent_at, "email": address}

    generation = _generation(page)

    async def _save():
        async with _stored_lock:
            if _generation(page) != generation:
                _log.info("the code was forgotten after it was sent — not saving it")
                return
            try:
                prefs = ft.SharedPreferences()
                await prefs.set(_SENT_AT_KEY, sent_at)
                await prefs.remove(_EMAIL_KEY)  # an address left in plain preferences by an earlier build
                await fss.SecureStorage().set(_EMAIL_KEY, address)
            except Exception:
                # only the next app start misses it: it asks for a new code
                _log.warning("could not save when the confirmation code was sent", exc_info=True)

    page.run_task(_save)
    return sent_at


async def restore_code_sent(page: ft.Page) -> None:
    """Take up the stamp an earlier run left. Read once at startup: the code
    screen is built without being able to wait for it. A stamp that can't be read
    is logged and left out: the next start asks for a new code. The address an
    earlier build left in plain preferences is removed here, never read."""
    prefs = ft.SharedPreferences()
    await _drop_plain_address(prefs)  # first: a failed read below must not keep it
    try:
        sent_at = await prefs.get(_SENT_AT_KEY)
        email = await fss.SecureStorage().get(_EMAIL_KEY)
    except Exception:
        _log.warning("could not read the last confirmation code — starting without it", exc_info=True)
        return
    if sent_at is not None and email:
        page._persisted_confirm_code = {"sent_at": sent_at, "email": normalized(email)}


async def _drop_plain_address(prefs: ft.SharedPreferences) -> None:
    """The address an earlier build kept in plain preferences goes; a failure is logged and the start carries on."""
    try:
        await prefs.remove(_EMAIL_KEY)
    except Exception:
        _log.warning("could not remove the address an earlier build kept in plain preferences", exc_info=True)


def forget_code(page: ft.Page) -> None:
    """The last code can't be entered anymore: used, or voided by the server. The stored address goes too, whether
    or not this run holds a stamp."""
    forget_stored_code(page)


def forget_stored_code(page: ft.Page) -> None:
    """Drops the stamp here and the stored address, whether or not this run knows of a stamp (a start that could not
    read it still stored one). Sign-out uses this: no address may outlive the account it belongs to. Saves already
    scheduled are skipped (the generation moved on)."""
    page._persisted_confirm_code = None
    page._confirm_code_generation = _generation(page) + 1

    async def _remove():
        async with _stored_lock:
            try:
                prefs = ft.SharedPreferences()
                await prefs.remove(_SENT_AT_KEY)
                await prefs.remove(_EMAIL_KEY)
                await fss.SecureStorage().remove(_EMAIL_KEY)
            except Exception:
                # only the next app start sees it: its code is refused, and a new one offered
                _log.warning("could not forget the last confirmation code", exc_info=True)

    page.run_task(_remove)


def _generation(page: ft.Page) -> int:
    """Counts the forgets of this page: a save scheduled before one is skipped."""
    return getattr(page, "_confirm_code_generation", 0)


def code_sent_at(page: ft.Page, *owners: str) -> float | None:
    """When the last code went out, if one of `owners` finds it."""
    stamp = getattr(page, "_persisted_confirm_code", None)
    if not stamp:
        return None
    stamped = stamp["email"].split(_OWNER_SEPARATOR)
    return stamp["sent_at"] if any(normalized(owner) in stamped for owner in owners) else None


@dataclass
class CodeTarget:
    """Who gets the confirmation codes of one account. An address change asks
    the current address first and the new one, its second step, only once that
    was authorized. `email` and `pending_email` are empty while not known, and
    `username` is what was typed to log in: an address, perhaps."""

    username: str
    email: str
    pending_email: str
    second_step: bool = False

    def corrected(self, email: str) -> None:
        """The address was replaced: the old one no longer logs in either."""
        if normalized(self.username) == normalized(self.email):
            self.username = email
        self.email = email

    def take_up(self, page: ft.Page) -> float | None:
        """When the last code went out, if to this account; its step is taken up."""
        sent_at = code_sent_at(page, *([self.pending_email] if self.pending_email else self._second_step_marks()))
        self.second_step = sent_at is not None
        return sent_at if self.second_step else code_sent_at(page, self.email or self.username)

    def stamp(self, page: ft.Page) -> float:
        """A code was just sent."""
        if not self.second_step:
            return stamp_code_sent(page, self.email or self.username)
        return stamp_code_sent(page, *filter(None, [self.pending_email]), *self._second_step_marks())

    def address(self) -> str:
        return self.pending_email if self.second_step else self.email

    def _second_step_marks(self) -> list[str]:
        """What finds a second step's code where its address isn't known: a
        blocked login, or a server that doesn't answer it. Not an address."""
        return [f"{name} second step" for name in (self.username, self.email) if name]
