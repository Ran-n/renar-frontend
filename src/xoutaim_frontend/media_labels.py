#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.671344
Revised: 2026/07/07 13:25:29.671344

Status wording. Labels are type-neutral ("Planned", "In progress") so the
same word works for films, shows, books and videos alike.
"""

import flet as ft

_LABELS = {
    "want_to_watch": "Planned",
    "watching": "In progress",
    "paused": "Paused",
    "completed": "Finished",
    "dropped": "Dropped",
}

STATUS_VALUES = list(_LABELS)

TYPE_ICONS = {
    "film": ft.Icons.MOVIE,
    "tv_show": ft.Icons.TV,
    "youtube": ft.Icons.PLAY_CIRCLE,
    "book": ft.Icons.MENU_BOOK,
}


def status_label(media_type: str | None, status: str) -> str:
    return _LABELS.get(status, status)


def status_options(media_type: str | None, include_dropped: bool = True) -> list[tuple[str, str]]:
    values = [v for v in STATUS_VALUES if include_dropped or v != "dropped"]
    return [(v, status_label(media_type, v)) for v in values]


# Feed sentences ("Ana is watching X") read per-type, unlike the neutral
# labels above — a book is read, not watched.

_VERBS = {
    "want_to_watch": "wants to watch",
    "watching": "is watching",
    "paused": "paused",
    "completed": "finished",
    "dropped": "dropped",
}

_BOOK_VERBS = {
    **_VERBS,
    "want_to_watch": "wants to read",
    "watching": "is reading",
}


def status_verb(entry: dict) -> str:
    verbs = _BOOK_VERBS if entry.get("media_type") == "book" else _VERBS
    return verbs.get(entry["status"], entry["status"])
