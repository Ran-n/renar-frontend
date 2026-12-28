#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:25.040837
Revised: 2026/12/28 07:30:19.170853

The library and what is around it: adding and taking out from Explore, the menu of a poster, filters, the next episode
from Home and from the library, lists and their order, and a book looked up by its ISBN.
"""

from playwright.sync_api import expect
from window_backend import Account
from window_reader import Reader
from window_stage import Stage

SERIES = "Larkhollow (fixture series)"
FILMS = ("The Amber Tide (film)", "Winter Meridian")


class _Library:
    def __init__(self, account: Account) -> None:
        self.account = account

    @property
    def entries(self) -> dict[str, dict]:
        return {one["display_title"]: one for one in self.account.ask("/media")}

    @property
    def lists(self) -> dict[str, dict]:
        return {one["name"]: one for one in self.account.ask("/lists")}

    def on_list(self, name: str) -> list[str]:
        if name not in self.lists:
            return []
        return [one["title"] for one in self.account.ask(f"/lists/{self.lists[name]['id']}")["items"]]


def _add_and_take_out(reader: Reader, library: _Library) -> None:
    """Pressed again as soon as it can be: the second press once met the first one's end and closed the app."""
    reader.tab("Explore")
    reader.sees(FILMS[0])
    reader.press("Popular")
    reader.press("Trending")
    reader.sees(FILMS[0])
    reader.fits_a_finger(".explore-add button")
    reader.press(f"Add to library: {FILMS[0]}")
    reader.press_at_once(reader.button(f"Remove from library: {FILMS[0]}"))
    reader.press_at_once(reader.button("Remove"))
    reader.holds(lambda: not library.entries, "nothing in the library")
    for name in FILMS:
        reader.press(f"Add to library: {name}")
        reader.holds(lambda name=name: name in library.entries, name)
    reader.find(SERIES)
    reader.press("Add to library")
    reader.holds(lambda: SERIES in library.entries, SERIES)


def _by_isbn(reader: Reader) -> None:
    reader.tab("Explore")
    reader.press("Books")
    reader.press("Type the ISBN")
    # an ISBN of ten digits can end in X, which Android's keypad for numbers doesn't have
    expect(reader.field("Type the ISBN")).to_have_attribute("inputmode", "text")
    reader.type("Type the ISBN", "9781000000030")
    reader.press("Look up")
    reader.sees_screen("Title")


def _menu(reader: Reader, name: str) -> None:
    reader.press_on(reader.page.locator(".library-tile:visible", has_text=name).locator(".library-more"))


def _library(reader: Reader, library: _Library) -> None:
    reader.tab("Library")
    reader.fits_a_finger(".library-more")
    reader.press("Films")
    reader.press("All")
    reader.type("Search your library…", "winter")
    reader.sees(FILMS[1])
    reader.press("Clear search")
    _menu(reader, FILMS[0])
    reader.press("Favorite")
    reader.holds(lambda: library.entries[FILMS[0]]["is_favorite"], "a favourite")
    reader.press("Show favorites only")
    _menu(reader, FILMS[0])
    reader.press("Unfavorite")
    reader.holds(lambda: not library.entries[FILMS[0]]["is_favorite"], "no favourite")
    reader.press("Show favorites only")
    _menu(reader, SERIES)
    reader.press("Watched next episode")
    reader.holds(lambda: library.entries[SERIES]["episodes_watched"] == 1, "the first episode, from the library")
    reader.press("Refresh")


def _home(reader: Reader, library: _Library) -> None:
    reader.press("Home")
    reader.sees_screen("Home")
    reader.press(f"Mark next episode watched: {SERIES}")
    reader.holds(lambda: library.entries[SERIES]["episodes_watched"] == 2, "the second episode, from Home")


def _lists(reader: Reader, library: _Library) -> None:
    reader.tab("Library")
    _menu(reader, FILMS[0])
    reader.press("Add to list…")
    reader.press("New list…")
    reader.type("Name", "Quiet ones")
    reader.press("Save")
    reader.holds(lambda: library.on_list("Quiet ones") == [FILMS[0]], "the first film on the list")
    _menu(reader, FILMS[1])
    reader.press("Add to list…")
    reader.wrote("POST", "/lists/*/items", lambda: reader.press("Quiet ones"))
    reader.tab("Profile")
    reader.press("My Lists")
    reader.sees_screen("Lists")
    reader.press("New list")
    reader.type("Name", "Loud ones")
    reader.press("Save")
    reader.holds(lambda: "Loud ones" in library.lists, "a second list")
    loud = reader.page.locator(".lists-open:visible", has_text="Loud ones")
    reader.press_on(loud.locator("xpath=following::button[1]"))
    reader.press("Rename")
    reader.type("Name", "Louder ones")
    reader.press("Save")
    reader.holds(lambda: "Louder ones" in library.lists, "its new name")


def _on_a_list(reader: Reader, library: _Library) -> None:
    before = library.on_list("Quiet ones")
    reader.press("Quiet ones")
    reader.sees_screen("List")
    reader.fits_a_finger(".lists-moves button")
    reader.wrote("PUT", "/lists/*/items/reorder", lambda: reader.press(f"Move down: {before[0]}"))
    reader.holds(lambda: library.on_list("Quiet ones") == before[::-1], "the list's new order")
    with reader.slow_line():
        reader.press(f"Remove: {before[0]}")
        reader.back()
    reader.holds(lambda: len(library.on_list("Quiet ones")) == 1, "one title less on the list")
    reader.press("More options: Quiet ones")
    reader.press("Delete")
    reader.press("Delete")
    reader.holds(lambda: len(library.lists) == 1, "one list less")


def play(stage: Stage) -> None:
    reader, account = stage.reader, stage.enter("shelf_reader")
    library = _Library(account)
    _add_and_take_out(reader, library)
    _library(reader, library)
    _home(reader, library)
    _lists(reader, library)
    _on_a_list(reader, library)
    _by_isbn(reader)
    reader.tab("Library")
    _menu(reader, FILMS[1])
    reader.press("Remove")
    with reader.slow_line():
        reader.press("Remove")
        reader.close()
    reader.holds_after(lambda: FILMS[1] not in library.entries, "the film gone")
