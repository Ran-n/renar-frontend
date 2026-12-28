#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:25.610561
Revised: 2026/12/28 07:30:19.239968

What readers say to each other: comments, replies and reviews, what others make of them, following and blocking, and
notifications.
"""

from window_backend import Account
from window_reader import Reader
from window_stage import Stage

FILM = "Winter Meridian"
_ARABIC = "فيلم هادئ وجميل."  # it ends in a full stop, which belongs on its left

_MARKS = (("Like", "Unlike"), ("Dislike", "Remove dislike"))


class _Talk:
    """What the server holds about the film, as another reader sees it."""

    def __init__(self, account: Account, film: int) -> None:
        self.account = account
        self.about = {"media_type": "film", "title_id": film}

    @property
    def comments(self) -> list[dict]:
        return self.account.ask("/comments", **self.about)

    @property
    def reviews(self) -> list[dict]:
        return self.account.ask("/media/reviews", **self.about)

    def comment(self, text: str) -> dict:
        return next((one for one in self.comments if one["text"] == text), {})


def _write(reader: Reader, talk: _Talk) -> None:
    reader.type("Write a comment…", "A quiet film.")
    reader.wrote("POST", "/comments", lambda: reader.press("Post"))
    reader.holds(lambda: talk.comment("A quiet film."), "the comment")
    reader.press("Newest first")
    reader.press("Oldest first")
    reader.press("Delete: …")
    reader.wrote("DELETE", "/comments/*", lambda: reader.press("Delete"))
    reader.holds(lambda: not talk.comment("A quiet film."), "the comment gone")


def _directions(reader: Reader) -> None:
    """Each comment runs the way its own language does."""
    directions = {
        said: reader.page.get_by_text(said, exact=True).evaluate("one => getComputedStyle(one).direction")
        for said in (_ARABIC, "Slow, and lovely.")
    }
    if directions != {_ARABIC: "rtl", "Slow, and lovely.": "ltr"}:
        raise AssertionError(f"the comments run {directions}")


def _answer(reader: Reader, talk: _Talk) -> None:
    """Somebody else's comment."""
    said = talk.comment("Slow, and lovely.")
    for name, back in _MARKS:
        reader.wrote("POST", f"/comments/*/{name.lower()}", lambda name=name: reader.press(f"{name} 0: …"))
        reader.holds(lambda name=name: talk.comment(said["text"])[f"{name.lower()}s"] == 1, name)
        reader.wrote("DELETE", f"/comments/*/{name.lower()}", lambda back=back: reader.press(f"{back} 1: …"))
        reader.holds(lambda name=name: talk.comment(said["text"])[f"{name.lower()}s"] == 0, back)
    reader.press("Reply: …")
    reader.type("Write a reply…", "It is.")
    reader.press("Post", nth=1)
    reader.holds(lambda: talk.comment(said["text"])["replies"], "the reply")
    reader.press("More options: …")
    reader.wrote("POST", "/comments/*/report", lambda: reader.press("Report"))
    reader.press("More options: …")
    reader.wrote("DELETE", "/comments/*/report", lambda: reader.press("Unreport"))


def _review(reader: Reader, talk: _Talk) -> None:
    reader.press("Reviews")
    for name, back in _MARKS:
        reader.wrote("POST", f"/media/reviews/*/{name.lower()}", lambda name=name: reader.press(f"{name} 0: …"))
        reader.wrote("DELETE", f"/media/reviews/*/{name.lower()}", lambda back=back: reader.press(f"{back} 1: …"))
    reader.press("More options: …")
    reader.wrote("POST", "/media/reviews/*/report", lambda: reader.press("Report"))
    reader.press("More options: …")
    reader.wrote("DELETE", "/media/reviews/*/report", lambda: reader.press("Unreport"))
    reader.press("Write a review")
    reader.type("Write your review…", "Made for one long night.")
    reader.type("Your rating", "88")
    reader.wrote("POST", "/media/reviews", lambda: reader.press("Save"))
    reader.press("Edit: …")
    reader.type("Write your review…", "Made for two long nights.")
    reader.wrote("PATCH", "/media/reviews/*", lambda: reader.press("Save"))
    reader.holds(lambda: any("two long" in one["text"] for one in talk.reviews), "the review as it was rewritten")
    reader.press("Delete: …")
    reader.wrote("DELETE", "/media/reviews/*", lambda: reader.press("Delete"))


def _people(reader: Reader, me: Account, other: Account) -> None:
    reader.tab("Profile")
    reader.press("Activity feed")
    reader.sees_screen("Social")
    reader.press("Find")
    reader.type("Find people", other.name)
    reader.press("Search")
    reader.wrote("POST", "/users/*/follow", lambda: reader.press(f"Follow: {other.name}"))
    reader.holds(lambda: me.ask(f"/users/{me.me['id']}/following"), "whom the reader follows")
    reader.press("Following")
    reader.press_on(reader.page.locator(".social-press:visible", has_text=other.name))
    reader.sees_screen("User")
    reader.wrote("DELETE", "/users/*/follow", lambda: reader.press(f"Unfollow: {other.name}"))
    reader.press("More options")
    reader.wrote("POST", "/users/*/report", lambda: reader.press("Report"))
    reader.press("More options")
    reader.wrote("DELETE", "/users/*/report", lambda: reader.press("Unreport"))
    reader.press("More options")
    reader.press("Block")
    reader.wrote("POST", "/users/*/block", lambda: reader.press("Block"))
    reader.holds(lambda: me.ask("/users/blocked"), "whom the reader blocked")
    reader.tab("Profile")
    reader.press("Blocked users")
    reader.sees_screen("Blocked")
    reader.wrote("DELETE", "/users/*/block", lambda: reader.press(f"Unblock: {other.name}"))
    reader.holds(lambda: not me.ask("/users/blocked"), "nobody blocked")


def _notices(stage: Stage, me: Account) -> None:
    reader = stage.reader
    for title in ("One", "Two", "Three"):
        stage.backend.hook(f"/_itest/seed_notification/{me.name}", title=title)
    reader.tab("Profile")
    reader.press("Notifications")
    reader.sees_screen("Notifications")
    reader.wrote("POST", "/notifications/*/read", lambda: reader.press("Mark as read: …"))
    reader.wrote("DELETE", "/notifications/*", lambda: reader.press("Delete: …"))
    reader.wrote("POST", "/notifications/read_all", lambda: reader.press("Mark all read"))
    reader.holds(lambda: me.ask("/notifications/unread_count")["count"] == 0, "nothing unread")
    reader.press("Delete all")
    reader.wrote("DELETE", "/notifications", lambda: reader.press("Delete all"))
    reader.holds(lambda: not me.ask("/notifications"), "no notification")


def play(stage: Stage) -> None:
    reader, backend = stage.reader, stage.backend
    other = backend.sign_up("talk_other")
    backend.hook(f"/_itest/whitelist_reviewer/{other.name}")
    me = stage.enter("talk_reader", "whitelist_reviewer")
    film = other.ask("/catalog/search", type="film", language="en", q=FILM)[0]["id"]
    talk = _Talk(other, film)
    other.send("POST", "/comments", talk.about | {"text": _ARABIC})
    other.send("POST", "/comments", talk.about | {"text": "Slow, and lovely."})
    other.send("POST", "/media/reviews", {"text": "A film to sit still for.", "rating": 90}, **talk.about)
    reader.find(FILM)
    reader.sees("Slow, and lovely.")
    _directions(reader)
    reader.fits_a_finger(".talk-face")
    _write(reader, talk)
    _answer(reader, talk)
    _review(reader, talk)
    _people(reader, me, other)
    _notices(stage, me)
