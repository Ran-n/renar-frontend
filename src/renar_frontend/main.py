#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.533416
Revised: 2026/12/23 18:53:43.417939

Renar frontend — Flet app (desktop, web and mobile).
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B41 lands.

import asyncio
import atexit
import importlib
import logging
import os
import secrets
import threading
import time
import warnings
from collections.abc import MutableMapping
from dataclasses import dataclass
from enum import Enum

from dotenv import find_dotenv, load_dotenv

import async_logging

# Not logging.basicConfig(): that formats and writes on the calling thread, and
# an error's traceback logged from the UI loop held the whole app for seconds.
async_logging.configure(logging.INFO, "%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx logs one INFO line per request — hundreds during poster fetching
logging.getLogger("httpx").setLevel(logging.WARNING)
_log = logging.getLogger(__name__)

# Real environment variables win over .env values (load_dotenv does
# not override existing vars), so one-off runs can still do
# RENAR_FRONTEND_PORT=9000 flet run. usecwd=True, like launcher.py and
# serve_web.py: a bare find_dotenv() walks the call stack's source files, and
# in a packaged build those are the build machine's paths, missing on the
# phone, so it fails an assertion before the app starts.
load_dotenv(find_dotenv(usecwd=True))


def ensure_upload_secret(environ: MutableMapping[str, str]) -> None:
    """Flet web signs upload URLs with FLET_SECRET_KEY; without one, file
    uploads (profile pictures) fail silently. Random per process is fine: the
    same process signs and verifies. An empty value (a copied `.env` line left
    blank) counts as none, or every signature would use an empty key."""
    if not environ.get("FLET_SECRET_KEY"):
        environ["FLET_SECRET_KEY"] = secrets.token_hex(16)


ensure_upload_secret(os.environ)

# Silence noisy asyncio.iscoroutinefunction deprecation warnings raised
# from within Flet's own internals (not our code) on Python 3.12+.
warnings.filterwarnings(
    "ignore",
    message="'asyncio.iscoroutinefunction' is deprecated",
    category=DeprecationWarning,
)

import flet as ft
import flet_secure_storage as fss
import httpx

import android_restart
import flet_thread_safety
import prewarm
import ui_responsiveness

# Views update the UI from worker threads; Flet only copes with that on its
# own loop. Must run before the first session is created.
flet_thread_safety.install()

# Scroll and drag events must not each trigger a whole-page update.
ui_responsiveness.install()

# Android reopens the app in the process it kept. Must run before ft.run().
android_restart.install()

# Replace flet_web's default favicon/PWA icons/splash with ours on every
# start, so a flet upgrade or fresh venv can't bring the Flet logo back.
# Best effort: a read-only install just keeps the defaults.
try:
    from branding.brand_flet_web import brand

    brand()
except ModuleNotFoundError:
    # Desktop runs install flet-desktop, not flet-web — nothing to brand.
    _log.debug("no flet_web installed: no assets to brand")
except Exception:
    _log.warning("could not brand flet_web assets — Flet defaults stay", exc_info=True)

import app_update
import platform_data
import window_memory
from api_client import (
    ApiClient,
    ApiError,
    build_channel,
    log_api_failure,
    startup_base_url,
    stop_fetch_pool,
    warm_tls,
)
from badge_queue import CARD_ROUTE, CONTEXT_KEY, DETAIL_ROUTE, BadgeQueue
from branding import frame_sets_for, pulsing_logo
from branding.account_theme import apply_account_theme
from branding.themes import (
    Session,
    cached_splash_colors,
    fit_splash_cache,
    load_saved_theme,
    match_signed_out_theme,
    paint_before_first_state,
    splash_colors,
)
from device_region import device_countries
from events_stream import EventsListener
from exit_guard import ExitGuard
from i18n import apply_lang, get_lang, load_saved_lang, set_title_names, title_names_of, tr
from image_disk_cache import init as init_image_disk_cache
from image_disk_cache import stop as stop_image_warmups
from release_channels import server_address_allowed
from secure_removal import remove_secret
from session_exit import wire_session_exit
from session_keys import ACCOUNT_KEY, TOKEN_KEY
from share_files import init as init_share_cards
from update.runtime import UpdateKind, desktop, start_updater, update_kind
from update.schedule import automatic_checks
from update.target import build_target
from views.auth.confirm_code import restore_code_sent
from views.auth.current_account import (
    adopt_saved_account,
    awaits_confirmation,
    forget_account,
    refresh_account,
)
from views.auth.saved_account import read_saved_account
from views.nav import ROUTES as TAB_ROUTES
from views.title.comment_drafts import forget as forget_comment_drafts
from views.ui import confirm_email_notice, handle_401, make_notifier, navigate_safe, sync_own_settings

# Windows: data a 0.27.x build left under "Your Company" moves to Breren before
# the first paint reads the splash cache from there (see platform_data.py).
platform_data.move_old_company_folder()


def _view(module_path: str, attr: str):
    """Import a view module (and call its builder) only once that view is
    actually navigated to, instead of all ~30 view modules eagerly at
    startup. Those imports run during Python's interpreter cold boot — the
    multi-second gap before Flet even connects to Flutter, covered by the
    generic native/startup-screen splash (see launcher.py) — so trimming
    what's imported there shrinks that unbranded gap. importlib caches the
    module after the first call, so repeat navigations to the same route
    don't re-import it."""
    VIEW_MODULES.append(f"views.{module_path}")

    def build(page, api):
        module = importlib.import_module(f"views.{module_path}")
        return getattr(module, attr)(page, api)

    return build


# Server events this session's own writes cause (see ApiClient.wrote_recently).
# `notification_changed` is not one: only the server's episode check sends it.
_OWN_WRITE_EVENTS = frozenset({"library_changed", "comment_changed"})

# The routes that show the data each server event is about.
_EVENT_ROUTES = {
    # a library change moves a title's status, watch dates and next episode
    "library_changed": (
        "/library",
        "/home",
        "/upcoming",
        "/lists",
        "/title",
        "/episode",
        "/stats",
        "/stats/activity",
        "/stats/shows",
        "/stats/ratings",
        "/stats/genres",
        "/stats/ranking",
        "/stats/diary",
    ),
    "notification_changed": ("/notifications",),
    "comment_changed": ("/title", "/episode"),
    "badge_earned": ("/profile",),
}


class WriteEcho(Enum):
    """Whether a data event is the echo of a change this session just made (OWN) or came from elsewhere (OTHER)."""

    OWN = "own"
    OTHER = "other"


def _event_reloads_view(event_type: str, route: str | None, echo: WriteEcho) -> bool:
    """Whether a data event from the server should rebuild the current screen.

    Only on a route that shows that data, and not for the echo of a change
    this session just made: the screen applied that one itself, and rebuilding
    it a second time froze the app after every action.
    """
    if event_type in _OWN_WRITE_EVENTS and echo is WriteEcho.OWN:
        return False
    return route in _EVENT_ROUTES.get(event_type, ())


def _stop_process_work() -> None:
    """Quit of the process: stop what keeps it alive (queued warm-ups, queued
    API calls, the pre-load loop); each finishes its current step on its own.
    The pools are shared by every session of a web server, so a session that
    closes must not stop them: this runs once, at exit."""
    stop_image_warmups()
    prewarm.stop()
    stop_fetch_pool()


def register_process_stops() -> None:
    """Run `_stop_process_work` when the interpreter exits, whichever way it exits."""
    atexit.register(_stop_process_work)


# Registered once per process, at import: `uv run web` (serve_web.py) imports this module and never runs it as
# __main__, so the registration must not wait for the __main__ block.
register_process_stops()


# Every field the backend's update_profile()/premium's update_style()
# publish settings_changed for (see renar-backend's routers/auth.py and
# routers/premium.py) — a snapshot of these is compared across checks so
# *any* of them changing (not just language) rebuilds the visible
# screen, not just the ones with dedicated page state (language,
# show_original_titles).
_RENDERING_FIELDS = (
    "language",
    "theme",
    "show_original_titles",
    "home_hero_enabled",
    "home_progress_style",
    "episode_label_style",
    "avatar",
    "background",
    "ring_color",
    "name_color",
    "home_season_color",
    "home_series_color",
    "countdown_colors",
    "status_colors",
)


# how long after a check the next one may run, unless it is forced
_LANG_CHECK_MIN_INTERVAL_S = 15.0

# The waits before each try to pick up the account after an offline start: about 40 minutes in all, then the
# next screen change does it (see check_remote_settings).
_PICK_UP_DELAYS_S = (5, 15, 30, 60, 120, 300, 300, 300, 300, 300, 300, 300)


class CheckTrigger(Enum):
    """Why a settings check runs: forced by an event, a resume or a save, or scheduled on navigation."""

    FORCED = "forced"
    SCHEDULED = "scheduled"


class ReminderChange(Enum):
    """Whether the e-mail reminder changed on the server since the last check."""

    CHANGED = "changed"
    UNCHANGED = "unchanged"


def _settings_check_due(trigger: CheckTrigger, now: float, state: dict) -> bool:
    """A check runs when forced, or once the minimum interval since the last one has passed.
    The caller has already ruled out a check in flight."""
    return trigger is CheckTrigger.FORCED or now - state["last"] >= _LANG_CHECK_MIN_INTERVAL_S


def _settings_changed(state: dict, snapshot: tuple, reminder: ReminderChange) -> bool:
    """Whether a refresh calls for reloading the screen: a rendering setting differs from the last snapshot this
    session saw (the first check has nothing to compare with), or the e-mail reminder changed on a screen that shows
    it. Records `snapshot` as the one now seen."""
    previous, state["seen"] = state["seen"], snapshot
    return (previous is not None and snapshot != previous) or reminder is ReminderChange.CHANGED


async def _refresh_settings(page: ft.Page, api: ApiClient) -> dict | None:
    """The account as the server has it now, or None when the refresh failed: a 401 signs out, the rest is logged."""
    try:
        return await asyncio.to_thread(refresh_account, page, api)
    except Exception as err:
        if not (isinstance(err, ApiError) and handle_401(page, api, err)):
            log_api_failure(_log, "could not refresh account settings from server")
        return None


async def _apply_account_settings(page: ft.Page, api: ApiClient, user: dict) -> None:
    """The server is the source of truth for the title filter, the theme and the language: apply them."""
    set_title_names(page, title_names_of(user))
    await apply_account_theme(page, user)
    if user["language"] and user["language"] != get_lang(page):
        await apply_lang(page, user["language"], api.user_id)


async def _read_saved_token(storage: fss.SecureStorage) -> str | None:
    """The saved sign-in token. Unreadable storage starts the app signed out
    rather than not starting at all."""
    try:
        return await storage.get(TOKEN_KEY)
    except Exception:
        _log.warning("could not read the saved sign-in token — starting signed out", exc_info=True)
        return None


async def _read_saved_server() -> str | None:
    """The server address saved on this device. Unreadable preferences fall
    back to the built-in default."""
    try:
        return await ft.SharedPreferences().get("renar.server")
    except Exception:
        _log.warning("could not read the saved server address — using the default", exc_info=True)
        return None


def _open_first_screen(page: ft.Page, user: dict) -> None:
    """The screen a signed-in account starts on: the welcome tour until it has been seen, then home or library."""
    if user.get("has_seen_welcome", False):
        page.navigate("/home" if user.get("home_on_launch", True) else "/library")
    else:
        page.navigate("/welcome")


async def _restore_saved_session(page: ft.Page, api: ApiClient, saved: str, *, storage: fss.SecureStorage) -> bool:
    """Restore the saved sign-in and open the first screen. True when the
    account is back (the caller stops there); False when the sign-in screen must
    show. An unreachable server, or a server error (5xx), opens the first screen only when the account
    answer kept on this device is there (see _restore_offline)."""
    api.token = saved
    try:
        user = await asyncio.to_thread(refresh_account, page, api)
        # server is the source of truth for language — it follows the
        # account across devices, unlike shared_preferences
        await _apply_account_settings(page, api, user)
        _open_first_screen(page, user)
        return True
    except httpx.TransportError:
        # network/DNS/timeout — the token itself may still be valid, so it is
        # kept: the next start restores it
        log_api_failure(_log, "could not restore saved session — server unreachable")
        return await _restore_offline(page, api, storage)
    except Exception as err:
        if isinstance(err, ApiError) and err.status_code >= 500:
            # a server error, a proxy's 502, 503 or 504 included: the server is down, so the token is kept
            log_api_failure(_log, "could not restore saved session (server error %s)", err.status_code)
            return await _restore_offline(page, api, storage)
        # refused or broken: the sign-in screen must not send this token
        api.token = None
        await _drop_refused_session(page, storage, err)
        return False


async def _restore_offline(page: ft.Page, api: ApiClient, storage: fss.SecureStorage) -> bool:
    """The server can't be reached at start. The account answer kept for this sign-in opens the usual first screen,
    with the notice. Without one the sign-in screen shows the notice, and the token is kept."""
    user = await read_saved_account(storage, api.token)
    if user is None:
        make_notifier(page)(tr(page)("Cannot reach server"), error=True)
        return False
    api.user_id = user["id"]
    adopt_saved_account(page, user, api.token)
    await _apply_account_settings(page, api, user)
    sync_own_settings(page, user)  # the snapshot of what is on screen: the echo of the next check compares equal
    _open_first_screen(page, user)
    make_notifier(page)(tr(page)("Cannot reach server"), error=True)
    page.run_task(_pick_up_account, page, api, user)
    return True


def _rendering_changed(before: dict, after: dict) -> bool:
    return any(before.get(f) != after.get(f) for f in _RENDERING_FIELDS)


async def _pick_up_account(page: ft.Page, api: ApiClient, offline: dict) -> None:
    """After an offline start: asks the server for the account until one answers, with a bounded backoff, then
    applies what changed since the kept answer. A sign-out or another sign-in ends it at once; the session's task
    tracking cancels it when the session closes."""
    token = api.token
    for delay in _PICK_UP_DELAYS_S:
        await asyncio.sleep(delay)
        if api.token != token:
            return
        user = await _refresh_settings(page, api)
        if api.token != token:
            return
        if user is not None:
            await _apply_account_settings(page, api, user)
            if _rendering_changed(offline, user):
                page.reload_views()
            return
    _log.info("the server did not answer in time — the account is picked up at the next screen change")


async def _forget_stored(storage: fss.SecureStorage, key: str) -> None:
    """Removes `key` from secure storage. A failure is logged with its traceback and the start goes on to the sign-in
    screen, which must still show."""
    try:
        await storage.remove(key)
    except Exception:
        _log.warning("could not remove %s from secure storage — carrying on", key, exc_info=True)


async def _drop_refused_session(page: ft.Page, storage: fss.SecureStorage, err: Exception) -> None:
    """A saved session the server would not restore. A 401 means the token is
    dead and is forgotten; a ban or rate limit keeps it (the user only has to
    wait); anything else is logged with its traceback."""
    if not isinstance(err, ApiError):
        log_api_failure(_log, "could not restore saved session")
    elif err.status_code == 401:
        _log.info("saved session token is no longer valid — clearing it")
        await _forget_stored(storage, TOKEN_KEY)
        await _forget_stored(storage, ACCOUNT_KEY)
    elif err.status_code in (403, 429):
        # IP-level block (ban/rate-limit), not a bad token — the token stays
        # valid, so don't clear it; the user just needs to wait it out.
        _log.info("could not restore saved session — %s: %s", err.status_code, err.detail)
        make_notifier(page)(
            tr(page)("Too many attempts — please wait a moment and try again")
            if err.status_code == 429
            else tr(page)("Access blocked — contact support if this persists"),
            error=True,
        )
    else:
        log_api_failure(_log, "could not restore saved session (server error %s)", err.status_code)


# Screens the first signed-in one replaces, so Back can't return to them. None
# is the splash; "/" is the blank view Flet itself starts with, still there on
# phones, where nothing of ours is painted before the first screen.
_NOT_IN_HISTORY = (
    None,
    "/",
    "/login",
    "/register",
    "/confirm-email",
    "/welcome",
    "/login/code",
    "/login/authenticator",
)

# Every module `_view` registers, for prewarm.py.
VIEW_MODULES: list[str] = []

# How long after startup the background import begins: the first screen gets to
# paint first.
_PREWARM_DELAY_S = 3.0

# The HTTPS certificates load once per process, here on a thread, so neither
# the first screen nor a new web visitor waits for them (api_client._tls_context).
threading.Thread(target=warm_tls, name="tls-warm", daemon=True).start()


async def prewarm_views(page: ft.Page) -> None:
    """Load every screen in the background once the app is up (see prewarm.py):
    the cold boot stays fast, and no first visit to a screen holds the UI loop.
    On web the server has already started it (serve_web.py)."""
    await asyncio.sleep(_PREWARM_DELAY_S)
    await asyncio.to_thread(prewarm.load_screens, VIEW_MODULES, frame_sets_for(page))


login_view = _view("auth.auth_views", "login_view")
register_view = _view("auth.auth_views", "register_view")
confirm_email_view = _view("auth.confirm_email_view", "confirm_email_view")
authenticator_code_view = _view("auth.authenticator_views", "code_view")
authenticator_setup_view = _view("auth.authenticator_views", "setup_view")
security_view = _view("profile.security_view", "security_view")
welcome_view = _view("auth.welcome_view", "welcome_view")
home_view = _view("home.home_view", "home_view")
library_view = _view("library.library_view", "library_view")
lists_view = _view("library.lists_view", "lists_view")
list_detail_view = _view("library.lists_view", "list_detail_view")
explore_view = _view("home.explore_view", "explore_view")
upcoming_view = _view("home.upcoming_view", "upcoming_view")
social_view = _view("social.social_view", "social_view")
stats_view = _view("stats.stats_view", "stats_view")
ranking_view = _view("stats.ranking_view", "ranking_view")
stats_activity_view = _view("stats.stats_activity_view", "stats_activity_view")
stats_shows_view = _view("stats.stats_shows_view", "stats_shows_view")
stats_ratings_view = _view("stats.stats_ratings_view", "stats_ratings_view")
stats_genres_view = _view("stats.stats_genres_view", "stats_genres_view")
diary_view = _view("stats.diary_view", "diary_view")
profile_view = _view("profile.profile_view", "profile_view")
title_view = _view("title.title_view", "title_view")
episode_view = _view("title.episode_view", "episode_view")
notifications_view = _view("social.notifications_view", "notifications_view")
user_profile_view = _view("profile.user_profile_view", "user_profile_view")
edit_profile_view = _view("profile.edit_profile_view", "edit_profile_view")
premium_view = _view("premium.premium_view", "premium_view")
home_progress_style_view = _view("home.home_progress_style_view", "home_progress_style_view")
episode_label_style_view = _view("home.episode_label_style_view", "episode_label_style_view")
appearance_colors_view = _view("profile.appearance_colors_view", "appearance_colors_view")
custom_themes_view = _view("profile.custom_themes_view", "custom_themes_view")
custom_theme_builder_view = _view("profile.custom_theme_builder_view", "custom_theme_builder_view")
import_view = _view("profile.import_view", "import_view")
export_data_view = _view("profile.export_data_view", "export_data_view")
about_view = _view("profile.about_view", "about_view")
badge_card_view = _view("profile.badge_card_view", "badge_card_view")
badge_detail_view = _view("profile.badge_detail_view", "badge_detail_view")
blocked_users_view = _view("profile.blocked_users_view", "blocked_users_view")
legal_view = _view("profile.legal_view", "legal_view")
license_view = _view("profile.license_view", "license_view")
third_party_licenses_view = _view("profile.third_party_licenses_view", "third_party_licenses_view")


_UPDATE_ANNOUNCED_KEY = "update_announced_version"


async def _announced_version(prefs: ft.SharedPreferences) -> str | None:
    """The version whose banner was closed. Unreadable preferences are logged and the banner is shown, so the
    update check still reaches the user."""
    try:
        return await prefs.get(_UPDATE_ANNOUNCED_KEY)
    except Exception:
        _log.warning("could not read which update banner was closed — showing it", exc_info=True)
        return None


async def announce_update(page: ft.Page) -> None:
    """Startup update check (sideloaded Android only): drop old downloads,
    then show the bottom update banner until its ✕ is tapped. Closing it is
    remembered per version in SharedPreferences, so a closed banner doesn't
    come back on every launch, but the next version shows it again."""
    ctl = app_update.controller()
    if ctl is None:
        return
    release = await asyncio.to_thread(ctl.check)
    await asyncio.to_thread(ctl.cleanup)
    if release is None:
        return
    prefs = ft.SharedPreferences()
    if await _announced_version(prefs) == release["version"]:
        return

    def remember_dismissed(version: str) -> None:
        page.run_task(prefs.set, _UPDATE_ANNOUNCED_KEY, version)

    from views.update_banner import show_update_banner  # only on the rare start with an update

    show_update_banner(page, make_notifier(page), tr(page), remember_dismissed)


async def announce_desktop_update(page: ft.Page) -> None:
    """Startup desktop check: the banner shows at once (a "not installed" notice from the last run), the automatic
    checks run, and the banner follows every change after that."""
    updater = desktop()
    if updater is None:
        return
    from views.update_desktop import Ui  # imports Flet controls; only on a desktop build

    ui = Ui(page, make_notifier(page), tr(page))
    updater.subscribe(lambda _snap: page.run_task(_show_desktop_banner, ui, updater))
    await _show_desktop_banner(ui, updater)
    await automatic_checks(updater)


async def _note_countries(page: ft.Page, api: ApiClient) -> None:
    """Beside the start, not in it: the answer is only used once a watch's platform is picked."""
    api.countries = await device_countries(page)


async def _show_desktop_banner(ui, updater) -> None:
    from views.update_desktop_banner import show_desktop_banner  # imports Flet controls; only on a desktop build

    show_desktop_banner(ui, updater)


@dataclass(frozen=True)
class _Splash:
    """The splash as first painted: its view, the bar and the column holding the logo, and the colors it used."""

    view: ft.View
    bar: ft.ProgressBar
    column: ft.Column
    bg: str
    accent: str


def _paints_own_splash(page: ft.Page) -> bool:
    """Whether this build paints its own splash: web and desktop do; a phone app keeps the loading screen it has."""
    return page.web or page.platform not in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)


def _paint_splash(page: ft.Page, cached_splash: dict | None) -> _Splash | None:
    """The branded splash, painted before anything is awaited (see the notes in main). Returns what it painted,
    for _correct_splash, or None on a platform that keeps its own loading screen."""
    if not _paints_own_splash(page):
        return None
    if cached_splash is not None:
        splash_bg, splash_accent = cached_splash["bg"], cached_splash["accent"]
    else:
        splash_bg, splash_accent = splash_colors(page)
    splash_bar = ft.ProgressBar(
        value=None,
        width=130,
        height=3,
        color=splash_accent,
        bgcolor=ft.Colors.with_opacity(0.14, splash_accent),
        year_2023=True,
    )
    splash_column = ft.Column(
        [pulsing_logo(72, page=page), splash_bar],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        tight=True,
    )
    # route=None (not a real route) so route_change's "first authenticated
    # screen after login" branch below recognizes this as a view safe to
    # clear away outright, whichever destination turns out to be first —
    # otherwise a route like "/home" that isn't in TAB_ROUTES would append
    # past this instead of replacing it, leaving it reachable via back.
    splash_view = ft.View(
        route=None,
        controls=[ft.Container(content=splash_column, alignment=ft.Alignment.CENTER, expand=True)],
        bgcolor=splash_bg,
        padding=0,
    )
    page.views.clear()
    page.views.append(splash_view)
    page.update()
    return _Splash(splash_view, splash_bar, splash_column, splash_bg, splash_accent)


def _correct_splash(page: ft.Page, splash: _Splash | None, painted_mode: ft.ThemeMode) -> None:
    """Fixes the splash when the cache was stale or absent: normally a no-op."""
    if splash is None:
        return
    # Correct the splash if the cache was stale or absent — normally a no-op,
    # since the cache was written by the same apply_theme() that just ran on
    # the previous launch. Done in place rather than by rebuilding the View,
    # which would remount the bar and restart its indeterminate sweep: the
    # same "did that just reload?" tell this whole ordering exists to avoid.
    # The mark is only rebuilt when the resolved theme disagrees with what
    # was painted, since that's the one case where the baked-in light/dark
    # variant is now the wrong one — and thanks to pulsing_logo() being
    # phase-locked to the wall clock (see its docstring), even that swap
    # continues the breath instead of restarting it.
    real_bg, real_accent = splash_colors(page)
    if (real_bg, real_accent) != (splash.bg, splash.accent):
        splash.view.bgcolor = real_bg
        splash.bar.color = real_accent
        splash.bar.bgcolor = ft.Colors.with_opacity(0.14, real_accent)
    if (page.theme_mode == ft.ThemeMode.LIGHT) != (painted_mode == ft.ThemeMode.LIGHT):
        splash.column.controls[0] = pulsing_logo(72, page=page)
    page.update()


async def _init_image_caches(page: ft.Page) -> str | None:
    cache_dir = None
    if not page.web:
        # web gets this for free from the browser's own HTTP cache; desktop/
        # mobile need it done ourselves (see image_disk_cache.py)
        try:
            cache_dir = await ft.StoragePaths().get_application_cache_directory()
            init_image_disk_cache(cache_dir)
            init_share_cards(cache_dir)
        except Exception:
            _log.warning(
                "could not resolve image disk cache directory — posters won't survive a restart", exc_info=True
            )
    return cache_dir


async def _apply_saved_server(api: ApiClient, page: ft.Page) -> None:
    # a previously saved server address (phone pointing at the PC) wins. Not
    # on web: there it is this server that would connect to it, whatever
    # address a visitor's browser had saved.
    saved_server = await _read_saved_server()
    if saved_server and not page.web:
        if server_address_allowed(saved_server, build_channel()):
            api.set_base_url(saved_server)
        else:
            _log.warning("dropped a saved plain-http server address: a %s build talks https only", build_channel())
            await _forget_saved_server(page)


async def _forget_saved_server(page: ft.Page) -> None:
    """Delete a plain-http server address saved by an older version, and say so once: the deletion is what stops
    the notice coming back. A failed deletion is logged, and the notice still shows, so the address is never silently
    kept."""
    try:
        await ft.SharedPreferences().remove("renar.server")
    except Exception:
        _log.error(
            "could not delete the saved plain-http server address; it will be ignored again at the next start",
            exc_info=True,
        )
    make_notifier(page)(
        tr(page)("A plain-http server address saved by an older version was removed: this app uses https servers only.")
    )


def _account_routes() -> dict:
    """The routes that show the signed-in screens: home, library, stats and the account pages."""
    return {
        # route_change() builds the signed-out screens itself (the unauthenticated path above), so /login, /register
        # and /confirm-email are looked up here only by reload_views(); every other entry serves route_change and
        # reload_views alike, through build_view()
        "/login": login_view,
        "/register": register_view,
        "/confirm-email": confirm_email_view,
        "/login/code": authenticator_code_view,
        "/login/authenticator": authenticator_setup_view,
        "/welcome": welcome_view,
        "/home": home_view,
        "/library": library_view,
        "/lists": lists_view,
        "/list-detail": list_detail_view,
        "/explore": explore_view,
        "/upcoming": upcoming_view,
        "/social": social_view,
        "/stats": stats_view,
        "/stats/ranking": ranking_view,
        "/stats/activity": stats_activity_view,
        "/stats/shows": stats_shows_view,
        "/stats/ratings": stats_ratings_view,
        "/stats/genres": stats_genres_view,
        "/stats/diary": diary_view,
    }


def _routes() -> dict:
    """The view builder of each route. Looked up at call time, so a test can swap a screen out."""
    return {**_account_routes(), **_settings_routes()}


def _settings_routes() -> dict:
    """The settings, profile and legal routes."""
    return {
        "/profile": profile_view,
        "/title": title_view,
        "/episode": episode_view,
        "/notifications": notifications_view,
        "/user": user_profile_view,
        "/edit-profile": edit_profile_view,
        "/security": security_view,
        "/premium": premium_view,
        "/home-progress-style": home_progress_style_view,
        "/appearance-colors": appearance_colors_view,
        "/episode-label-style": episode_label_style_view,
        "/custom-themes": custom_themes_view,
        "/custom-theme-builder": custom_theme_builder_view,
        "/import": import_view,
        "/export-data": export_data_view,
        "/about": about_view,
        "/legal": legal_view,
        "/license": license_view,
        "/licenses": third_party_licenses_view,
        "/profile/blocked": blocked_users_view,
        "/badge": badge_detail_view,
        CARD_ROUTE: badge_card_view,
    }


# Screens the confirm-email nudge (views/ui.py's confirm_email_notice)
# gets spliced onto: the top-level tabs plus Home, which sits outside
# TAB_ROUTES since it has no nav-bar destination of its own (see
# views/nav.py). Deliberately not every route — a settings sub-screen
# reached via drill-down isn't where a user expects a persistent
# account-level nudge to reappear.
_EMAIL_NOTICE_ROUTES = {"/home", *TAB_ROUTES}


def _theme_session(api: ApiClient, route: str | None) -> Session:
    """The session a screen's theme is chosen for (see branding.themes.match_signed_out_theme): the welcome tour right
    after sign-in or sign-up is signed in, but follows the OS like the signed-out screens."""
    if api.token is None:
        return Session.SIGNED_OUT
    return Session.ONBOARDING if route == "/welcome" else Session.SIGNED_IN


def _start_updater_quietly(kind: UpdateKind, api: ApiClient, cache_dir: str | None) -> None:
    """Start the in-app updater; a failure is logged and start-up goes on without it."""
    try:
        start_updater(kind, api, cache_dir)
    except Exception:
        _log.error("the in-app updater could not start; the app runs without it", exc_info=True)


# Size reason: over the limits until BACKLOG B41 splits it.
async def main(page: ft.Page):  # noqa: C901, PLR0914, PLR0915 until BACKLOG B41 splits it
    page.title = "Renar"

    # Log anything that holds the UI loop long enough to be felt as a freeze.
    ui_responsiveness.watch(asyncio.get_running_loop())

    # Packaged mobile builds run the Flutter client built from the pub-cache
    # copy launcher.py's _patch_loading_page() patches, and that patched
    # screen now stays up for the whole wait rather than only while Flet's
    # isLoading flag is set. There is nothing for a splash here to add: it
    # would be a second, pixel-identical screen replacing the first one
    # mid-wait, and Flet fades a newly-added View in over ~300ms, so the
    # swap plays as the loading screen dissolving and reassembling itself.
    # That is the "it reloads the loading screen at the end" report, measured
    # on-device: ~190ms of empty screen followed by a ~730ms fade-in of a
    # screen identical to the one it replaced. Leaving page.views empty until
    # the real destination is known means the branded screen simply persists
    # and there is exactly one transition, into the app itself.
    #
    # Desktop and web don't get that patch — `flet run` and the web build use
    # a prebuilt client whose loading_page.dart is Flet's own — so there the
    # splash below is still what covers the wait, and skipping it would leave
    # a genuinely blank screen.
    # A phone's browser is web too: `page.platform` says ANDROID/IOS there.
    #
    # Nothing may be awaited before that splash paints. Flet drops its own
    # loading screen the moment the client registers, which happens before
    # this coroutine runs at all — and every `await` here is a round-trip to
    # that same client, not the local call it reads as. So each one awaited
    # *before* the first page.update() is time spent on an empty page. This
    # used to await load_saved_theme/load_saved_lang first, on the assumption
    # that two "local SharedPreferences lookups" couldn't meaningfully delay
    # the paint; they're client round-trips, so they can.
    #
    # Painting first would normally mean painting before the theme is known,
    # and correcting it afterwards is *not* a free fallback: Flutter's
    # MaterialApp animates a theme change, so the correction plays as a
    # ~300ms cross-fade of the whole screen — which looks exactly like the
    # loading screen re-loading itself, the artifact this is here to avoid.
    # (Measured on-device before this cache existed: the Dart screen's
    # Gruvbox #282828 cut to Material's default dark, then faded back up to
    # #282828 over ~330ms.) So the colors come from a small local file the
    # previous run left behind — readable synchronously, unlike the theme
    # itself — and the screen is painted right the first time. Only a
    # first-ever launch has no cache and falls back to the OS brightness.
    # Not on web: there the file sits on the server, so it holds whichever
    # visitor's theme was applied last, not this one's.
    _cached_splash = None if page.web else fit_splash_cache(page, cached_splash_colors())
    # Already painted by before_main (_paint_before_first_state); repeated for a run that reaches main() without it.
    paint_before_first_state(page, _cached_splash)

    # Gets replaced outright by page.navigate() once the real destination is
    # known, so it's never a real View of its own.
    #
    # This has to visually continue launcher.py's _patch_loading_page()
    # screen (Flutter's own placeholder for the gap before this even runs —
    # see its docstring) without a visible seam, since from the user's
    # perspective it's one continuous wait, not two screens: same logo size,
    # same bar position, no status text (matches that screen having none),
    # and indeterminate throughout rather than a fixed value — there is no
    # real fraction-complete to report for either the interpreter cold-boot
    # that screen covers or the saved-session network check this one covers,
    # so a moving-but-not-quantified bar is the honest signal, not a
    # fabricated percentage. year_2023=True opts out of Material 3's newer
    # indicator, which grows its fill in from 0 on every fresh mount (the
    # classic style paints value directly, no such animation) — without it,
    # this bar visibly "restarts" right at the handoff even though
    # launcher.py's screen already had an identical-looking bar on screen.
    #
    # Both colors track the saved theme, matching what launcher.py's
    # _patch_loading_page() screen already resolved to on its own (reading
    # the same SharedPreferences entry directly — see _theme_splash_table()'s
    # docstring). splash_colors() is themes.py's, shared with the cache
    # writer, so the color this paints and the color that gets cached for the
    # next boot can't drift apart.
    splash = _paint_splash(page, _cached_splash)
    # Only now — with something on screen (or, on mobile, with the patched
    # loading screen still up) — read the saved theme and language.
    # apply_theme() sets page.theme/theme_mode/bgcolor/window.icon for the
    # real saved theme (Nord, Dracula, Catppuccin, ...) used by every view
    # from here on.
    painted_mode = page.theme_mode
    await load_saved_theme(page)
    # A saved token means the first screen is most likely a signed-in one.
    # Without this the splash was repainted in the default dark theme before
    # a light sign-in screen, for as long as that screen took to load.
    secure_storage = fss.SecureStorage()
    saved = await _read_saved_token(secure_storage)
    match_signed_out_theme(page, Session.SIGNED_IN if saved else Session.SIGNED_OUT)
    await load_saved_lang(page)

    _correct_splash(page, splash, painted_mode)

    await window_memory.restore(page)

    cache_dir = await _init_image_caches(page)

    # the web app runs in a server process, whose clock isn't the visitor's: it sends none
    api = ApiClient(base_url=startup_base_url(os.environ.get("RENAR_API_URL")), sends_clock=not page.web)
    page.run_task(_note_countries, page, api)

    await _apply_saved_server(api, page)

    # A confirmation code sent on a previous run of the app is still good for
    # up to confirm_email_view's _CODE_TTL_MINUTES.
    await restore_code_sent(page)

    _start_updater_quietly(update_kind(page.platform.value, build_channel(), build_target()), api, cache_dir)

    # The screens are resolved now, while main runs, as the route table always was.
    routes = _routes()

    def build_view(route: str) -> ft.View:
        """Build the View for `route`, splicing in the confirm-email nudge
        for qualifying screens (see _EMAIL_NOTICE_ROUTES above) — the one
        place both route_change and reload_views construct a view, so the
        nudge (and any future screen-independent chrome like it) only needs
        wiring in once instead of separately in every view module."""
        view = routes.get(route, library_view)(page, api)
        if route in _EMAIL_NOTICE_ROUTES:
            # Appended, not prepended: Column/Flex sizing gives the
            # flexible main content "available space minus this notice's
            # height" regardless of which end of the list it's on, so this
            # still shrinks the scrollable area instead of overlapping it —
            # it just lands above the navigation bar instead of below the
            # AppBar. /upcoming's own FAB is anchored inside its own body
            # Stack rather than the Scaffold's floating_action_button slot
            # specifically so it follows this same shrink — see
            # views/home/upcoming_view.py's back_to_today_fab.
            view.controls = [*view.controls, confirm_email_notice(page)]
        return view

    exit_guard = ExitGuard(page)
    seen = {"route": None}  # the last signed-in screen shown

    def around_badge_card(route: str) -> tuple[str, ft.View | None]:
        """The route to show, and its view when the full-screen badge card covered it: that screen is
        kept as it was, with what was being typed in it. The card's own address without a badge to
        celebrate (the browser's Back, or typed) shows a real screen instead."""
        if route == CARD_ROUTE:
            if page.badge_queue.current is not None:
                return route, None
            top = page.views[-1].route if page.views else None
            return (top if top in routes and top != CARD_ROUTE else "/home"), None
        if page.views and page.views[-1].route == CARD_ROUTE:
            page.views.pop()  # the browser's Back leaves it there
        elif seen["route"] != CARD_ROUTE:
            return route, None
        return route, page.views[-1] if page.views and page.views[-1].route == route else None

    def show_signed_out(route: str) -> None:
        page.views.clear()
        signed_out = {
            "/register": register_view,
            "/confirm-email": confirm_email_view,
            "/login/code": authenticator_code_view,
            "/login/authenticator": authenticator_setup_view,
        }
        page.views.append(signed_out.get(route, login_view)(page, api))
        exit_guard.protect()
        page.update()

    def route_change(e: ft.RouteChangeEvent):
        route = page.route
        # before building, so the new screen is built in the right theme —
        # signed-out screens and the welcome tour follow the OS light/dark (see themes.py)
        match_signed_out_theme(page, _theme_session(api, route))
        if api.token is None:
            # /confirm-email is reachable with no token by design: right
            # after register (no login call made yet) and when /auth/login
            # 403s past the grace period (see auth_views.py's do_login) — both
            # need the screen itself, not a bounce to login/register.
            show_signed_out(route)
            return

        route, covered = around_badge_card(route)
        view = covered or build_view(route)
        seen["route"] = route
        if page.views and page.views[-1].route == route:
            # replaying the same screen (e.g. after view_pop navigated here)
            page.views[-1] = view
        elif not page.views or page.views[-1].route in _NOT_IN_HISTORY:
            # first authenticated screen after login — start a fresh history
            # (also leaving /welcome once finished, so back can't return to it)
            page.views.clear()
            page.views.append(view)
        elif route in TAB_ROUTES:
            # switching bottom-nav tabs is lateral, not drill-down — replace
            # the stack instead of pushing onto it. Without this, repeatedly
            # switching tabs (completely normal usage) grows page.views
            # without bound, since every previous view stays fully alive
            # (still mounted, still ticking any of its own background tasks)
            # forever — never popped, since nobody "back"s out of five tabs.
            # Left unbounded for long enough, that's exactly the kind of
            # thing that can make a whole app grind to a halt.
            page.views.clear()
            page.views.append(view)
        else:
            # normal forward navigation — keep history so back can return to it
            page.views.append(view)
        exit_guard.protect()
        page.update()
        if api.token is not None:
            # Start (or no-op if already running) the persistent events
            # listener that pushes settings changes from other sessions —
            # lazily kicked off here since this fires on both the first
            # post-login navigation and every session-restore, without
            # needing a separate hook into the login view.
            events.start(page.run_task)
            page.badge_queue.on_screen(route)
            # Fire-and-forget, throttled: a fallback in case the events
            # stream above is down (proxy/firewall blocking SSE, backend
            # restart) — catches account-setting changes made on another
            # device that the push channel missed. Runs after page.update()
            # so it can never swallow/interrupt the navigation that
            # triggered it — if it ends up applying a new language, it does
            # so as a second, separate re-render of the screen already
            # reached.
            page.run_task(check_remote_settings)

    page.on_route_change = route_change

    def platform_brightness_change(e: ft.ControlEvent):
        # The OS switched light/dark while a signed-out screen or the welcome tour is up: repaint
        # it in place rather than rebuilding, so nothing typed is lost. Set
        # from the event, since Flet doesn't promise the property is already
        # updated when the handler runs. The value is the event's plain data:
        # flet 1.1 documents a PlatformBrightnessChangeEvent but never sends one.
        page.platform_brightness = ft.Brightness(e.data)
        if (api.token is None or page.route == "/welcome") and match_signed_out_theme(
            page, _theme_session(api, page.route)
        ):
            page.update()

    page.on_platform_brightness_change = platform_brightness_change

    def reload_views():
        # Re-render only the screen the user is looking at, in the new language,
        # without moving the navigator: we keep the top View object and swap in
        # freshly built, retranslated content. Screens deeper in the history are
        # rebuilt (and so retranslated) automatically when navigated back to, so
        # there's no need to reload their data now — rebuilding the whole stack
        # would fire every screen's network loads and make the switch feel slow.
        # page.navigate(page.route) can't be used here: Flet reuses the same-route view
        # and skips the retranslated one.
        if not page.views:
            return
        top = page.views[-1]
        fresh = build_view(top.route)
        top.controls = fresh.controls
        top.appbar = fresh.appbar
        top.navigation_bar = fresh.navigation_bar
        top.floating_action_button = fresh.floating_action_button
        top.bottom_appbar = fresh.bottom_appbar
        top.bgcolor = fresh.bgcolor
        page.update()

    page.reload_views = reload_views

    def reopen_route():
        # Flet reuses the view of the route the page is already on, so navigate() can't open a second title from a
        # title (a book's film, a film's book): this stacks a fresh screen for the route, and back returns to the first.
        page.views.append(build_view(page.route))
        page.update()

    page.reopen_route = reopen_route

    # Android's back button: the previous screen, like any app. On the last one
    # left Flet doesn't send this event (see exit_guard.py).
    async def view_pop(e: ft.ViewPopEvent):
        if len(page.views) > 1:
            page.views.pop()
            page.navigate(page.views[-1].route)

    page.on_view_pop = view_pop

    # Pick up account-level settings (language, theme, show_original_titles) changed
    # on another device. The server is the source of truth for these, but
    # they're only read at startup/login by default — a session kept alive
    # elsewhere would otherwise show stale values indefinitely. Throttled
    # since it's triggered on every navigation (see below), not just resume.
    _lang_check = {"last": 0.0, "in_flight": False, "seen": None, "own_saves": 0}

    async def check_remote_settings(trigger: CheckTrigger = CheckTrigger.SCHEDULED):
        if api.token is None or _lang_check["in_flight"]:
            return
        now = time.monotonic()
        if not _settings_check_due(trigger, now, _lang_check):
            return
        _lang_check["in_flight"] = True
        # stamped before the request: a server that is down is retried on the
        # usual interval, not on every navigation
        _lang_check["last"] = now
        reminded = awaits_confirmation(page)
        own_saves = _lang_check["own_saves"]
        try:
            user = await _refresh_settings(page, api)
        finally:
            _lang_check["in_flight"] = False
        if user is None:
            return  # signed out, or the failure is logged
        if _lang_check["own_saves"] != own_saves:
            return  # asked before a pick made here was saved: applying it would undo the pick
        await _apply_account_settings(page, api, user)
        snapshot = tuple(user.get(f) for f in _RENDERING_FIELDS)
        # the address was confirmed, or its change started, on another device
        reminded_now = awaits_confirmation(page) is not reminded and page.route in _EMAIL_NOTICE_ROUTES
        reminder = ReminderChange.CHANGED if reminded_now else ReminderChange.UNCHANGED
        if _settings_changed(_lang_check, snapshot, reminder):
            reload_views()

    def note_own_settings_change(user: dict) -> None:
        """A settings PATCH this session made itself also gets echoed back
        over the SSE stream above (`publish_event` in the backend fans out
        to every open session on the account, this one included — see
        routers/events.py) and picked up here as `settings_changed`. Without
        this, that echo lands in `check_remote_settings` as an apparent
        remote change and `reload_views()`s the current screen out from
        under whatever it's doing — visible as a jarring full reload for
        e.g. home_progress_style_view's optimistic, no-reload color/style
        picks (reliable on mobile since RESUME fires there far more often
        than on desktop, funnelling into the same forced check).
        Call sites that PATCH a `_RENDERING_FIELDS` field and get the fresh
        user back should call this with it, so the snapshot this session
        already knows about is updated before that echo arrives."""
        _lang_check["seen"] = tuple(user.get(f) for f in _RENDERING_FIELDS)
        _lang_check["own_saves"] += 1

    page.note_own_settings_change = note_own_settings_change

    # Primary sync mechanism: a long-lived SSE connection to the backend's
    # `GET /events` (see events_stream.py and renar-backend's
    # routers/events.py). Any other session that changes a rendering-affecting
    # setting causes the backend to push a `settings_changed` event to every
    # open session on the same account, which triggers an immediate
    # (unthrottled) check_remote_settings — no navigation or app-resume needed
    # on the receiving end.
    async def handle_event(event_type: str):
        if event_type == "settings_changed":
            await check_remote_settings(CheckTrigger.FORCED)
            return
        if event_type == "badge_earned":
            page.badge_queue.check()
        if _event_reloads_view(event_type, page.route, WriteEcho.OWN if api.wrote_recently() else WriteEcho.OTHER):
            page.reload_views()

    events = EventsListener(api, handle_event)
    page.badge_queue = BadgeQueue(
        page,
        api,
        open_card=lambda: navigate_safe(page, CARD_ROUTE),
        may_show=lambda route: route not in _NOT_IN_HISTORY and route != DETAIL_ROUTE,  # one badge at a time
    )

    def end_session():
        events.stop()
        page.badge_queue.reset()
        forget_comment_drafts(page)
        page.session.store.set(CONTEXT_KEY, {})  # Back must not show the next account this one's badge
        # the next account's settings are nothing to compare with this one's
        _lang_check.update(last=0.0, seen=None)
        forget_account(page)
        page.run_task(remove_secret, secure_storage, TOKEN_KEY, "sign-in token")

    api.on_logout = end_session
    # a closing tab ends only its own work: the pools and pre-loader serve every other session
    wire_session_exit(page, api, events)

    # Phone unlocked / window refocused: mobile OSes reliably fire RESUME on
    # this; desktop window managers don't always, so this alone isn't enough
    # (see the route_change fallback below).
    async def refresh_lang_on_resume(e: ft.AppLifecycleStateChangeEvent):
        if e.state == ft.AppLifecycleState.RESUME:
            await check_remote_settings(CheckTrigger.FORCED)

    page.on_app_lifecycle_state_change = refresh_lang_on_resume

    if app_update.controller() is not None:
        page.run_task(announce_update, page)  # background: never blocks first paint
    page.run_task(announce_desktop_update, page)  # returns at once on a build without a desktop updater

    page.run_task(prewarm_views, page)

    # restore a previous session so refreshes/restarts don't log the user out
    if saved and await _restore_saved_session(page, api, saved, storage=secure_storage):
        return
    page.navigate("/login")


def _paint_before_first_state(page: ft.Page) -> None:
    """Flet's before_main hook: the provisional theme, from this run's cache, before the first page state (TODO 60)."""
    paint_before_first_state(page, None if page.web else fit_splash_cache(page, cached_splash_colors()))


if __name__ == "__main__":
    app_kwargs = {}
    # In packaged mobile/desktop builds the Flutter host connects over a
    # unix socket (FLET_SERVER_UDS_PATH); an explicit port would make flet
    # open a TCP server instead and the host would never connect.
    if not os.environ.get("FLET_SERVER_UDS_PATH"):
        from local_port import configured_port

        app_kwargs["port"] = int(configured_port())
    ft.run(
        main,
        before_main=_paint_before_first_state,
        assets_dir="assets",
        upload_dir="uploads",
        **app_kwargs,
    )
