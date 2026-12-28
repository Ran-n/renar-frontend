#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:26.021989
Revised: 2026/12/28 07:30:19.320960

Films and books: status, favourite, grade, watches with their dates and places, pictures of one's own, and a book's
pages, notes and editions.
"""

from window_backend import Account
from window_pictures import picture
from window_reader import Reader
from window_stage import Stage

FILM = "The Amber Tide (film)"
SERIES = "Larkhollow (fixture series)"
BOOK = "The Amber Tide"
EDITIONS = ("9781000000016", "9781000000023")  # the second has 298 pages
_AGAIN = "Tap to log a rewatch · long-press to see/remove past rewatches"


class _Shelf:
    """What the server holds."""

    def __init__(self, account: Account) -> None:
        self.account = account

    def entry(self, name: str) -> dict:
        found = [one for one in self.account.ask("/media") if one["display_title"] == name]
        return found[0] if found else {}

    def events(self, name: str) -> list[dict]:
        return self.account.ask(f"/media/{self.entry(name)['id']}/rewatch-events")


def _add(reader: Reader, name: str) -> None:
    reader.find(name)
    reader.wrote("POST", "/media", lambda: reader.press("Add to library"))


def _film(reader: Reader, shelf: _Shelf) -> None:
    _add(reader, FILM)
    reader.wrote("PATCH", "/media/*", lambda: reader.choose("Status", "Finished"))
    reader.holds(lambda: shelf.entry(FILM)["status"] == "completed", "the film watched")
    reader.press("Favorite")
    reader.holds(lambda: shelf.entry(FILM)["is_favorite"], "the film among the favourites")
    reader.press("Rate")
    reader.type("Your rating", "77")
    reader.press("Save")
    reader.holds(lambda: shelf.entry(FILM)["rating"] == 77, "the film's grade")


def _watches(reader: Reader, shelf: _Shelf) -> None:
    ask = reader.page.locator("button.watch-date:visible")
    reader.press_on(ask)
    reader.set_date("2026-09-01")
    reader.holds(lambda: shelf.events(FILM)[-1]["watched_at"] < "2026-09-03", "the day the film was watched")
    reader.press(_AGAIN)
    reader.holds(lambda: len(shelf.events(FILM)) == 2, "a rewatch of the film")
    reader.hold(_AGAIN)
    reader.press("Remove this rewatch…")
    reader.press("Remove: …")
    reader.holds(lambda: len(shelf.events(FILM)) == 1, "the rewatch gone")
    reader.press("Close")


def _own_pictures(reader: Reader, shelf: _Shelf) -> None:
    """One from a file, one of the catalogue's; then back to the title's own."""
    for frame, asked in (("poster", "Change poster"), ("backdrop", "Change backdrop")):
        reader.app.pick("mine.png", picture())
        reader.press(asked)
        reader.wrote("PUT", f"/media/*/{frame}", lambda: reader.press("Upload image"))
        reader.holds(lambda frame=frame: shelf.entry(FILM)[f"custom_{frame}_url"], f"the reader's own {frame}")
        reader.press(asked)
        reader.wrote("DELETE", f"/media/*/{frame}", lambda frame=frame: reader.press(f"Use default {frame}"))
        reader.holds(lambda frame=frame: not shelf.entry(FILM)[f"custom_{frame}_url"], f"the title's {frame}")


def _still(reader: Reader) -> None:
    _add(reader, SERIES)
    reader.press("The Quiet Bell")
    reader.sees_screen("Episode")
    reader.press("Change episode still")
    reader.wrote("PUT", "/media/*/episodes/*/*/still", lambda: reader.press_on(reader.here.locator("button img").last))
    reader.press("Change episode still")
    reader.wrote("DELETE", "/media/*/episodes/*/*/still", lambda: reader.press("Use default still"))
    reader.back()


def _book(reader: Reader, shelf: _Shelf) -> None:
    _add(reader, BOOK)
    reader.press_on(reader.page.locator("button.book-status:visible"))
    reader.press("Reading")
    reader.holds(lambda: shelf.entry(BOOK)["status"] == "watching", "the book being read")
    reader.type("Page", "42")
    reader.key("Enter")
    reader.holds(lambda: shelf.entry(BOOK)["pages_read"] == 42, "the page")
    reader.type("My edition", "321")
    reader.key("Enter")
    reader.holds(lambda: shelf.entry(BOOK)["edition_pages"] == 321, "how long the reader's edition is")
    _editions(reader, shelf)
    # leaving with the cursor still in the field must not lose it
    reader.type("Notes", "Fog on every page.")
    with reader.slow_line():
        reader.back()
    reader.holds(lambda: shelf.entry(BOOK)["notes"] == "Fog on every page.", "the notes")


def _closed_in_time(reader: Reader, shelf: _Shelf) -> None:
    """The window's X with a note still in its field, and right after a tap that waits for the next one."""
    reader.find(BOOK)
    reader.type("Notes", "Rain on the last ones.")
    reader.reopen()
    reader.holds(lambda: shelf.entry(BOOK)["notes"] == "Rain on the last ones.", "the note")
    page = shelf.entry(BOOK)["pages_read"]
    reader.tab("Library")
    reader.press("Home")
    reader.press("+10")
    reader.reopen()
    reader.holds(lambda: shelf.entry(BOOK)["pages_read"] == page + 10, "the page tapped")


def _editions(reader: Reader, shelf: _Shelf) -> None:
    """Picked from the list, by its ISBN, and from the page that another ISBN opens."""

    def holds(isbn: str) -> None:
        reader.holds(lambda: (shelf.entry(BOOK)["edition"] or {}).get("isbn_13") == isbn, f"the edition {isbn}")

    first, second = EDITIONS
    reader.press_on(reader.page.locator(".book-edition:visible"))
    reader.press_on(reader.page.locator(".book-row:visible", has_text="298 pages"))
    holds(second)
    reader.press("Type the ISBN")
    reader.type("Type the ISBN", first)
    reader.press("Look up")
    holds(first)
    reader.tab("Explore")
    reader.press("Books")
    reader.press("Type the ISBN")
    reader.type("Type the ISBN", second)
    reader.press("Look up")
    reader.sees_screen("Title")
    reader.press("Use this edition")
    holds(second)


def _read_again(reader: Reader, shelf: _Shelf) -> None:
    reader.find(BOOK)
    reader.press_on(reader.page.locator("button.book-status:visible"))
    reader.press("Read")
    reader.holds(lambda: shelf.entry(BOOK)["status"] == "completed", "the book read")
    reader.wrote("POST", "/media/*/rewatch", lambda: reader.press("Read again"))
    reader.holds(lambda: len(shelf.events(BOOK)) == 2, "the book read twice")


def play(stage: Stage) -> None:
    reader, account = stage.reader, stage.enter("title_reader", "set_premium")
    shelf = _Shelf(account)
    _film(reader, shelf)
    _watches(reader, shelf)
    _own_pictures(reader, shelf)
    _still(reader)
    _book(reader, shelf)
    _closed_in_time(reader, shelf)
    _read_again(reader, shelf)
