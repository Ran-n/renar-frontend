#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 14:05:21.337235
Revised: 2026/12/14 17:52:58.785858

The signed-in account as last answered by the server: the one place the
confirm-email reminder, Edit profile and the code screen take its address
from. Whatever reads or saves the account goes through here, so none of them
keeps an older copy.

The server keeps the current address until a change is confirmed, and answers
`pending_email` meanwhile. A server without that field only answers the old
address: the change asked for is then remembered here.
"""

import logging
import threading

import flet as ft

from api_client import ApiClient, log_api_failure
from views.auth.confirm_code import CodeTarget, forget_code, forget_stored_code, normalized
from views.auth.saved_account import forget_saved_account, keep_for_offline

_log = logging.getLogger(__name__)

# Over which answer is the newest: they come from several threads.
_order = threading.RLock()


def current_account(page: ft.Page) -> dict:
    """Empty while nobody is signed in."""
    return getattr(page, "_account", None) or {}


def awaits_confirmation(page: ft.Page) -> bool:
    return not current_account(page).get("email_confirmed", True)


def refresh_account(page: ft.Page, api: ApiClient) -> dict:
    """Ask the server who is signed in, and remember it unless something newer
    is: a save, a sign-in or sign-out, or the answer to a later question. The
    newest answer is also kept on the device for a start the server can't answer
    (see saved_account.read_saved_account)."""
    with _order:
        number = page._account_asked = getattr(page, "_account_asked", 0) + 1
    token = api.token
    user = api.me()
    with _order:
        if number > getattr(page, "_account_known", 0):
            page._account_known = number
            page._account_token = token  # the sign-in these answers belong to: saves keep their answers under it
            account = _with_pending_change(page, user)
            _remember(page, account)
            keep_for_offline(page, token, account)
    return user


def outdate_answers(page: ft.Page) -> None:
    """The account was just changed, or another one signed in: the answer to
    anything asked before this is older."""
    with _order:
        page._account_known = page._account_asked = getattr(page, "_account_asked", 0) + 1


def remember_saved(page: ft.Page, user: dict, email: str | None = None) -> dict:
    """The account as a save answered it. `email`: the address it asked for."""
    with _order:
        outdate_answers(page)
        account = _with_pending_change(page, user, email)
        if not account.get("email_confirmed", True) and account.get("grace_days_remaining") is None:
            # a save doesn't answer the days left: they are still the last ones known
            account = {**account, "grace_days_remaining": current_account(page).get("grace_days_remaining")}
        _remember(page, account)
        _keep_current(page)
        return account


def learn_days_left(page: ft.Page, api: ApiClient) -> None:
    """After a save, whose answer lacks them: a server that doesn't answer
    `pending_email` counts days for a confirmed account too, once it changes
    its address. Waits for the server: not on the UI thread."""
    if not current_account(page).get("pending_email_is_local"):
        return
    try:
        refresh_account(page, api)
    except Exception:
        # the save itself went through: the next refresh learns them
        log_api_failure(_log, "could not learn the days left to confirm")


def correct_address(page: ft.Page, email: str) -> None:
    """The address of an account never confirmed was replaced by another."""
    with _order:
        outdate_answers(page)
        page._account = {**current_account(page), "email": email}
        _keep_current(page)


def forget_account(page: ft.Page) -> None:
    """Signed out: nothing of this account may reach the next one."""
    with _order:
        outdate_answers(page)
        page._account = None
        page._account_token = None
    forget_stored_account(page)
    forget_stored_code(page)
    page._email_confirm_dismissed = False
    page._auth_draft = {}


def forget_stored_account(page: ft.Page) -> None:
    """The kept account answer is removed: signed out, refused (401) or deleted. The next start has none."""
    forget_saved_account(page)


def adopt_saved_account(page: ft.Page, user: dict, token: str) -> None:
    """A start the server couldn't answer runs on the kept answer, read for `token`'s sign-in. Nothing is written
    back now; a save that goes through later in this run keeps its answer under that sign-in."""
    with _order:
        page._account = user
        page._account_token = token


def open_confirm_email(page: ft.Page, reason: str = "login_reminder") -> None:
    """Open the code screen on the account as it is now."""
    account = current_account(page)
    pending = account.get("pending_email")
    page._auth_draft = {
        "username": account.get("username", ""),
        "email": account.get("email", ""),
        "confirm_reason": "login_reminder" if pending else reason,
        "grace_days_remaining": account.get("grace_days_remaining"),
        "pending_email": pending,
    }
    page.navigate("/confirm-email")


def _remember(page: ft.Page, account: dict) -> None:
    before = current_account(page)
    if before.get("id") != account.get("id"):
        before = {}  # another one's
    if not account.get("pending_email") and (before.get("pending_email") or _second_step_over(page, account)):
        # confirmed or cancelled, here or elsewhere: its codes are gone with it
        forget_code(page)
    if before.get("email_confirmed", True):
        # dismissing an earlier reminder doesn't hide a new one
        page._email_confirm_dismissed = False
    page._account = account


def _second_step_over(page: ft.Page, account: dict) -> bool:
    """A change's second step was under way, and the server answers no change. One
    that keeps a change to itself says so too: the account is confirmed again."""
    if "pending_email" not in account and not account.get("email_confirmed"):
        return False
    target = CodeTarget(account.get("username", ""), account.get("email", ""), "")
    target.take_up(page)
    return target.second_step


def _with_pending_change(page: ft.Page, user: dict, submitted: str | None = None) -> dict:
    """`user` as the server answered it, plus the change it keeps to itself if
    it has no `pending_email` to answer. `submitted`: the address just saved."""
    if "pending_email" in user:
        page._pending_email_change = None
        return user
    if submitted:
        page._pending_email_change = {"user_id": user.get("id"), "email": normalized(submitted)}
    change = getattr(page, "_pending_email_change", None)
    if change is None or change["user_id"] != user.get("id"):
        return user
    confirmed = user.get("email_confirmed") is True and not submitted
    if confirmed or change["email"] == user.get("email"):
        page._pending_email_change = None
        return user
    return {**user, "pending_email": change["email"], "pending_email_is_local": True}


def _keep_current(page: ft.Page) -> None:
    """Keeps the account as it is now, under the sign-in the last refresh (or sign-in) answered for. Nothing is kept
    when no account is signed in, or when no refresh has named a sign-in since the app started."""
    account = current_account(page)
    if account.get("id") is not None:
        keep_for_offline(page, getattr(page, "_account_token", None), account)
