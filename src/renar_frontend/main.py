#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.533416
Revised: 2026/07/18 00:26:57.356259

Renar frontend — Flet app (desktop, web and mobile).
"""

import asyncio
import logging
import os
import secrets
import threading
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

from api_client import ApiClient, configured_base_url
from branding.themes import load_saved_theme
from i18n import apply_lang, get_lang, load_saved_lang, set_show_original_titles, tr
from image_disk_cache import init as init_image_disk_cache
from views.auth.auth_views import login_view, register_view
from views.auth.welcome_view import welcome_view
from views.home.explore_view import explore_view
from views.home.home_progress_style_view import home_progress_style_view
from views.home.home_view import home_view
from views.home.upcoming_view import upcoming_view
from views.library.import_view import import_view
from views.library.library_view import library_view
from views.premium.premium_view import premium_view
from views.profile.about_view import about_view
from views.profile.edit_profile_view import edit_profile_view
from views.profile.profile_view import profile_view
from views.profile.user_profile_view import user_profile_view
from views.social.notifications_view import notifications_view
from views.social.social_view import social_view
from views.stats.ranking_view import ranking_view
from views.stats.stats_activity_view import stats_activity_view
from views.stats.stats_genres_view import stats_genres_view
from views.stats.stats_ratings_view import stats_ratings_view
from views.stats.stats_shows_view import stats_shows_view
from views.stats.stats_view import stats_view
from views.title.episode_view import episode_view
from views.title.title_view import title_view


async def main(page: ft.Page):
    page.title = "Renar"
    # load_saved_theme -> apply_theme also sets page.window.icon to match
    # the selected theme's light/dark mode.
    await load_saved_theme(page)
    await load_saved_lang(page)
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

    TOKEN_KEY = "renar.token"
    api.on_logout = lambda: page.run_task(ft.SharedPreferences().remove, TOKEN_KEY)

    routes = {
        # only consulted by reload_views() for these two — route_change()
        # special-cases the unauthenticated path above and never looks here
        "/login": login_view,
        "/register": register_view,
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
        "/import-tvtime": import_view,
        "/about": about_view,
    }

    def route_change(e: ft.RouteChangeEvent):
        route = page.route
        if api.token is None:
            page.views.clear()
            page.views.append(register_view(page, api) if route == "/register" else login_view(page, api))
            page.update()
            return

        builder = routes.get(route, library_view)
        view = builder(page, api)
        if page.views and page.views[-1].route == route:
            # replaying the same screen (e.g. after view_pop navigated here)
            page.views[-1] = view
        elif not page.views or page.views[-1].route in (None, "/login", "/register", "/welcome"):
            # first authenticated screen after login — start a fresh history
            # (also leaving /welcome once finished, so back can't return to it)
            page.views.clear()
            page.views.append(view)
        else:
            # normal forward navigation — keep history so back can return to it
            page.views.append(view)
        page.update()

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
        fresh = routes.get(top.route, library_view)(page, api)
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

    # Coming back to the foreground (phone unlocked, window refocused): pick up
    # a language change made on another device. The server is the source of
    # truth for language, but it's only read at startup/login — an app kept
    # alive in the background would otherwise show the old language until its
    # process is killed.
    async def refresh_lang_on_resume(e: ft.AppLifecycleStateChangeEvent):
        if e.state != ft.AppLifecycleState.RESUME or api.token is None:
            return
        try:
            user = await asyncio.to_thread(api.me)
        except Exception:
            _log.warning("could not refresh language from server on resume", exc_info=True)
            return
        set_show_original_titles(page, bool(user.get("show_original_titles", False)))
        if user["language"] and user["language"] != get_lang(page):
            await apply_lang(page, user["language"], api.user_id)
            reload_views()

    page.on_app_lifecycle_state_change = refresh_lang_on_resume

    # restore a previous session so refreshes/restarts don't log the user out
    saved = await ft.SharedPreferences().get(TOKEN_KEY)
    if saved:
        api.token = saved
        try:
            user = await asyncio.to_thread(api.me)
            # server is the source of truth for language — it follows the
            # account across devices, unlike shared_preferences
            await apply_lang(page, user["language"], api.user_id)
            set_show_original_titles(page, bool(user.get("show_original_titles", False)))
            if user.get("has_seen_welcome", False):
                page.navigate("/home" if user.get("home_on_launch", True) else "/library")
            else:
                page.navigate("/welcome")
            return
        except Exception:
            _log.warning("could not restore saved session — clearing token", exc_info=True)
            api.token = None
            await ft.SharedPreferences().remove(TOKEN_KEY)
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
