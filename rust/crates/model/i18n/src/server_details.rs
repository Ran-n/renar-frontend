//! What the server's error details are shown as. Written by `scripts/texts.py`: change the Flet app's table and run it again.

/// A technical detail, and the text shown for it.
pub static ALIASES: &[(&str, &str)] = &[
    (
        "Email already confirmed — use the profile email-change flow instead",
        "Your email is already confirmed. Change it from your profile",
    ),
    (
        "Session expired — reload the register page",
        "Session expired. Reload the register page",
    ),
    (
        "That title was just linked by another request — refresh and try again",
        "That title was just linked by another request. Refresh and try again",
    ),
    (
        "You already reviewed this title — edit your existing review instead",
        "You already reviewed this title. Edit your existing review instead",
    ),
    (
        "Human verification failed — please try again",
        "We couldn't verify that you're human. Please try again",
    ),
    (
        "Code has expired — request a new one",
        "That code has expired. Request a new one",
    ),
    (
        "Too many attempts — request a new code",
        "Too many attempts. Request a new code",
    ),
    (
        "This account has been banned.",
        "This account has been banned",
    ),
    (
        "Import was interrupted by a server restart. Please re-run it.",
        "The server restarted during the import. Please start it again.",
    ),
    ("Not Found", "Not found"),
    (
        "Too many requests",
        "Too many requests. Please wait a moment and try again.",
    ),
    (
        "username or email already taken",
        "Username or email already taken",
    ),
    ("watched_at is before 1900", "That date is before 1900"),
    (
        "watched_at is more than 5 minutes ahead of the server",
        "That date is in the future",
    ),
    (
        "a rewatch can't be before its first watch",
        "A rewatch can't be before the first watch",
    ),
    (
        "a first watch can't be later than one of its rewatches",
        "The first watch can't be after a rewatch",
    ),
    ("File too large", "That file is too large to import."),
    (
        "This file is too large to import.",
        "That file is too large to import.",
    ),
    (
        "An import is already running",
        "Another import is still running. Try again when it has finished.",
    ),
    ("No rewatch to undo", "There is no rewatch to undo."),
    (
        "a film or book thread has no season or episode",
        "Films and books have no seasons or episodes.",
    ),
    (
        "You already have this title tracked in your library under that catalog match",
        "This title is already in your library. Refresh and try again.",
    ),
];

/// A whole detail with values in it, and the text its named groups fill.
pub static PATTERNS: &[(&str, &str)] = &[
    (
        "A list holds at most (?P<max>\\d+) titles",
        "A list holds at most {max} titles",
    ),
    (
        "S(?P<season>\\d+)E(?P<episode>\\d+) has not aired yet \\(air date: (?P<date>[^)]*)\\)",
        "S{season}E{episode} has not aired yet (air date: {date})",
    ),
    (
        "You already have a ready export\\. You can request a new one .+\\.",
        "You already have a ready export. You can request a new one later.",
    ),
    (
        "This looks like a (?P<found>.+) export, not (?P<claimed>.+)\\.",
        "This looks like a {found} export, not {claimed}.",
    ),
    (
        "(?:new_)?password: String should have at least (?P<n>\\d+) characters?",
        "The password must have at least {n} characters",
    ),
    (
        "(?:new_)?password: (?:String should have at most \\d+ characters?|Password must be at most \\d+ bytes)",
        "That password is too long",
    ),
    (
        "username: String should have at least (?P<n>\\d+) characters?",
        "The username must have at least {n} characters",
    ),
    (
        "username: String should have at most (?P<n>\\d+) characters?",
        "The username must have at most {n} characters",
    ),
    (
        "notes: String should have at most (?P<n>\\d+) characters?",
        "Notes can have at most {n} characters",
    ),
    (
        "(?s)(?:new_)?email: value is not a valid email address.*",
        "That e-mail address is not valid",
    ),
    (
        "You already have (?P<title>.+) tracked in your library under that catalog match — remove one of the two duplicate entries instead of relinking\\.",
        "You already have {title} in your library under that catalog match. Remove one of the two duplicate entries instead.",
    ),
];
