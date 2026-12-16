#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:41:52.784888
Revised: 2026/12/10 02:41:52.784888

The sign-in step that comes after a right password for an account with an
authenticator (renar-backend's `code_required`) or for an admin who has none yet
(`authenticator_required`): the server's short-lived challenge, kept in the page's
session store while the code or set-up screen is open, and the route of that screen.
Never written to disk: a challenge only opens that one next step, for ten minutes.
"""

import flet as ft

from api_client import AUTHENTICATOR_REQUIRED, LoginChallenge

CODE_ROUTE = "/login/code"
SETUP_ROUTE = "/login/authenticator"
_KEY = "login_challenge"


def remember(page: ft.Page, challenge: LoginChallenge) -> str:
    """Keep the challenge for the next screen; returns that screen's route."""
    page.session.store.set(_KEY, challenge.challenge)
    return SETUP_ROUTE if challenge.detail == AUTHENTICATOR_REQUIRED else CODE_ROUTE


def current(page: ft.Page) -> str | None:
    return page.session.store.get(_KEY)


def forget(page: ft.Page) -> None:
    page.session.store.set(_KEY, None)
