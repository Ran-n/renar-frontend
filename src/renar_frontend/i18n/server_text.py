#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:20:14.095680
Revised: 2026/12/13 23:21:36.496451

The words a user is shown for a server's error detail, in their language.

`server_text` reads the lists in i18n/server_details.py: a detail the tables translate is shown as is, a technical one
in its plainer alias, one with a value in it through its pattern. Anything else returns None: the caller shows its
generic line, so English server text never reaches a screen in another language. Logging the failure stays with the
caller (views/ui.py api_error_message).
"""

from collections.abc import Callable

from i18n.server_details import SERVER_DETAIL_ALIASES, SERVER_DETAIL_PATTERNS
from i18n.translations import TRANSLATIONS

_KNOWN = TRANSLATIONS["en"]


def server_text(detail: str, _: Callable[[str], str]) -> str | None:
    """`detail` in the language of `_`, or None when the app has no words for it."""
    if detail in _KNOWN:
        return _(detail)
    alias = SERVER_DETAIL_ALIASES.get(detail)
    if alias is not None:
        return _(alias)
    for pattern, key in SERVER_DETAIL_PATTERNS:
        match = pattern.fullmatch(detail)
        if match is not None:
            return _(key).format(**match.groupdict())
    field, sep, message = detail.partition(": ")
    if sep and field.isidentifier() and message in _KNOWN:
        # a refused form field whose message the app knows on its own (a username rule, say)
        return _(message)
    return None
