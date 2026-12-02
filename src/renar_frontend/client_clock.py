#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:00:23.044589
Revised: 2026/12/01 10:32:40.451009

The device's clock, as the server needs it: the offset from UTC in minutes
east (renar-backend item 59). Sent with every request as `X-UTC-Offset` and
with the stats as `utc_offset`, so a watch is counted on the day it was made
locally, not on its UTC day.

Read anew each time it is needed, never kept: daylight saving changes it.
Also reads back the day a date picker answered, which comes in as a UTC instant.
"""

import logging
from datetime import date, datetime, time

_log = logging.getLogger(__name__)

UTC_OFFSET_HEADER = "X-UTC-Offset"
# The widest offsets in use (UTC-12:00 to UTC+14:00) fit in this; the server refuses anything beyond it.
MAX_UTC_OFFSET_MINUTES = 840


def local_utc_offset_minutes(day: date | None = None) -> int | None:
    """This device's offset from UTC, in minutes east, at the local midnight
    that opens `day` (now, when no day is given). Per day, not just "now":
    the offset changes with daylight saving. None when the platform can't
    tell (logged at WARNING): the server then counts in UTC days."""
    moment = datetime.now() if day is None else datetime.combine(day, time.min)
    try:
        offset = moment.astimezone().utcoffset()
    except (OSError, OverflowError, ValueError) as exc:
        _log.warning("could not read this device's offset from UTC: %s", exc)
        return None
    if offset is None:
        _log.warning("this device's clock has no offset from UTC")
        return None
    return round(offset.total_seconds() / 60)


def picked_day(value: date | datetime) -> date:
    """The calendar day a Flet DatePicker answered. The client sends the local
    midnight of the day picked as a UTC instant (Flet's wire format), so on a
    clock east of UTC its `.date()` is the day before: read it back on this
    device's clock instead. A plain date passes through."""
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is None:
        return value.date()
    try:
        return value.astimezone().date()
    except (OSError, OverflowError, ValueError) as exc:
        _log.warning("could not read a picked day on this device's clock, using its UTC day: %s", exc)
        return value.date()
