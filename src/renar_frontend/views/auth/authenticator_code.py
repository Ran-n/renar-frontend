#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/15 18:40:33.102556
Revised: 2026/12/15 19:00:59.453780

The one authenticator-code field every screen that asks for a code uses: the sign-in's
code screen (authenticator_views.py), Change password (profile_view.py) and Edit email
address before the first confirmation (confirm_email_view.py). A pasted code keeps no
spaces. Where a password alone may not be enough (renar-backend's
POST /auth/change-unconfirmed-email for an account with an authenticator), the field
starts hidden and shows up once the server answers that a code is needed.
"""

import logging

import flet as ft

from api_client import CODE_REQUIRED, ApiError
from i18n import tr
from views.ui import set_field_error

_log = logging.getLogger(__name__)


def code_field(label: str, **options) -> ft.TextField:
    """The code field: `label` already in the user's language; `options` are TextField's own (width, visible, ...)."""
    return ft.TextField(label=label, autofill_hints=[ft.AutofillHint.ONE_TIME_CODE], **options)


def typed_code(field: ft.TextField) -> str:
    """The code as typed, without the spaces a pasted or grouped one carries."""
    return (field.value or "").replace(" ", "")


def reveal_when_needed(page: ft.Page, field: ft.TextField, error: ft.Text, *, err: BaseException) -> bool:
    """Shows the hidden `field` when `err` says this account's authenticator code is needed too,
    with a line saying so in `error`. False (nothing done) for any other failure, and once the field
    shows: a refusal then is a wrong code, for the caller to show as such."""
    needed = isinstance(err, ApiError) and err.status_code == 401 and err.detail == CODE_REQUIRED
    if not needed or field.visible:
        return False
    _log.info("the account has an authenticator: its code is asked too")
    field.visible = True
    set_field_error(page, error, tr(page)("This account has an authenticator: enter its code too."))
    return True
