#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:24.270383
Revised: 2026/12/28 07:30:19.108510

Following a series: adding it, marking its episodes one by one and many at once, grades, rewatches, dates and places.
"""

from window_backend import Account
from window_proxy import wait_until
from window_reader import Reader
from window_stage import Stage

SERIES = "Larkhollow (fixture series)"
_LOG_REWATCH = "Tap to log a rewatch · long-press to see/remove past rewatches…"
_WATCHED = "Tap to un…"


class _Followed:
    """What the server holds of the series."""

    def __init__(self, account: Account) -> None:
        self.account = account

    @property
    def entry(self) -> dict:
        found = [one for one in self.account.ask("/media") if one["display_title"] == SERIES]
        return found[0] if found else {}

    @property
    def path(self) -> str:
        return f"/media/{self.entry['id']}"

    @property
    def episodes(self) -> dict[tuple[int, int], dict]:
        watched = self.account.ask(f"{self.path}/episodes")["watched"]
        return {(one["season"], one["episode"]): one for one in watched}

    def rewatches(self, **part: int) -> list[dict]:
        """Without the first watch."""
        events = self.account.ask(f"{self.path}/rewatch-events", **part)
        return [one for one in events if not one["is_initial"]]


def _marks(reader: Reader, series: _Followed) -> None:
    reader.wrote("PUT", "/media/*/episodes/*/*", lambda: reader.press("Mark watched: 1. …"))
    reader.holds(lambda: (1, 1) in series.episodes, "the first episode watched")
    # the fourth: the two before it are asked about
    reader.press("Mark watched: 4. …")
    reader.wrote("POST", "/media/*/episodes/bulk", lambda: reader.press("Mark them too"))
    reader.holds(lambda: len(series.episodes) == 4, "four episodes watched")
    reader.press(_WATCHED, nth=1)
    reader.press("Unmark them too")
    reader.holds(lambda: list(series.episodes) == [(1, 1)], "only the first episode watched")


def _grade_an_episode(reader: Reader, series: _Followed) -> None:
    reader.press("Rate: 1. …")
    reader.type("Your rating", "85")
    reader.press("Save")
    reader.holds(lambda: series.episodes[1, 1]["rating"] == 85, "the episode's grade")


def _rewatches(reader: Reader, series: _Followed) -> None:
    """The episode has one already."""
    reader.wrote("POST", "/media/*/rewatch", lambda: reader.press(_LOG_REWATCH))
    reader.wrote("DELETE", "/media/*/rewatch", lambda: reader.press("Tap to undo last rewatch…"))
    reader.holds(lambda: len(series.rewatches(season=1, episode=1)) == 1, "one rewatch of the episode")
    reader.hold(_LOG_REWATCH)
    reader.press_on(reader.here.locator(".watch-date").first)
    reader.set_date("2026-11-03")
    reader.holds(
        lambda: series.rewatches(season=1, episode=1)[0]["watched_at"].startswith("2026-11-0"), "the rewatch's date"
    )
    reader.press("Remove this rewatch…")
    reader.wrote("DELETE", "/media/*/rewatch-events/*", lambda: reader.press("Remove: …"))
    reader.press("Close")
    reader.holds(lambda: not series.rewatches(season=1, episode=1), "no rewatch of the episode")


def _one_episode(reader: Reader, series: _Followed) -> None:
    """The episode's own page."""
    reader.press("The Quiet Bell…")
    reader.sees_screen("Episode")
    reader.press_on(reader.page.locator("button.watch-date:visible"))
    reader.wrote("PATCH", "/media/*/watch-date", lambda: reader.set_date("2026-10-05"))
    reader.fits_a_finger(".watch-date", ".watch-chip")
    reader.press("Where you watched it")
    reader.wrote("PUT", "/media/*/watch-place", lambda: reader.press("Tablet"))
    reader.press("Fixture Video Hub")
    reader.holds(lambda: series.episodes[1, 1]["screen"] == "tablet", "the screen it was seen on")
    reader.holds(lambda: series.episodes[1, 1]["provider_id"], "the platform it was seen on")
    reader.wrote("POST", "/media/*/rewatch", lambda: reader.press(_LOG_REWATCH))
    # only what was watched twice has a rating history, and only then the button says so
    reader.sees_button("Your rating: 85/100 · Long-press to see the rating history")
    reader.hold("Your rating: 85…")
    reader.press("Rate: …")
    reader.type("Your rating", "91")
    reader.wrote("PATCH", "/media/*/rewatch-events/*", lambda: reader.press("Save"))
    reader.press("Close")
    reader.holds(lambda: series.rewatches(season=1, episode=1)[0]["rating"] == 91, "the rewatch's own grade")
    reader.back()


def _slides(reader: Reader) -> None:
    """A finger that slides goes to the next episode; a mouse that is dragged selects text."""
    reader.press("The Quiet Bell…")
    reader.sees_screen("Episode")
    first = reader.heading()
    reader.drag("Comments", -200)
    if reader.heading() != first:
        raise AssertionError(f"a dragged mouse went from {first} to {reader.heading()}")
    reader.slide("Comments", -200)
    wait_until(lambda: reader.heading() != first, "the next episode")
    reader.slide("Comments", 200)
    wait_until(lambda: reader.heading() == first, "the first episode again")
    reader.back()


def _whole_seasons(reader: Reader, series: _Followed) -> None:
    reader.press("Mark season watched")
    reader.holds(lambda: len(series.episodes) == 10, "a whole season watched")
    reader.press("Rate season")
    reader.type("Your rating", "70")
    reader.wrote("PUT", "/media/*/seasons/*/rating", lambda: reader.press("Save"))
    reader.press("Season rating: 70")
    reader.wrote("DELETE", "/media/*/seasons/*/rating", lambda: reader.press("Remove rating"))
    reader.press("Unmark season as watched")
    reader.press("Unmark")
    reader.holds(lambda: not series.episodes, "no episode watched")
    reader.press("Mark whole show watched")
    reader.holds(lambda: len(series.episodes) == 18 and series.entry["status"] == "completed", "the whole show watched")
    # the show's own, which has the name of every episode's
    reader.press_on(reader.page.locator("button.title-labelled:visible"))
    reader.holds(lambda: series.rewatches(), "a rewatch of the whole show")


def _grades(reader: Reader) -> None:
    reader.press("Episode grades")
    reader.sees_screen("Grades")
    reader.press("Mine")
    reader.press("Metagrades")
    reader.press("Share episode grades")
    reader.send_shared()
    reader.press("2×01 · Hollow Tide…")
    reader.sees_screen("Episode")
    reader.back()
    reader.back()


def play(stage: Stage) -> None:
    reader, account = stage.reader, stage.enter("series_reader")
    series = _Followed(account)
    reader.find(SERIES)
    reader.wrote("POST", "/media", lambda: reader.press("Add to library"))
    reader.holds(lambda: series.entry, "the series")
    _marks(reader, series)
    _grade_an_episode(reader, series)
    _one_episode(reader, series)
    _slides(reader)
    _rewatches(reader, series)
    _whole_seasons(reader, series)
    _grades(reader)
    reader.press("Remove from library")
    # the window closes at once: the server must still hear of it
    with reader.slow_line():
        reader.press("Remove")
        reader.close()
    reader.holds_after(lambda: not series.entry, "the series gone")
