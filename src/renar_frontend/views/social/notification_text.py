#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 19:24:06.164150
Revised: 2026/12/14 19:24:06.164150

Notification wording in the reader's language.

The server writes a new-episode notification's title and body in English, in a fixed shape
("New episode: {show}" and "S01E02 · {name} · aired 2026-12-01"). These helpers read those
shapes back and say them through the translation table; anything else (a legal notice, which
the server already writes in the user's language, or a shape this app does not know) is shown
as it came.
"""

import re
from collections.abc import Callable

NEW_EPISODE = "new_episode"

_TITLE = re.compile(r"^New episode: (?P<show>.+)$", re.DOTALL)
_BODY = re.compile(r"^(?P<code>S\d+E\d+) · (?P<name>.*) · aired (?P<date>\d{4}-\d{2}-\d{2})$", re.DOTALL)
_UNNAMED = re.compile(r"^Episode (?P<n>\d+)$")


def notification_title(n: dict, translate: Callable[[str], str]) -> str:
    """The notification's title, translated when it is a new-episode one."""
    match = _TITLE.match(n["title"]) if n.get("kind") == NEW_EPISODE else None
    return translate("New episode: {show}").format(show=match["show"]) if match else n["title"]


def notification_body(n: dict, translate: Callable[[str], str]) -> str:
    """The notification's body, translated when it is a new-episode one."""
    match = _BODY.match(n["body"]) if n.get("kind") == NEW_EPISODE else None
    if not match:
        return n["body"]
    unnamed = _UNNAMED.match(match["name"])
    name = translate("Episode {n}").format(n=unnamed["n"]) if unnamed else match["name"]
    return translate("{code} · {name} · aired {date}").format(code=match["code"], name=name, date=match["date"])
