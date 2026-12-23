#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.671344
Revised: 2026/12/23 13:12:12.325093

Status wording. Labels are type-neutral ("Planned", "In progress") so the
same word works for films and shows alike.
"""

import logging
from datetime import UTC, date, datetime, timedelta, timezone

import flet as ft

from book_labels import BOOK, book_status_label, book_status_verb

_log = logging.getLogger(__name__)

_LABELS = {
    "want_to_watch": "Planned",
    "watching": "In progress",
    "paused": "Paused",
    "completed": "Finished",
    "dropped": "Dropped",
}

STATUS_VALUES = list(_LABELS)

# English month abbreviations, each a translation key (i18n/translations.py)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def format_date(day: date, _) -> str:
    """ "05 Jan 2010", with the month in the UI language. The order of the
    day, month and year is a translatable template ("{day} {month} {year}"),
    so a language can put them in its own order. Not strftime("%b"): that
    follows the process locale, which is never the language the user
    picked in the app, so every language used to get English months."""
    return _("{day} {month} {year}").format(day=f"{day.day:02d}", month=_(_MONTHS[day.month - 1]), year=day.year)


def _local_moment(iso_ts: str, utc_offset_minutes: int | None = None) -> datetime:
    """The server's timestamps are UTC; people read their own clock: the one
    the moment was recorded on (`utc_offset_minutes`) when it is known, else
    this device's. Some platforms' clocks have no years before 1970 or after
    3000 (premium granted for good ends in 9999): those stay in UTC."""
    moment = datetime.fromisoformat(iso_ts)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    if utc_offset_minutes is not None:
        return moment.astimezone(timezone(timedelta(minutes=utc_offset_minutes)))
    try:
        return moment.astimezone()
    except (OSError, OverflowError):
        _log.debug("%s is outside the local clock, shown in UTC", iso_ts)
        return moment


def format_moment_day(iso_ts: str, _, utc_offset_minutes: int | None = None) -> str:
    """ "05 Jan 2010" for a server timestamp, the day it was locally."""
    return format_date(_local_moment(iso_ts, utc_offset_minutes).date(), _)


# Premium granted for life ends here (renar-backend's PREMIUM_FOREVER).
_FOREVER_YEAR = 9999


def premium_end_label(iso_ts: str, _) -> str:
    """Until when premium lasts: a day, or that it never ends."""
    if datetime.fromisoformat(iso_ts).year >= _FOREVER_YEAR:
        return _("Yours for life")
    return _("Active until {date}").format(date=format_moment_day(iso_ts, _))


def format_moment(iso_ts: str, _, utc_offset_minutes: int | None = None) -> str:
    """ "05 Jan 2010 14:30" for a server timestamp, on the clock it was
    recorded on (`utc_offset_minutes`, minutes east of UTC) when it is
    known, else in this device's local time."""
    moment = _local_moment(iso_ts, utc_offset_minutes)
    return f"{format_date(moment.date(), _)} {moment:%H:%M}"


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
    "book": ft.Icons.MENU_BOOK,
}


def status_label(status: str, media_type: str | None = None) -> str:
    if media_type == BOOK:
        return book_status_label(status)
    return _LABELS.get(status, status)


def show_is_airing(media_type: str | None, show_status: str | None) -> bool:
    """A tv_show whose catalog production status is known and not ended. Such a
    show is never "Finished": the backend keeps an up-to-date one under
    "watching" (catalog/progress.py there), so "completed" isn't offered for
    it. An unknown show_status counts as not airing (conservative: the
    option stays available)."""
    return media_type == "tv_show" and bool(show_status) and show_status not in SHOW_ENDED_STATUSES


def allowed_statuses(media_type: str | None, show_status: str | None, values: list[str]) -> list[str]:
    """`values` minus "completed" for a still-airing show."""
    if show_is_airing(media_type, show_status):
        return [v for v in values if v != "completed"]
    return list(values)


def _status_pairs(media_type: str | None, values: list[str], show_status: str | None) -> list[tuple[str, str]]:
    return [(v, status_label(v, media_type)) for v in allowed_statuses(media_type, show_status, values)]


def status_options(media_type: str | None, show_status: str | None = None) -> list[tuple[str, str]]:
    """Every status a title of this type can take, as (value, label) pairs."""
    return _status_pairs(media_type, list(STATUS_VALUES), show_status)


def active_status_options(media_type: str | None, show_status: str | None = None) -> list[tuple[str, str]]:
    """Every status except "dropped", for a title that is not being dropped."""
    return _status_pairs(media_type, [v for v in STATUS_VALUES if v != "dropped"], show_status)


_VERBS = {
    "want_to_watch": "wants to watch",
    "watching": "is watching",
    "paused": "paused",
    "completed": "finished",
    "dropped": "dropped",
}


def status_verb(entry: dict) -> str:
    if entry.get("media_type") == BOOK:
        return book_status_verb(entry["status"])
    return _VERBS.get(entry["status"], entry["status"])


# catalog statuses that mean a show will not air new episodes
SHOW_ENDED_STATUSES = ("Ended", "Canceled")

# catalog production status -> the English source string we localize. Unknown
# values fall through untranslated rather than hiding information.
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


def show_status_fact(data: dict, _) -> tuple[str | None, bool | None]:
    """Just the ongoing/ended fact ("Airing", "Ended (2019)", ...) + whether
    it's ended — split out of `show_facts()` so a caller that already has
    its own season/episode-count fact (the season share card, which shows
    the season's own episode count rather than the show-wide total) can
    still get the same status wording/coloring without a duplicate
    season-count line. `show_facts()` is built on top of this.

    Returns `(status_text, status_ended)`, both None when there's no
    recognized show_status (a film, or an unset/unmapped value)."""
    show_status = data.get("show_status")
    status_text = show_status_label(show_status)
    if not status_text:
        return None, None
    status_ended = show_status in SHOW_ENDED_STATUSES
    translated = _(status_text)
    if status_ended and data.get("last_air_year"):
        return f"{translated} ({data['last_air_year']})", status_ended
    return translated, status_ended


def season_run_fact(episodes: list[dict], _) -> tuple[str | None, str | None, str | None]:
    """A season's own run — from its first episode's air date to its last
    one's — plus where it stands relative to today, judged by its *own*
    first/last episode dates. Not the same question as the show's overall
    `show_status`: a show can still be "Returning Series" between seasons
    while every episode of the one being shared already aired months ago,
    and a mid-run season card showing the show's full multi-year span
    (`show_years_fact`) or the show's own ongoing status was simply wrong
    for what the card is actually about.

    A season isn't "Ended"/"Finished" the way a show or a user's own
    watch-status can be — the catalog never marks a season itself as cancelled, it
    just has episodes that have or haven't aired yet — so the three
    possible states are `"unaired"` (not started), `"airing"` (some
    episodes out, some still to come) and `"aired"` (fully out), not the
    show-status "Airing"/"Ended" pairing.

    `episodes` is `api.catalog_season()`'s episode list (each carrying its own
    `air_date`, a "YYYY-MM-DD" string or None for an unannounced one).

    Returns `(date_range, status_text, kind)` — `date_range` is the single
    date when the season only has one dated episode so far, or a "first –
    last" span; each date is reformatted to "05 Jan 2010" rather than left
    as the catalog's raw "2010-01-05", since the ISO string's own internal "-"
    would otherwise sit right next to the "–" joining the two dates and
    read as one continuous run of dashes instead of two dates and a
    separator. `status_text` is the translated "Unaired"/"Airing"/"Aired"
    label; `kind` is the same value untranslated, for callers that want to
    branch on it (e.g. coloring). All three are None when no episode has a
    known air date yet (a season the catalog hasn't scheduled)."""
    dates = sorted(e["air_date"] for e in episodes if e.get("air_date"))
    if not dates:
        return None, None, None
    start, end = dates[0], dates[-1]
    display_start = format_air_date(start, _)
    display_end = format_air_date(end, _)
    date_range = display_start if start == end else f"{display_start} – {display_end}"
    today = date.today().isoformat()
    if start > today:
        kind = "unaired"
    elif end <= today:
        kind = "aired"
    else:
        kind = "airing"
    status_text = {"unaired": _("Unaired"), "airing": _("Airing"), "aired": _("Aired")}[kind]
    return date_range, status_text, kind


def episode_air_status_fact(air_date: str | None, _) -> tuple[str | None, str | None]:
    """An episode's own status is simpler than a season's — a single date,
    so just `"aired"` (has it happened yet) or `"unaired"` (not yet), never
    the season's own mid-run `"airing"` state. Returns `(status_text, kind)`,
    both None when there's no air date to judge yet."""
    if not air_date:
        return None, None
    kind = "aired" if air_date <= date.today().isoformat() else "unaired"
    status_text = _("Aired") if kind == "aired" else _("Unaired")
    return status_text, kind


def is_future_episode(air_date: str | None) -> bool:
    """True when `air_date` (a "YYYY-MM-DD" string) names a day that
    hasn't happened yet — the guard against marking an unaired episode
    watched. None/empty (unannounced, no date the catalog has committed to yet) is
    not treated as "future": there's nothing to compare against, so those
    stay ungated rather than blocked on a date that doesn't exist."""
    return bool(air_date) and air_date > date.today().isoformat()


def format_air_date(air_date: str, _) -> str:
    """ "05 Jan 2010" for a "YYYY-MM-DD" string — the same
    human-readable format used elsewhere in this module (`season_run_fact`),
    reused for the "Airs on <date>" tooltip on a disabled future-episode
    checkmark."""
    return format_date(date.fromisoformat(air_date), _)


def upcoming_fact(release_date: str | None, _) -> tuple[str | None, str | None]:
    """(label, formatted_date) — the "Upcoming" badge text and its display-
    formatted date, for a movie/series/season that hasn't been released yet
    (`release_date` a "YYYY-MM-DD" string: a film's release date, a
    show's first-air date, or a season's own premiere date). Both None when
    there's no date, or it's already past — an already-released title needs
    no badge at all, same reasoning as `is_future_episode`'s None/empty
    handling above."""
    if not release_date or release_date <= date.today().isoformat():
        return None, None
    return _("Upcoming"), format_air_date(release_date, _)


def show_years_fact(data: dict, _) -> str | None:
    """ "2013–2019" / "2013–present" / "2013" — the span of years a show
    ran, for contexts (the title share card) that want this on its own
    line rather than folded into `show_status_fact`'s wording. `data` needs
    `year` (the show's first-air year) and, once it has a recognized
    show_status, `last_air_year` to know whether to show a range or
    "present". Returns None when there's no year to anchor on at all."""
    start = data.get("year")
    if not start:
        return None
    show_status = data.get("show_status")
    if not show_status:
        return str(start)
    if show_status in SHOW_ENDED_STATUSES:
        end = data.get("last_air_year")
        return f"{start}–{end}" if end and end != start else str(start)
    return _("{start}–present").format(start=start)


def seasons_text(count: int, _) -> str:
    return _("1 season") if count == 1 else _("{seasons} seasons").format(seasons=count)


def episodes_text(count: int, _) -> str:
    return _("1 episode") if count == 1 else _("{n} episodes").format(n=count)


def season_option_text(name: str, count: int, _) -> str:
    """A season's dropdown entry: 'Name · 1 ep' for a season of one episode, else 'Name · 8 eps'."""
    if count == 1:
        return _("{name} · {n} ep").format(name=name, n=count)
    return _("{name} · {n} eps").format(name=name, n=count)


def show_facts(data: dict, _) -> tuple[list[str], bool | None]:
    """Season/episode count + ongoing/ended status (+ end year, once
    ended) — the compact "what kind of thing is this, is it still going"
    facts line shown on the title page, reused verbatim by share cards so
    the two never drift apart. `data` is any dict carrying
    total_seasons/total_episodes/show_status/last_air_year (a catalog details
    blob or a LibraryEntryOut) — fields it doesn't have are treated as
    unknown rather than raising.

    Returns `(facts, status_ended)`. `status_ended` is None when no status
    fact was appended at all (a film, or an unrecognized/missing
    show_status) — distinct from False (an ongoing/upcoming show), so a
    caller coloring the status line (e.g. a share card) never mistakes the
    season/episode fact for the status fact just because it happens to be
    last when there's no status to show."""
    facts = []
    if data.get("total_seasons"):
        counts = [seasons_text(data["total_seasons"], _)]
        # total_episodes is independently nullable (the backend's catalog store) — the catalog
        # occasionally has a season count without an episode count yet.
        if data.get("total_episodes"):
            counts.append(episodes_text(data["total_episodes"], _))
        facts.append(" · ".join(counts))
    status_text, status_ended = show_status_fact(data, _)
    if status_text:
        facts.append(status_text)
    return facts, status_ended
