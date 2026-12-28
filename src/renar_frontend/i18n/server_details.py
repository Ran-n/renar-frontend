#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:39:28.077891
Revised: 2026/12/28 06:59:50.782283

The error details the backend (renar-backend) can send to the app, in its own
English words. api_error_message (views/ui.py) shows them through
i18n/server_text.py: a detail listed here is shown as `_(detail)`, so each one is
a key in every translation table; a technical one is shown in the plainer words of
SERVER_DETAIL_ALIASES; one with a value in it (a count, a date) matches one of
SERVER_DETAIL_PATTERNS. tests/test_server_details.py checks every table, and
checks these lists against a renar-backend checkout next to this repository when
there is one. Details only the admin panel or a server task shows are not here,
and a detail found in none of the lists is shown as the generic error line.
"""

import re

SERVER_DETAILS = (
    "`from` must not be after `to`",
    "A book has no artwork",
    "A book has no credits",
    "A book has no seasons",
    "A book has no stills",
    "An invite code is required to register",
    "Incorrect code",
    "Invalid invite code",
    "Invite code has been fully used",
    "Invite code has expired",
    "No confirmation is pending",
    "Premium required for this episode label style",
    "Premium required for this progress style",
    "Premium required for this theme",
    "Registration is currently closed",
    "Username or email already taken",
    "You must accept the Terms of Service",
    "A show needs a season and an episode",
    "Adaptations are unavailable right now",
    "Admin panel not configured: grant an account a role with `uv run admin-grant <username> admin`",
    "Already verified",
    "An account with a role must keep its authenticator",
    "An authenticator is already on for this account",
    "An export is already in progress",
    "Could not read that image file",
    "Current password is incorrect",
    "Email already confirmed",
    "Email already taken",
    "Entry is already linked to a catalog title",
    "Incorrect username or password",
    "Invalid admin API token",
    "Invalid or expired token",
    "item_ids must contain every item in this list exactly once",
    "Mark this episode watched before rewatching it",
    "Mark this title as finished before rewatching it",
    "No book with that ISBN",
    "No export ready for this account",
    "No ranking metrics configured",
    "Not a catalog picture",
    "Not a valid ISBN",
    "Not authenticated",
    "Not found",
    "Not on the reviewer whitelist",
    "Only a book has editions",
    "Only a series has seasons",
    "Only a series has stills",
    "Only a TV show has episodes",
    "Only a TV show has seasons",
    "Parent comment is not in this thread",
    "Parent comment not found",
    "Premium required for background image",
    "Premium subscription required",
    "Profile style is currently disabled",
    "Provide title_id, or media_type and title",
    "Ranking is currently disabled",
    "This premium feature is currently disabled",
    "Reply nesting limit reached",
    "Request body too large",
    "Rewatch event not found",
    "season and episode must be given together",
    "Session expired",
    "Start the authenticator set-up again",
    "Streaming services are unavailable right now",
    "That edition belongs to another book",
    "That image is too large",
    "That title is not a catalog match for this entry",
    "That title is of another media type",
    "The book catalog is unavailable",
    "The film catalog is not configured",
    "The film catalog is unavailable",
    "The image catalog is unavailable",
    "The import could not be started. Please try again shortly.",
    "The server is busy, please try again",
    "This account has been banned",
    "This account has no authenticator",
    "This account is suspended",
    "This export is from an older version of Renar and can't be imported",
    "This sign-in has expired; sign in again",
    "Title already in this list",
    "Too many failed sign-in attempts. Please try again later.",
    "Too many imports running right now. Please try again shortly.",
    "Too many new images",
    "Too many open event streams",
    "Too many resend requests. Please wait before trying again.",
    "Try again",
    "Turnstile is not configured",
    "Unknown confirmation purpose",
    "Unrecognized export file",
    "User not found",
    "Username already taken",
    "Username must not contain @",
    "Username must not contain invisible or control characters",
    "Username must not mix alphabets, such as Latin with Cyrillic or Greek",
    "Verification requests are currently disabled",
    "Watch every aired episode of this season before rating it",
    "Wrong authenticator code",
    "You already saved this title",
    "You can't block yourself",
    "You can't report your own comment",
    "You can't report your own review",
    "You can't report yourself",
    "You cannot follow yourself",
    "This account no longer exists.",
    "This file has too many titles to import: 100,000 is the most.",
    "This file has too many comments to import: 20,000 is the most.",
    "The import took too long and was stopped. What it had imported by then is kept.",
    "The upload took too long. Please try again on a faster connection.",
    "This file is damaged and can't be read.",
    "This file is damaged: it holds the same file twice.",
    "Temporary server error, please retry",
    "A value in the request is out of range or otherwise unstorable for its field",
)

# Details the backend sends that the app never shows as text: a code it
# reacts to itself, and the results of server tasks (admin panel only).
NOT_SHOWN = (
    "authenticator_required",
    "code_required",
    "email_not_confirmed",
    "check failed, see server logs",
    "cleanup failed, see server logs",
    "purge failed, see server logs",
    "run failed, see server logs",
    "resync failed, see server logs",
    "retry failed, see server logs",
    "sync failed, see server logs",
    # A request the app always builds right (a dated watch carries its offset): a bug if it is ever sent, so the
    # generic error line is shown and the detail is logged.
    "watched_at needs a time zone",
    # A PATCH that nulls a field: the app never sends null for these (each update sets a value), so the backend
    # refuses it only for a bug. A pydantic message names the field it came from.
    "isbn must not be explicitly null",
    "status: status must not be explicitly null",
    "title_id: title_id must not be explicitly null",
    "episodes_watched: episodes_watched must not be explicitly null",
    "pages_read: pages_read must not be explicitly null",
    "is_favorite: is_favorite must not be explicitly null",
    # The app sends only its five language codes (i18n.LANGUAGES) on GET /media and GET /diary.
    "lang: String should match pattern '^(en|gl|pt|es|eo)$'",
)

# Details whose own words aren't for a reader (a field name, a server clock, a dash where the app writes a full stop):
# the line the app shows instead, a key in every translation table.
SERVER_DETAIL_ALIASES = {
    "Email already confirmed — use the profile email-change flow instead": (
        "Your email is already confirmed. Change it from your profile"
    ),
    "Session expired — reload the register page": "Session expired. Reload the register page",
    "That title was just linked by another request — refresh and try again": (
        "That title was just linked by another request. Refresh and try again"
    ),
    "You already reviewed this title — edit your existing review instead": (
        "You already reviewed this title. Edit your existing review instead"
    ),
    "Human verification failed — please try again": "We couldn't verify that you're human. Please try again",
    "Code has expired — request a new one": "That code has expired. Request a new one",
    "Too many attempts — request a new code": "Too many attempts. Request a new code",
    "This account has been banned.": "This account has been banned",
    "Import was interrupted by a server restart. Please re-run it.": (
        "The server restarted during the import. Please start it again."
    ),
    "Not Found": "Not found",
    "Too many requests": "Too many requests. Please wait a moment and try again.",
    "username or email already taken": "Username or email already taken",
    "watched_at is before 1900": "That date is before 1900",
    "watched_at is more than 5 minutes ahead of the server": "That date is in the future",
    "a rewatch can't be before its first watch": "A rewatch can't be before the first watch",
    "a first watch can't be later than one of its rewatches": "The first watch can't be after a rewatch",
    "File too large": "That file is too large to import.",
    "This file is too large to import.": "That file is too large to import.",
    "An import is already running": "Another import is still running. Try again when it has finished.",
    "No rewatch to undo": "There is no rewatch to undo.",
    "a film or book thread has no season or episode": "Films and books have no seasons or episodes.",
    "You already have this title tracked in your library under that catalog match": (
        "This title is already in your library. Refresh and try again."
    ),
}

# Details with a value in them: (the whole detail, the key shown). The key's `{name}` fields are filled from the
# pattern's groups of the same name; a key with no field drops the value (an English countdown, say).
SERVER_DETAIL_PATTERNS = (
    (re.compile(r"A list holds at most (?P<max>\d+) titles"), "A list holds at most {max} titles"),
    (
        re.compile(r"S(?P<season>\d+)E(?P<episode>\d+) has not aired yet \(air date: (?P<date>[^)]*)\)"),
        "S{season}E{episode} has not aired yet (air date: {date})",
    ),
    (
        re.compile(r"You already have a ready export\. You can request a new one .+\."),
        "You already have a ready export. You can request a new one later.",
    ),
    (
        re.compile(r"This looks like a (?P<found>.+) export, not (?P<claimed>.+)\."),
        "This looks like a {found} export, not {claimed}.",
    ),
    # A refused form field, as api_client._validation_detail words it: `<field>: <pydantic's message>`.
    (
        re.compile(r"(?:new_)?password: String should have at least (?P<n>\d+) characters?"),
        "The password must have at least {n} characters",
    ),
    (
        re.compile(
            r"(?:new_)?password: (?:String should have at most \d+ characters?|Password must be at most \d+ bytes)"
        ),
        "That password is too long",
    ),
    (
        re.compile(r"username: String should have at least (?P<n>\d+) characters?"),
        "The username must have at least {n} characters",
    ),
    (
        re.compile(r"username: String should have at most (?P<n>\d+) characters?"),
        "The username must have at most {n} characters",
    ),
    (
        re.compile(r"notes: String should have at most (?P<n>\d+) characters?"),
        "Notes can have at most {n} characters",
    ),
    (
        re.compile(r"(?:new_)?email: value is not a valid email address.*", re.DOTALL),
        "That e-mail address is not valid",
    ),
    # A relink that finds the entry's title already in the library (the duplicate's title is quoted by repr).
    (
        re.compile(
            r"You already have (?P<title>.+) tracked in your library under that catalog match — remove one of the two "
            r"duplicate entries instead of relinking\."
        ),
        "You already have {title} in your library under that catalog match. "
        "Remove one of the two duplicate entries instead.",
    ),
)
