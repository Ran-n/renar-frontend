#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.533416
Revised: 2026/08/10 16:04:20.833917

Renar frontend — Flet app (desktop, web and mobile).
"""

import asyncio
import importlib
import logging
import os
import secrets
import threading
import time
import warnings

from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
# httpx logs one INFO line per request — hundreds during poster fetching
logging.getLogger("httpx").setLevel(logging.WARNING)
_log = logging.getLogger(__name__)

# Real environment variables win over .env values (load_dotenv does
# not override existing vars), so one-off runs can still do
# RENAR_FRONTEND_PORT=9000 flet run.
load_dotenv()

# Flet web signs upload URLs with this; without it, file uploads
# (profile pictures) fail silently. Random per process is fine —
# the same process signs and verifies.
os.environ.setdefault("FLET_SECRET_KEY", secrets.token_hex(16))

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

# Replace flet_web's default favicon/PWA icons/splash with ours on every
# start, so a flet upgrade or fresh venv can't bring the Flet logo back.
# Best effort: a read-only install just keeps the defaults.
try:
    from branding.brand_flet_web import brand

    brand()
except ModuleNotFoundError:
    # Desktop runs install flet-desktop, not flet-web — nothing to brand.
    pass
except Exception:
    _log.warning("could not brand flet_web assets — Flet defaults stay", exc_info=True)

from api_client import ApiClient, ApiError, configured_base_url, log_api_failure
from branding import pulsing_logo
from branding.themes import accents, load_saved_theme
from i18n import apply_lang, get_lang, load_saved_lang, set_show_original_titles, tr
from image_disk_cache import init as init_image_disk_cache
from views.nav import ROUTES as TAB_ROUTES
from views.ui import confirm_email_notice, make_notifier, set_email_confirm_pending


def _view(module_path: str, attr: str):
    """Import a view module (and call its builder) only once that view is
    actually navigated to, instead of all ~30 view modules eagerly at
    startup. Those imports run during Python's interpreter cold boot — the
    multi-second gap before Flet even connects to Flutter, covered by the
    generic native/startup-screen splash (see launcher.py) — so trimming
    what's imported there shrinks that unbranded gap. importlib caches the
    module after the first call, so repeat navigations to the same route
    don't re-import it."""

    def build(page, api):
        module = importlib.import_module(f"views.{module_path}")
        return getattr(module, attr)(page, api)

    return build


login_view = _view("auth.auth_views", "login_view")
register_view = _view("auth.auth_views", "register_view")
confirm_email_view = _view("auth.confirm_email_view", "confirm_email_view")
welcome_view = _view("auth.welcome_view", "welcome_view")
home_view = _view("home.home_view", "home_view")
library_view = _view("library.library_view", "library_view")
explore_view = _view("home.explore_view", "explore_view")
upcoming_view = _view("home.upcoming_view", "upcoming_view")
social_view = _view("social.social_view", "social_view")
stats_view = _view("stats.stats_view", "stats_view")
ranking_view = _view("stats.ranking_view", "ranking_view")
stats_activity_view = _view("stats.stats_activity_view", "stats_activity_view")
stats_shows_view = _view("stats.stats_shows_view", "stats_shows_view")
stats_ratings_view = _view("stats.stats_ratings_view", "stats_ratings_view")
stats_genres_view = _view("stats.stats_genres_view", "stats_genres_view")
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


async def main(page: ft.Page):
    page.title = "Renar"

    # load_saved_theme -> apply_theme sets page.theme/page.theme_mode/
    # page.bgcolor/page.window.icon for the real saved theme (Nord, Dracula,
    # Catppuccin, ...), used by every view from here on — including the
    # splash below, which reads them back immediately rather than falling
    # back to a generic look. Loaded before that splash paints (not guessed
    # from page.platform_brightness) so the hand-off renders in the actual
    # saved theme from the very first frame Python controls. Both reads are
    # local SharedPreferences lookups, not network calls, so this doesn't
    # meaningfully delay the first paint below.
    await load_saved_theme(page)
    await load_saved_lang(page)

    # Paint something the instant those two fast, local reads finish —
    # otherwise Flutter has nothing to show past its own native splash (a
    # static image; see flutter_native_splash's color/color_dark in
    # pyproject.toml) until session-restore finishes below. Gets replaced
    # outright by page.navigate() once the real destination is known, so
    # it's never a real View of its own.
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
    # Both colors come from the real saved theme, matching what
    # launcher.py's _patch_loading_page() screen already resolved to on its
    # own (reading the same SharedPreferences entry directly — see
    # _theme_splash_table()'s docstring): bg falls back to Material's own
    # "no seed" default when the theme has none of its own (built-in seed-
    # only themes, and every custom theme — see apply_custom_theme's
    # page.bgcolor = None), same literal fallback launcher.py's
    # _LOADING_PAGE_BG_LIGHT/DARK use. The bar's accent deliberately uses
    # accents()'s "yellow" role rather than ft.Colors.PRIMARY — Dart can't
    # reproduce Material's HCT-derived primary from a seed color without
    # running that algorithm itself, but every theme's literal "yellow"
    # hex is something both sides can render identically, so that's the
    # color that stays exactly in sync across the hand-off instead of the
    # (prettier, but Dart-unreproducible) true primary.
    splash_bg = page.bgcolor or ("#fffbfe" if page.theme_mode == ft.ThemeMode.LIGHT else "#141218")
    splash_accent = accents(page).get("yellow") or ft.Colors.PRIMARY
    splash_bar = ft.ProgressBar(
        value=None,
        width=130,
        height=3,
        color=splash_accent,
        bgcolor=ft.Colors.with_opacity(0.14, splash_accent),
        year_2023=True,
    )
    # route=None (not a real route) so route_change's "first authenticated
    # screen after login" branch below recognizes this as a view safe to
    # clear away outright, whichever destination turns out to be first —
    # otherwise a route like "/home" that isn't in TAB_ROUTES would append
    # past this instead of replacing it, leaving it reachable via back.
    page.views.clear()
    page.views.append(
        ft.View(
            route=None,
            controls=[
                ft.Container(
                    content=ft.Column(
                        [pulsing_logo(72, page=page), splash_bar],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                        tight=True,
                    ),
                    alignment=ft.Alignment.CENTER,
                    expand=True,
                )
            ],
            bgcolor=splash_bg,
            padding=0,
        )
    )
    page.update()

    page.window.width = 480
    page.window.height = 850

    if not page.web:
        # web gets this for free from the browser's own HTTP cache; desktop/
        # mobile need it done ourselves (see image_disk_cache.py)
        try:
            cache_dir = await ft.StoragePaths().get_application_cache_directory()
            init_image_disk_cache(cache_dir)
        except Exception:
            _log.warning(
                "could not resolve image disk cache directory — posters won't survive a restart", exc_info=True
            )

    api = ApiClient(base_url=os.environ.get("RENAR_API_URL", configured_base_url()))

    # a previously saved server address (phone pointing at the PC) wins
    saved_server = await ft.SharedPreferences().get("renar.server")
    if saved_server:
        api.set_base_url(saved_server)

    # A confirmation code sent on a previous run of the app is still good
    # for up to confirm_email_view's _CODE_TTL_MINUTES — page._auth_draft is
    # purely in-memory and gone the moment the process exits, so without
    # this a code sent seconds before quitting would show as stale the
    # instant the app relaunches. Read once here (confirm_email_view can
    # only run synchronously) and gate on the email matching, so a stamp
    # left behind by one account is never applied to a different one that
    # confirms next. See confirm_email_view.py's arm_expiry_watch for the
    # writer side.
    _persisted_sent_at = await ft.SharedPreferences().get("renar.confirm_code_sent_at")
    _persisted_email = await ft.SharedPreferences().get("renar.confirm_code_email")
    if _persisted_sent_at is not None and _persisted_email:
        page._persisted_confirm_code = {"sent_at": _persisted_sent_at, "email": _persisted_email}

    TOKEN_KEY = "renar.token"
    secure_storage = fss.SecureStorage()
    api.on_logout = lambda: page.run_task(secure_storage.remove, TOKEN_KEY)

    routes = {
        # only consulted by reload_views() for these three — route_change()
        # special-cases the unauthenticated path above and never looks here
        "/login": login_view,
        "/register": register_view,
        "/confirm-email": confirm_email_view,
        "/welcome": welcome_view,
        "/home": home_view,
        "/library": library_view,
        "/explore": explore_view,
        "/upcoming": upcoming_view,
        "/social": social_view,
        "/stats": stats_view,
        "/stats/ranking": ranking_view,
        "/stats/activity": stats_activity_view,
        "/stats/shows": stats_shows_view,
        "/stats/ratings": stats_ratings_view,
        "/stats/genres": stats_genres_view,
        "/profile": profile_view,
        "/title": title_view,
        "/detail": title_view,  # legacy aliases
        "/catalog": title_view,
        "/episode": episode_view,
        "/notifications": notifications_view,
        "/user": user_profile_view,
        "/edit-profile": edit_profile_view,
        "/premium": premium_view,
        "/home-progress-style": home_progress_style_view,
        "/appearance-colors": appearance_colors_view,
        "/episode-label-style": episode_label_style_view,
        "/custom-themes": custom_themes_view,
        "/custom-theme-builder": custom_theme_builder_view,
        "/import": import_view,
        "/export-data": export_data_view,
        "/about": about_view,
    }

    # Screens the confirm-email nudge (views/ui.py's confirm_email_notice)
    # gets spliced onto: the top-level tabs plus Home, which sits outside
    # TAB_ROUTES since it has no nav-bar destination of its own (see
    # views/nav.py). Deliberately not every route — a settings sub-screen
    # reached via drill-down isn't where a user expects a persistent
    # account-level nudge to reappear.
    _EMAIL_NOTICE_ROUTES = {"/home", *TAB_ROUTES}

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

    def route_change(e: ft.RouteChangeEvent):
        route = page.route
        if api.token is None:
            # /confirm-email is reachable with no token by design: right
            # after register (no login call made yet) and when /auth/login
            # 403s past the grace period (see auth_views.py's do_login) — both
            # need the screen itself, not a bounce to login/register.
            page.views.clear()
            if route == "/register":
                page.views.append(register_view(page, api))
            elif route == "/confirm-email":
                page.views.append(confirm_email_view(page, api))
            else:
                page.views.append(login_view(page, api))
            page.update()
            return

        view = build_view(route)
        if page.views and page.views[-1].route == route:
            # replaying the same screen (e.g. after view_pop navigated here)
            page.views[-1] = view
        elif not page.views or page.views[-1].route in (None, "/login", "/register", "/confirm-email", "/welcome"):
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
        page.update()
        if api.token is not None:
            # Start (or no-op if already running) the persistent events
            # listener that pushes settings changes from other sessions —
            # lazily kicked off here since this fires on both the first
            # post-login navigation and every session-restore, without
            # needing a separate hook into the login view.
            page.run_task(listen_for_events)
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
        page.update()

    page.reload_views = reload_views

    # Android hardware back button: pop to the previous screen like a normal
    # app instead of exiting immediately; require a second press within a
    # couple seconds to actually leave the app once there's nowhere to go back to.
    back_confirm = {"pending": False}

    async def view_pop(e: ft.ViewPopEvent):
        if len(page.views) > 1:
            page.views.pop()
            page.navigate(page.views[-1].route)
            return
        if back_confirm["pending"]:
            await page.window.destroy()
            return
        back_confirm["pending"] = True
        page.show_dialog(ft.SnackBar(ft.Text(tr(page)("Press back again to exit")), duration=2000))

        def clear_pending():
            back_confirm["pending"] = False

        threading.Timer(2.0, clear_pending).start()

    page.on_view_pop = view_pop

    # Pick up account-level settings (language, show_original_titles) changed
    # on another device. The server is the source of truth for these, but
    # they're only read at startup/login by default — a session kept alive
    # elsewhere would otherwise show stale values indefinitely. Throttled
    # since it's triggered on every navigation (see below), not just resume.
    _lang_check = {"last": 0.0, "in_flight": False, "seen": None}
    _LANG_CHECK_MIN_INTERVAL_S = 15.0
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

    async def check_remote_settings(force: bool = False):
        if api.token is None or _lang_check["in_flight"]:
            return
        now = time.monotonic()
        if not force and now - _lang_check["last"] < _LANG_CHECK_MIN_INTERVAL_S:
            return
        _lang_check["in_flight"] = True
        try:
            user = await asyncio.to_thread(api.me)
        except Exception:
            log_api_failure(_log, "could not refresh account settings from server")
            return
        finally:
            _lang_check["in_flight"] = False
        _lang_check["last"] = time.monotonic()
        set_show_original_titles(page, bool(user.get("show_original_titles", False)))
        if user["language"] and user["language"] != get_lang(page):
            await apply_lang(page, user["language"], api.user_id)
        snapshot = tuple(user.get(f) for f in _RENDERING_FIELDS)
        previous, _lang_check["seen"] = _lang_check["seen"], snapshot
        # previous is None on the very first check (nothing to compare against
        # yet — the just-built startup view already reflects this snapshot)
        if previous is not None and snapshot != previous:
            reload_views()

    # Primary sync mechanism: a long-lived SSE connection to the backend's
    # `GET /events` (see renar-backend's routers/events.py). Any other
    # session that changes a rendering-affecting setting causes the backend
    # to push a `settings_changed` event to every open session on the same
    # account, which triggers an immediate (unthrottled) check_remote_settings
    # — no navigation or app-resume needed on the receiving end. SSE over
    # plain httpx rather than a WebSocket: the `websockets` package has no
    # prebuilt wheels for this app's Android/iOS build targets (see the
    # flet-web dependency-group comment above), while httpx is already a
    # hard dependency and streams a chunked response the same way.
    _events_listener = {"running": False}

    async def listen_for_events():
        if _events_listener["running"] or api.token is None:
            return
        _events_listener["running"] = True
        backoff = 2.0
        try:
            while api.token is not None:
                try:
                    async with (
                        httpx.AsyncClient(
                            base_url=api.base_url,
                            timeout=httpx.Timeout(connect=10, read=None, write=10, pool=10),
                        ) as client,
                        client.stream("GET", "/events", headers={"Authorization": f"Bearer {api.token}"}) as resp,
                    ):
                        if resp.status_code != 200:
                            raise ApiError(resp.status_code, "could not open events stream")
                        backoff = 2.0
                        async for line in resp.aiter_lines():
                            if not line.startswith("event:"):
                                continue  # blank separator lines and ": heartbeat" comments
                            event_type = line[len("event:") :].strip()
                            if event_type == "settings_changed":
                                await check_remote_settings(force=True)
                except Exception:
                    _log.info("events stream disconnected, retrying in %.0fs", backoff)
                if api.token is None:
                    break
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60.0)
        finally:
            _events_listener["running"] = False

    # Phone unlocked / window refocused: mobile OSes reliably fire RESUME on
    # this; desktop window managers don't always, so this alone isn't enough
    # (see the route_change fallback below).
    async def refresh_lang_on_resume(e: ft.AppLifecycleStateChangeEvent):
        if e.state == ft.AppLifecycleState.RESUME:
            await check_remote_settings(force=True)

    page.on_app_lifecycle_state_change = refresh_lang_on_resume

    # restore a previous session so refreshes/restarts don't log the user out
    saved = await secure_storage.get(TOKEN_KEY)
    if saved:
        api.token = saved
        try:
            user = await asyncio.to_thread(api.me)
            # server is the source of truth for language — it follows the
            # account across devices, unlike shared_preferences
            await apply_lang(page, user["language"], api.user_id)
            set_show_original_titles(page, bool(user.get("show_original_titles", False)))
            if not user.get("email_confirmed", True):
                # same soft nudge complete_login shows after a manual login —
                # session-restore skips do_login entirely, so it has to be
                # repeated here or a restored user would never see it. The
                # token is already valid (that's how restore got this far),
                # so confirm_email_view's session mode handles this without
                # asking for the password again — see confirm_email_session
                # on the backend.
                def _go_confirm(e):
                    page._auth_draft = {
                        "username": user.get("username", ""),
                        "email": user.get("email", ""),
                        "confirm_reason": "login_reminder",
                    }
                    page.navigate("/confirm-email")

                set_email_confirm_pending(page, _go_confirm)
            if user.get("has_seen_welcome", False):
                page.navigate("/home" if user.get("home_on_launch", True) else "/library")
            else:
                page.navigate("/welcome")
            return
        except ApiError as err:
            if err.status_code == 401:
                api.token = None
                _log.info("saved session token is no longer valid — clearing it")
                await secure_storage.remove(TOKEN_KEY)
            elif err.status_code in (403, 429):
                # IP-level block (ban/rate-limit), not a bad token — the
                # token stays valid, so don't clear it; the user just needs
                # to wait it out rather than log in again.
                _log.info("could not restore saved session — %s: %s", err.status_code, err.detail)
                make_notifier(page)(
                    tr(page)("Too many attempts — please wait a moment and try again")
                    if err.status_code == 429
                    else tr(page)("Access blocked — contact support if this persists"),
                    error=True,
                )
            else:
                api.token = None
                log_api_failure(_log, "could not restore saved session (server error %s)", err.status_code)
        except Exception:
            # network/DNS/timeout — the token itself may still be valid, so
            # don't delete it: an offline user shouldn't come back online to
            # find themselves logged out.
            log_api_failure(_log, "could not restore saved session — server unreachable")
    page.navigate("/login")


if __name__ == "__main__":
    app_kwargs = {}
    # In packaged mobile/desktop builds the Flutter host connects over a
    # unix socket (FLET_SERVER_UDS_PATH); an explicit port would make flet
    # open a TCP server instead and the host would never connect.
    if not os.environ.get("FLET_SERVER_UDS_PATH"):
        from launcher import DEFAULT_PORT

        app_kwargs["port"] = int(os.environ.get("RENAR_FRONTEND_PORT", DEFAULT_PORT))
    ft.run(
        main,
        assets_dir="assets",
        upload_dir="uploads",
        **app_kwargs,
    )
