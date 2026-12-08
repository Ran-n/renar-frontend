#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/08 18:39:28.077891
Revised: 2026/12/08 23:56:03.117049

The error details the backend (renar-backend) can send to the app, in its own
English words. api_error_message (views/ui.py) shows `_(detail)`, so each one is a
key in every translation table; tests/test_server_details.py checks that, and
checks this list against a renar-backend checkout next to this repository when
there is one. Details only the admin panel or a server task shows are not here.
"""

SERVER_DETAILS = (
    "`from` must not be after `to`",
    "A show needs a season and an episode",
    "Admin panel not configured: grant an account a role with `uv run admin-grant <username> admin`",
    "Already verified",
    "An export is already in progress",
    "An import is already running",
    "Could not reach TMDB",
    "Could not reach TMDB images",
    "Could not read that image file",
    "Current password is incorrect",
    "Email already confirmed",
    "Email already confirmed — use the profile email-change flow instead",
    "Email already taken",
    "Entry is already linked to a catalog title",
    "File too large",
    "Incorrect username or password",
    "Invalid admin API token",
    "Invalid or expired token",
    "item_ids must contain every item in this list exactly once",
    "Mark this episode watched before rewatching it",
    "Mark this title as finished before rewatching it",
    "No export ready for this account",
    "No ranking metrics configured",
    "No rewatch to undo",
    "Not a usable TMDB image URL",
    "Not authenticated",
    "Not found",
    "Not found on TMDB",
    "Not on the reviewer whitelist",
    "Only a TV show has episodes",
    "Only a TV show has seasons",
    "Parent comment is not in this thread",
    "Parent comment not found",
    "Poster not found on TMDB",
    "Premium required for background image",
    "Premium subscription required",
    "Profile style is currently disabled",
    "Provide title for a tmdb_id not seen before",
    "Provide tmdb_id or title",
    "Ranking is currently disabled",
    "Reply nesting limit reached",
    "Request body too large",
    "Rewatch event not found",
    "season and episode must be given together",
    "Session expired",
    "Session expired — reload the register page",
    "Streaming services are unavailable right now",
    "That image is too large",
    "That title was just linked by another request — refresh and try again",
    "The import could not be started. Please try again shortly.",
    "This account has been banned",
    "This account is suspended",
    "Title already in this list",
    "TMDB is not configured — set TMDB_API_KEY in the backend .env",
    "TMDB rejected the API key",
    "TMDB sent an invalid response",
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
    "Verification requests are currently disabled",
    "Watch every aired episode of this season before rating it",
    "You already reviewed this title — edit your existing review instead",
    "You already saved this title",
    "You can't block yourself",
    "You can't report your own comment",
    "You can't report your own review",
    "You can't report yourself",
    "You cannot follow yourself",
)

# Details the backend sends that the app never shows as text: a code it
# reacts to itself, and the results of server tasks (admin panel only).
NOT_SHOWN = (
    "email_not_confirmed",
    "check failed, see server logs",
    "cleanup failed, see server logs",
    "purge failed, see server logs",
    "resync failed, see server logs",
    "retry failed, see server logs",
    "sync failed, see server logs",
)
