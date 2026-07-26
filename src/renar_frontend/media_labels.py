#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.671344
Revised: 2026/07/22 16:09:28.111447

Status wording. Labels are type-neutral ("Planned", "In progress") so the
same word works for films and shows alike.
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
}


def status_label(media_type: str | None, status: str, show_status: str | None = None) -> str:
    # "Finished" reads as "the show is over" — true for a film, but wrong for
    # a still-airing show where the user has only caught up to what's aired
    # so far. show_status (the show's own TMDB production status) is what
    # tells the two apart; SHOW_ENDED_STATUSES is empty/unknown-safe (an
    # unset show_status falls through to the plain "Finished" label).
    if status == "completed" and media_type == "tv_show" and show_status and show_status not in SHOW_ENDED_STATUSES:
        return "Caught up"
    return _LABELS.get(status, status)


def status_options(
    media_type: str | None, include_dropped: bool = True, show_status: str | None = None
) -> list[tuple[str, str]]:
    values = [v for v in STATUS_VALUES if include_dropped or v != "dropped"]
    return [(v, status_label(media_type, v, show_status)) for v in values]


_VERBS = {
    "want_to_watch": "wants to watch",
    "watching": "is watching",
    "paused": "paused",
    "completed": "finished",
    "dropped": "dropped",
}


def status_verb(entry: dict) -> str:
    return _VERBS.get(entry["status"], entry["status"])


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
