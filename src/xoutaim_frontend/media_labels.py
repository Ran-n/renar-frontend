#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.671344
Revised: 2026/07/10 18:19:21.772467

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

# valid forward transitions out of each status. "completed" and "dropped" are
# terminal — nothing transitions out of them.
STATUS_TRANSITIONS = {
    "want_to_watch": ["watching", "dropped"],
    "watching": ["paused", "completed", "dropped"],
    "paused": ["completed", "dropped"],
}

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


# TMDB production status -> the English source string we localize. Unknown
# values fall through untranslated rather than hiding information.

SHOW_ENDED_STATUSES = ("Ended", "Canceled")

_SHOW_STATUS_LABELS = {
    "Returning Series": "Airing",
    "Ended": "Ended",
    "Canceled": "Canceled",
    "In Production": "In production",
    "Planned": "In production",
    "Pilot": "In production",
}


def show_status_label(show_status: str | None) -> str | None:
    if not show_status:
        return None
    return _SHOW_STATUS_LABELS.get(show_status, show_status)
