#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:21.194427
Revised: 2026/12/29 16:18:18.675483

The screens a reader looks at: statistics, the diary, badges, what comes next, the feed, the pages about the app; and
taking everything out of Renar and bringing it back.
"""

from window_backend import Account
from window_proxy import wait_until
from window_reader import Reader
from window_stage import Stage

SERIES = "Larkhollow (fixture series)"
NEXT = "The Amber Tide (series)"  # no other area opens it, which would have the server look its next episode up


def _stats(reader: Reader) -> None:
    reader.tab("Stats")
    ways = {
        "Activity": "StatsActivity",
        "Most watched shows": "StatsShows",
        "Ratings": "StatsRatings",
        "Genres": "StatsGenres",
        "Total watch time": "Ranking",
    }
    for name, screen in ways.items():
        reader.press(f"{name}…")
        reader.sees_screen(screen)
        reader.back()
    reader.press("Activity…")
    reader.press("See the calendar…")
    reader.sees_screen("StreakCalendar")
    today = reader.page.locator(".stats-cell[aria-current=date]:visible")
    reader.press_on(today)
    reader.sees("Counts for the streak")
    reader.back()
    reader.back()


def _diary(reader: Reader) -> None:
    reader.press("Diary…")
    reader.sees_screen("Diary")
    for kind in ("Films", "Books", "Episodes"):
        reader.press(kind)
    reader.here.get_by_label("From", exact=True).fill("2026-01-01")
    reader.press("Clear dates")
    reader.press("All")
    reader.back()


def _add(me: Account, name: str) -> int:
    title = me.ask("/catalog/search", type="series", language="en", q=name)[0]
    new = {"media_type": "tv_show", "title_id": title["id"], "title": title["title"]}
    return me.send("POST", "/media", new)["id"]


def _follow(stage: Stage, me: Account) -> None:
    """One series an episode short of the silver badge for 13 of them in a day, and one that goes on in three days."""
    seen = _add(me, SERIES)
    for season, episodes in ((1, 10), (2, 2)):
        for episode in range(1, episodes + 1):
            me.send("PUT", f"/media/{seen}/episodes/{season}/{episode}", {"watched": True})
    stage.backend.hook(f"/_itest/set_next_episode/{_add(me, NEXT)}", days_until=3)


def _badges(reader: Reader) -> None:
    """The card of a badge comes by itself."""
    reader.find(SERIES)
    reader.wrote("PUT", "/media/*/episodes/*/*", lambda: reader.press("Mark watched…"))
    reader.sees_screen("BadgeCard")
    reader.wrote("POST", "/badges/seen", lambda: reader.press("View badge"))
    reader.sees_screen("Badge")
    reader.tab("Profile")
    reader.press("Show all…")
    reader.sees_screen("Badges")
    reader.fits_a_finger(".stats-metals button")
    reader.press_on(reader.page.locator(".stats-tile:visible").first)
    reader.sees_screen("Badge")


def _past_is_offered(reader: Reader) -> bool:
    """Whether the way to the past shows. The page may not yet have heard the wheel, so each look turns it again."""
    reader.page.mouse.wheel(0, -200)
    return reader.is_there("Load older")


def _upcoming(reader: Reader) -> None:
    reader.tab("Upcoming")
    for kind in ("Films", "TV Shows", "All"):
        reader.press(kind)
    reader.press("All", nth=1)  # in whatever state the reader has it
    rows = reader.page.locator(".upcoming-what:visible")
    reader.page.locator(".upcoming-list:visible").hover()
    wait_until(lambda: _past_is_offered(reader), "the way to the past, at the top of the list")
    to_come = rows.count()
    reader.press("Load older")
    wait_until(lambda: rows.count() > to_come, "what is out already")
    reader.press_on(rows.first)
    reader.sees_screen("Episode")


def _about(reader: Reader) -> None:
    for name, screen in (
        ("About Renar…", "About"),
        ("Legal…", "Legal"),
        ("Third-party licenses…", "Licenses"),
        ("PayBack License…", "License"),
    ):
        reader.tab("Profile")
        reader.press(name)
        reader.sees_screen(screen)
    reader.tab("Profile")
    reader.press("Report a problem…")


def _out_and_in(reader: Reader, me: Account) -> None:
    reader.tab("Profile")
    reader.press("Export your data…")
    reader.sees_screen("Export")
    reader.wrote("POST", "/export/data", lambda: reader.press("Request export"))
    reader.press("Download")
    export = reader.app.saved()
    for entry in me.ask("/media"):
        me.send("DELETE", f"/media/{entry['id']}")
    reader.app.pick(export.name, export.read_bytes())
    reader.tab("Profile")
    reader.press("Import…")
    reader.sees_screen("Import")
    reader.press("Renar")
    reader.wrote("POST", "/import", lambda: reader.press("Choose export file"))
    reader.sees("Import complete")
    reader.holds(lambda: me.ask("/media"), "the library, brought back")
    reader.press("Go to library")
    reader.sees_screen("Library")


def play(stage: Stage) -> None:
    reader, me = stage.reader, stage.enter("around_reader", "set_premium")
    _follow(stage, me)
    _badges(reader)
    _stats(reader)
    _diary(reader)
    _upcoming(reader)
    _about(reader)
    _out_and_in(reader, me)
