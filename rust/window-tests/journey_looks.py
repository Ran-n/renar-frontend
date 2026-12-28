#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:23.740221
Revised: 2026/12/28 07:30:19.045955

How the app looks to somebody with Premium: ring, name and background of the profile, Home's progress, episode labels,
the colours of statuses and countdowns, themes of one's own, and the request to be verified.
"""

from playwright.sync_api import expect
from window_backend import Account
from window_pictures import picture
from window_reader import Reader
from window_stage import Stage

_SHARED = "Harbour at night"
_IMPORTED = "Theme imported"


def _premium(reader: Reader, me: Account) -> None:
    reader.tab("Profile")
    reader.press("Premium…")
    reader.sees_screen("Premium")
    swatches = reader.page.locator(".themes-swatches:visible")
    reader.wrote("PATCH", "/premium/style", lambda: reader.press_on(swatches.first.locator("button").nth(2)))
    reader.press_on(swatches.last.locator("button").nth(3))
    reader.holds(lambda: me.me["ring_color"] and me.me["name_color"], "the colours of ring and name")
    reader.wrote("POST", "/premium/verification-request", lambda: reader.press("Request verification"))
    reader.holds(lambda: me.me["verification_requested"], "the request to be verified")
    reader.wrote("DELETE", "/premium/verification-request", lambda: reader.press("Withdraw request"))


def _background(reader: Reader, me: Account) -> None:
    reader.app.pick("shore.png", picture("navy"))
    reader.press("Upload background image")
    reader.press("Save")
    reader.holds(lambda: me.me["background"], "the background")
    reader.press("Remove background")
    reader.holds(lambda: not me.me["background"], "no background")
    reader.back()


def _home(reader: Reader, me: Account) -> None:
    reader.tab("Profile")
    reader.press("Home progress style…")
    reader.sees_screen("HomeProgressStyle")
    before = me.me["home_progress_style"]
    reader.fits_a_finger(".home-corner", ".home-swatch")
    reader.press("Set as default: …", nth=1)
    reader.holds(lambda: me.me["home_progress_style"] != before, "Home's progress style")
    for part in ("season", "series"):
        group = reader.here.get_by_role("group", name=f"{part.capitalize()} progress color")
        reader.press_on(group.locator(".home-swatches button").nth(2))
        reader.holds(lambda part=part: me.me[f"home_{part}_color"], f"the {part}'s colour")
    reader.back()
    reader.press("Episode label…")
    reader.sees_screen("EpisodeLabelStyle")
    reader.press("Full text…")
    reader.holds(lambda: me.me["episode_label_style"] == "verbose", "the episodes' label")
    reader.back()


def _colours(reader: Reader, me: Account) -> None:
    reader.tab("Profile")
    reader.press("Colors & styles…")
    reader.sees_screen("AppearanceColors")
    swatches = reader.page.locator(".home-swatches:visible")
    reader.press_on(swatches.first.locator("button").nth(2))
    reader.holds(lambda: me.me["status_colors"], "a status's colour")
    reader.press("Pill colors")
    reader.press_on(swatches.first.locator("button").nth(2))
    reader.holds(lambda: me.me["countdown_colors"], "a countdown's colour")
    reader.back()


def _build(reader: Reader) -> None:
    reader.tab("Profile")
    reader.press("Custom themes…")
    reader.sees_screen("CustomThemes")
    reader.press("New theme")
    reader.sees_screen("ThemeBuilder")
    reader.fits_a_finger(".themes-swatch")
    reader.type("Name", "Harbour")
    reader.press("Light")
    reader.press_on(reader.page.locator(".themes-swatches:visible button").nth(2))
    reader.press_text("Theme colors (optional)")
    reader.press("Save theme")
    reader.sees_screen("CustomThemes")
    reader.press("Harbour")
    reader.sees('Using "Harbour"')
    reader.press("Switch back")


def _share(reader: Reader) -> None:
    reader.press("More options: …")
    reader.press("Edit")
    reader.type("Name", _SHARED)
    reader.press("Save theme")
    reader.press("More options: …")
    reader.press("Share")
    code = reader.here.locator("textarea").input_value()
    reader.press("Copy code")
    reader.press("Download .json")
    reader.press("Close")
    saved = reader.app.saved()
    reader.press("More options: …")
    reader.press("Delete")
    reader.press("Delete")
    reader.sees_no_more(_SHARED)
    reader.press("Import a theme")
    reader.type("Paste a theme code", code)
    _imported(reader, "Import code", times=1)
    reader.app.pick(saved.name, saved.read_bytes())
    reader.press("Import a theme")
    _imported(reader, "Pick .json file", times=2)


def _imported(reader: Reader, press: str, *, times: int) -> None:
    """Press it and wait for its own message, not the last import's: the list then has the theme `times` times."""
    reader.sees_no_more(_IMPORTED)
    reader.press(press)
    reader.sees(_IMPORTED)
    expect(reader.page.get_by_text(_SHARED, exact=True).locator("visible=true")).to_have_count(times)


def play(stage: Stage) -> None:
    reader, me = stage.reader, stage.enter("looks_reader", "set_premium")
    _premium(reader, me)
    _background(reader, me)
    _home(reader, me)
    _colours(reader, me)
    _build(reader)
    _share(reader)
