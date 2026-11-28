#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 10:52:54.426915
Revised: 2026/11/25 15:34:13.275940

When the last confirmation code went out, and to which address: what lets the
code screen take up a code sent elsewhere (another screen, an earlier run).
This stamp is the only record of it.
"""

import logging
import time
from dataclasses import dataclass

import flet as ft

_log = logging.getLogger(__name__)

_SENT_AT_KEY = "renar.confirm_code_sent_at"
_EMAIL_KEY = "renar.confirm_code_email"

# Between the owners of one code: no address or username has a line break.
_OWNER_SEPARATOR = "\n"


def normalized(email: str) -> str:
    """As the server stores it."""
    return email.strip().lower()


def stamp_code_sent(page: ft.Page, *owners: str) -> float:
    """Remember that a code was just sent, for this run and the next. `owners`:
    the address it went to, and what else finds it."""
    sent_at = time.time()
    address = _OWNER_SEPARATOR.join(map(normalized, owners))
    page._persisted_confirm_code = {"sent_at": sent_at, "email": address}

    async def _save():
        try:
            prefs = ft.SharedPreferences()
            await prefs.set(_SENT_AT_KEY, sent_at)
            await prefs.set(_EMAIL_KEY, address)
        except Exception:
            # only the next app start misses it: it asks for a new code
            _log.warning("could not save when the confirmation code was sent", exc_info=True)

    page.run_task(_save)
    return sent_at


async def restore_code_sent(page: ft.Page) -> None:
    """Take up the stamp an earlier run left. Read once at startup: the code
    screen is built without being able to wait for it."""
    prefs = ft.SharedPreferences()
    sent_at = await prefs.get(_SENT_AT_KEY)
    email = await prefs.get(_EMAIL_KEY)
    if sent_at is not None and email:
        page._persisted_confirm_code = {"sent_at": sent_at, "email": normalized(email)}


def forget_code(page: ft.Page) -> None:
    """The last code can't be entered anymore: used, or voided by the server."""
    if getattr(page, "_persisted_confirm_code", None) is None:
        return
    page._persisted_confirm_code = None

    async def _remove():
        try:
            prefs = ft.SharedPreferences()
            await prefs.remove(_SENT_AT_KEY)
            await prefs.remove(_EMAIL_KEY)
        except Exception:
            # only the next app start sees it: its code is refused, and a new one offered
            _log.warning("could not forget the last confirmation code", exc_info=True)

    page.run_task(_remove)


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
