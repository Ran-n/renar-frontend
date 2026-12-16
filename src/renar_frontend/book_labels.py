#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:03:50.917025
Revised: 2026/12/14 19:14:23.564714



Reading wording (TODO 63): a book's status words ("Want to read", "Reading"),
the feed verbs ("is reading"), its kind label and its page line. Films and
shows keep their words in media_labels.py, which delegates here for books.
"""

from collections.abc import Callable, Mapping

BOOK = "book"

_BOOK_LABELS = {
    "want_to_watch": "Want to read",
    "watching": "Reading",
    "paused": "Paused",
    "completed": "Read",
    "dropped": "Dropped",
}

_BOOK_VERBS = {
    "want_to_watch": "wants to read",
    "watching": "is reading",
    "paused": "paused",
    "completed": "finished reading",
    "dropped": "dropped",
}

_KIND_LABELS = {"film": "Film", "tv_show": "TV Show", BOOK: "Book"}


def book_status_label(status: str) -> str:
    return _BOOK_LABELS.get(status, status)


def book_status_verb(status: str) -> str:
    return _BOOK_VERBS.get(status, status)


def kind_label(media_type: str | None) -> str:
    """The kind a title page names it by: Film, TV Show or Book."""
    return _KIND_LABELS.get(media_type or "film", "Film")


def page_line(entry: Mapping, translate: Callable[[str], str]) -> str | None:
    """ "Page 50 of 500", "Page 50" with no known total, None before the first page.
    The total is the entry's pages_total."""
    pages = entry.get("pages_read") or 0
    total = entry.get("pages_total")
    if not pages:
        return None
    if total:
        return translate("Page {n} of {total}").format(n=pages, total=total)
    return translate("Page {n}").format(n=pages)


def library_page_label(entry: Mapping, translate: Callable[[str], str]) -> str | None:
    """The short page line of a library row: "p. 50/500", or "Page 50" with no total."""
    pages = entry.get("pages_read") or 0
    total = entry.get("pages_total")
    if not pages:
        return None
    if total:
        return translate("p. {n}/{total}").format(n=pages, total=total)
    return translate("Page {n}").format(n=pages)


def progress_fraction(entry: Mapping) -> float | None:
    """A book's reading as a fraction of its known length, capped at 1; None without a total."""
    percent = progress_percent(entry.get("pages_read") or 0, entry.get("pages_total"))
    return None if percent is None else percent / 100


def progress_percent(pages_read: int, total: int | None) -> int | None:
    """Pages read as a percentage of the total, capped at 100 (a reader past
    the known total is shown as done, not as more than done). None without a total."""
    if not total:
        return None
    return min(100, round(100 * pages_read / total))


def is_plain_digits(text: str) -> bool:
    """True for a non-empty run of the ASCII digits 0-9 only. `str.isdigit()` also accepts "²" and other digit-like
    characters that `int()` refuses, so every typed number is checked with this instead."""
    return text.isascii() and text.isdigit()


# The app's languages as MARC codes, the form the catalog's editions carry (mirrors the backend's catalog/editions.py).
APP_LANGUAGE_TO_MARC = {"en": "eng", "es": "spa", "gl": "glg", "pt": "por", "eo": "epo"}

# An edition's language in its own name (a proper name, so it isn't translated).
_LANGUAGE_NAMES = {
    "eng": "English",
    "spa": "Español",
    "glg": "Galego",
    "por": "Português",
    "epo": "Esperanto",
    "fra": "Français",
    "deu": "Deutsch",
    "ita": "Italiano",
    "cat": "Català",
}


def marc_language(app_language: str | None) -> str | None:
    return APP_LANGUAGE_TO_MARC.get(app_language or "")


def language_name(code: str | None) -> str:
    """An edition's language as its own speakers name it; the MARC code itself when unknown."""
    if not code:
        return ""
    return _LANGUAGE_NAMES.get(code, code)


def pages_text(count: int, _) -> str:
    """'1 page' at exactly one page, else the plural."""
    if count == 1:
        return _("{n} page").format(n=count)
    return _("{n} pages").format(n=count)


def edition_details(edition: Mapping, translate: Callable[[str], str]) -> str:
    """ "Minotaur 2002 · 576 pages"-style facts of an edition, the parts it has joined with " · "."""
    parts = [edition.get("publisher"), str(edition["publish_year"]) if edition.get("publish_year") else None]
    if edition.get("page_count"):
        parts.append(pages_text(edition["page_count"], translate))
    return " · ".join(part for part in parts if part)


def edition_line(entry: Mapping, translate: Callable[[str], str]) -> str:
    """The book page's edition line: the chosen edition's facts, or the reader's own page count when set."""
    edition = entry.get("edition") or {}
    details = edition_details(edition, translate) if edition else ""
    if entry.get("edition_pages"):
        count = entry["edition_pages"]
        mine = translate("1 page (your count)" if count == 1 else "{n} pages (your count)").format(n=count)
        details = f"{details} · {mine}" if details else mine
    return translate("Edition: {details}").format(details=details) if details else translate("Choose your edition")


def edition_tag(entry: Mapping) -> str | None:
    """The small tag beside the edition: "Guessed" for the app's guess, "Scanned" for an ISBN; none when picked."""
    return {"guess": "Guessed", "isbn": "Scanned"}.get(entry.get("edition_source") or "")
