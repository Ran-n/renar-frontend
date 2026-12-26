#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 18:20:32.693647
Revised: 2026/12/24 11:36:01.437994

Takes the README's screenshots at the size of a phone, in dark and light: one account with a real-looking library, then
a badge just earned, the Library, a film's page, Home, Upcoming, Stats and the Diary.

The posters are film artwork, so they stay out of the repository: RENAR_README_POSTERS names the folder that has them,
and without it this module is skipped. They are uploaded as a premium user's own, so nothing is fetched. The captures go
to its captures/ subfolder, and branding-tools/readme_screenshots.py turns them into assets/screenshots/.
"""

import base64
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api_client import ApiClient, ApiError
from api_params import BulkEpisodes, EpisodeKey, MediaQuery, ProfileUpdate, ThreadRef, WatchPlaceKey

from .conftest import TEST_PASSWORD, register_and_login
from .fake_catalog import keep_browser_offline
from .visual_baseline import settled_png
from .visual_support import login_and_skip_tour, open_route, premium_account

_POSTERS = Path(os.environ.get("RENAR_README_POSTERS", ""))

pytestmark = [
    pytest.mark.ui,
    pytest.mark.visual,
    pytest.mark.skipif("RENAR_README_POSTERS" not in os.environ, reason="RENAR_README_POSTERS names no poster folder"),
]

_SIGN_IN = {"width": 1280, "height": 800}  # the size the sign-in helpers click at
_PHONE = {"width": 412, "height": 860}
_SHARPNESS = 2  # pixels per point: a phone's screen is dense, and the README shows it small
_CLOCK = timezone(timedelta(hours=1))
_FILM = "Dune: Part Two"
_LAST_EVENING = datetime(2015, 3, 28, 23, 30, tzinfo=_CLOCK)
# The two looks' accounts share each series: Upcoming needs its TMDB id, which only one title may have.
_TITLE_IDS: dict[str, int] = {}
_FRIEND = "nora"


@dataclass(frozen=True)
class _Show:
    """A series in progress: the size of each season, how many episodes are watched, and the days until its last season
    starts, when that is known (the TMDB id is what makes Upcoming list it). Each stops partway through a season, so
    both of Home's rings, the season's and the series', are partly full."""

    title: str
    slug: str
    seasons: tuple[int, ...]
    watched: int
    tmdb_id: int = 0
    airs_in_days: int | None = None


# The first one was watched last, so it is Home's large card.
_SHOWS = (
    _Show("Severance", "severance", (9, 10, 10), 15, 95396, 1),
    _Show("The Bear", "the-bear", (8, 10, 10, 10, 10), 31, 136315, 3),
    _Show("Slow Horses", "slow-horses", (6, 6, 6, 6, 6, 6), 28, 95480, 5),
    _Show("The Last of Us", "the-last-of-us", (9, 7, 7), 11, 100088, 9),
    _Show("Shōgun", "shogun", (10, 10), 7, 126308, 24),
    _Show("Dark", "dark", (10, 8, 8), 13),
    _Show("Breaking Bad", "breaking-bad", (7, 13, 13, 13, 16), 24),
)
# title, poster, minutes, grade, the day of March 2015 it was watched
_FILMS = (
    ("Everything Everywhere All at Once", "everything-everywhere-all-at-once", 140, 88, 6),
    ("The Grand Budapest Hotel", "the-grand-budapest-hotel", 100, 84, 13),
    ("Interstellar", "interstellar", 169, 91, 21),
    ("Spirited Away", "spirited-away", 125, 97, 25),
    ("Parasite", "parasite", 133, 95, 26),
    (_FILM, "dune-part-two", 167, 93, 28),
)
# title, author, cover, pages, pages read
_BOOKS = (
    ("Pride and Prejudice", "Jane Austen", "pride-and-prejudice-book", 480, 480),
    ("The Left Hand of Darkness", "Ursula K. Le Guin", "the-left-hand-of-darkness-book", 304, 187),
)


def _picture(name: str) -> str:
    return base64.b64encode((_POSTERS / f"{name}.jpg").read_bytes()).decode("ascii")


def _add_films(client) -> dict[str, int]:
    """The films, each watched on its own evening; their entry ids by title."""
    ids = {}
    for title, slug, minutes, grade, day in _FILMS:
        film = {
            "media_type": "film",
            "title": title,
            "runtime_minutes": minutes,
            "status": "completed",
            "rating": grade,
        }
        ids[title] = client.create_media(film)["id"]
        client.set_custom_poster(ids[title], _picture(slug))
        client.set_watch_date(ids[title], datetime(2015, 3, day, 21, 40, tzinfo=_CLOCK))
    client.set_custom_backdrop(ids[_FILM], _picture("dune-part-two-backdrop"))
    client.set_watch_place(ids[_FILM], WatchPlaceKey("cinema"))
    return ids


def _add_books(client) -> dict[str, int]:
    """One book read and one being read; their entry ids by title."""
    ids = {}
    for title, author, cover, pages, read in _BOOKS:
        status = "completed" if read == pages else "watching"
        book = {"media_type": "book", "title": title, "authors": [{"name": author}], "page_count": pages}
        ids[title] = client.create_media({**book, "pages_read": read, "status": status})["id"]
        client.set_custom_poster(ids[title], _picture(cover))
    client.set_watch_date(ids["Pride and Prejudice"], datetime(2015, 3, 27, 23, 10, tzinfo=_CLOCK))
    return ids


def _talk(backend: str, film: dict) -> None:
    """Another account's comment on the film, so its page shows people talking."""
    friend = ApiClient(base_url=backend)
    try:
        try:
            friend.login(_FRIEND, TEST_PASSWORD)
        except ApiError:
            register_and_login(friend, backend, _FRIEND)
        thread = ThreadRef("film", film["title_id"], film["title"])
        if not friend.comments(thread):
            friend.post_comment(thread, "Second time at the cinema and the sandworm ride still made me hold my breath.")
    finally:
        friend.logout()
        friend.close()


def _watch(client, item_id: int, show: _Show) -> None:
    """Mark the show's episodes watched on days that end near the last film's, a little apart from the other shows'."""
    place = _SHOWS.index(show)
    episodes = [(season, n) for season, count in enumerate(show.seasons, 1) for n in range(1, count + 1)]
    episodes = episodes[: show.watched]
    for season in sorted({season for season, _ in episodes}):
        client.bulk_episodes(BulkEpisodes(item_id, season, [n for s, n in episodes if s == season]))
    for back, (season, episode) in enumerate(reversed(episodes)):
        if place == 0 and back == 0:
            continue  # watched just now: Home opens with it, ahead of the book being read
        client.set_watch_date(item_id, _LAST_EVENING - timedelta(hours=34 * back + 9 * place), season, episode)


def _seed(backend: str, shortcut: str, **request) -> None:
    """Call one of the test server's shortcuts for what only TMDB would give."""
    answer = httpx.post(f"{backend}/_itest/{shortcut}", timeout=5, **request).raise_for_status()
    assert answer.json() == {"ok": True}, shortcut


def _check_both_rings(client) -> None:
    """Every series in progress has a season and a series ring, each partly full."""
    items = client.list_media(MediaQuery(status_filter="watching", limit=50))
    shows = [item for item in items if item["media_type"] == "tv_show"]
    assert len(shows) == len(_SHOWS)
    for show in shows:
        assert 1 < show["next_episode"] <= show["next_season_total_episodes"], show["title"]
        assert 0 < show["episodes_watched"] < show["total_episodes"], show["title"]


def _add_shows(client, backend: str) -> dict[str, int]:
    """The series, watched and with their next episodes; their entry ids by title."""
    ids = {}
    for show in _SHOWS:
        series = {"media_type": "tv_show", "title": show.title, "runtime_minutes": 50}
        known = {"title_id": _TITLE_IDS[show.title]} if show.title in _TITLE_IDS else {}
        entry = client.create_media({**series, **known, "status": "watching"})
        item_id = ids[show.title] = entry["id"]
        client.set_custom_poster(item_id, _picture(show.slug))
        if not known:  # the looks' accounts share the title, and so its episodes
            _seed(backend, f"set_episodes/{item_id}", json=list(show.seasons))
        _watch(client, item_id, show)
        if show.airs_in_days is not None:
            when = {"days_until": show.airs_in_days, "season": len(show.seasons), "episode": 1}
            if not known:
                when["tmdb_id"] = show.tmdb_id
            _seed(backend, f"set_next_episode/{item_id}", params=when)
        _TITLE_IDS[show.title] = entry["title_id"]
    client.set_custom_backdrop(ids["Severance"], _picture("severance-backdrop"))
    return ids


def _quiet(client) -> None:
    """The badges and notices the seeding earned are seen, so no card or red dot covers the screens."""
    client.mark_badges_seen([badge["id"] for badge in client.unseen_badges()])
    client.mark_all_notifications_read()


@pytest.fixture
def phone_page(browser):
    """A page with a phone's sharpness, still at the size the sign-in helpers need; the test makes it phone-sized."""
    context = browser.new_context(viewport=_SIGN_IN, device_scale_factor=_SHARPNESS, color_scheme="dark")
    context.route("**/*", keep_browser_offline)
    yield context.new_page()
    context.close()


def _capture(page, screen: str, look: str) -> None:
    folder = _POSTERS / "captures"
    folder.mkdir(exist_ok=True)
    (folder / f"{screen}_{look}.png").write_bytes(settled_png(page))


def _capture_badge(page, client, look: str) -> None:
    """Ten episodes in a row earn a silver Binge, whose card opens by itself. The series then leaves the library."""
    show = client.create_media({"media_type": "tv_show", "title": "Andor", "total_episodes": 24})
    for number in range(1, 11):
        client.set_episode(EpisodeKey(show["id"], 1, number))
    page.wait_for_timeout(2500)
    _capture(page, "badge", look)
    client.delete_media(show["id"])


@pytest.mark.page_deadline(900)
@pytest.mark.parametrize("look", ["dark", "light"])
def test_take_the_readme_screenshots(phone_page, live_web, live_backend, api_client, *, look):
    page = phone_page
    username = register_and_login(api_client, live_backend)
    premium_account(live_backend, username)
    if look == "light":
        api_client.update_profile(ProfileUpdate(theme="gruvbox_light"))  # the theme follows the account to the page
    login_and_skip_tour(page, live_web, username)
    page.set_viewport_size(_PHONE)
    open_route(page, live_web, "/library")
    _capture_badge(page, api_client, look)

    ids = _add_films(api_client) | _add_books(api_client) | _add_shows(api_client, live_backend)
    for title in ("The Left Hand of Darkness", "Severance", _FILM):  # the Library shows the last changed first
        api_client.update_media(ids[title], {"is_favorite": True})
    _talk(live_backend, api_client.get_media(ids[_FILM]))
    _quiet(api_client)
    _check_both_rings(api_client)

    for route in ("/home", "/upcoming", "/stats", "/stats/diary", "/library"):
        open_route(page, live_web, route, wait_ms=5000)
        _capture(page, route.rpartition("/")[2], look)
    page.mouse.click(100, 400)  # the Library's first card, the film
    page.mouse.move(206, 2)  # off the page's buttons, or a tooltip opens
    page.wait_for_timeout(5000)
    _capture(page, "title", look)
