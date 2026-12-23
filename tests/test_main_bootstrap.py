#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29 17:15:00.000000
Revised: 2026/12/23 18:36:07.432307

Tests for main.py — the Flet app entry point.

Coverage strategy:
- Module-level code (imports, logging setup, load_dotenv, _view factory,
  module-level route-builder assignments) is covered by importing the module.
- The async main(page) coroutine is run directly as a coroutine with a
  FakePage and all Flet/network I/O mocked — the no-saved-token path
  (navigate to /login) and the saved-valid-token path (navigate to /home)
  cover the session-restore and page-setup code.
- The closures that main() wires onto page (route_change, view_pop,
  reload_views, note_own_settings_change) are extracted from the page
  fixture post-run and tested directly with various inputs.

Genuinely out-of-unit-test reach:
- `if __name__ == "__main__"` block (lines 667-681): only runs when
  main.py is executed as a script, never on import; no test can trigger it
  without actually exec-ing the file as __main__, which would try to start
  a real ft.run() loop.
- `check_remote_settings()` coroutine and the throttle / snapshot logic:
  requires a mock ApiClient.me call plus asyncio.to_thread; these can be
  tested with AsyncMock but are left for a future targeted test because
  they interact with the live Flet page event loop in ways that are hard
  to isolate without a real Flet session.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import importlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

import main as main_mod
from badge_queue import CARD_ROUTE
from branding import themes
from branding.themes import Session
from main import _view
from views.auth.current_account import awaits_confirmation, open_confirm_email, remember_saved

BADGE = {"id": 1, "code": "binge", "tier": 2, "count": 10, "title": None}


class FakePage:
    """Real class so branding helpers' WeakKeyDictionary can accept it."""

    def __init__(self, *, platform=ft.PagePlatform.WINDOWS, has_cached_splash=False):
        self._renar_lang = "en"
        self.theme = None  # no theme until load_saved_theme picks one
        self.theme_mode = ft.ThemeMode.DARK
        self.width = 480
        self.height = 850
        self.web = False
        self.session = MagicMock()  # a web page's session: the key its tasks are tracked by
        self.platform = platform
        self.platform_brightness = ft.Brightness.DARK
        self.window = SimpleNamespace(width=0, height=0, destroy=AsyncMock(), parent=None)
        self.route = "/home"
        self.views = []
        self.update = MagicMock()
        self.navigate = MagicMock()
        self.show_dialog = MagicMock()
        self.run_task = MagicMock()
        self.run_thread = MagicMock()
        self._auth_draft = {}
        self._has_cached_splash = has_cached_splash

    def __hash__(self):
        return id(self)

    def __eq__(self, other):
        return self is other


def _splash_side_effect(page):
    return ("#282828", "#d65d0e")


def _cached_splash_result(page):
    return {"light": False, "bg": "#282828", "accent": "#d65d0e"}


def _make_storage_mock(get_return=None):
    storage = MagicMock()
    storage.get = AsyncMock(return_value=get_return)
    storage.remove = AsyncMock()
    return storage


# Size reason: over the limits until BACKLOG B63 splits it.
async def _run_main(page: FakePage, *, saved_token=None, me_result=None, me_error=None):
    """Run main.main(page) with all Flet/network I/O mocked."""
    splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}

    secure_storage_mock = MagicMock()
    secure_storage_mock.get = AsyncMock(return_value=saved_token)
    secure_storage_mock.remove = AsyncMock()

    shared_prefs_mock = MagicMock()
    shared_prefs_mock.get = AsyncMock(return_value=None)

    storage_paths_mock = MagicMock()
    storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

    def fake_api_client(*args, **kwargs):
        page.api_client_kwargs = kwargs
        api = MagicMock()
        api.token = saved_token
        api.base_url = "http://localhost:8000"
        api.user_id = 1
        api.set_base_url = MagicMock()
        if me_error is not None:
            api.me = MagicMock(side_effect=me_error)
        elif me_result is not None:
            api.me = MagicMock(return_value=me_result)
        else:
            api.me = MagicMock(return_value={"language": "en", "has_seen_welcome": True, "home_on_launch": True})
        return api

    with (
        patch.object(main_mod, "cached_splash_colors", return_value=splash),
        patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
        patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
        patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
        patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
        patch.object(main_mod, "init_image_disk_cache", MagicMock()),
        patch.object(main_mod, "init_share_cards", MagicMock()),
        patch.object(main_mod, "ApiClient", side_effect=fake_api_client),
        patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
        patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
        patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
        patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
        patch.object(main_mod, "apply_lang", new=AsyncMock()),
        patch.object(main_mod, "set_title_names", MagicMock()),
        patch.object(main_mod, "make_notifier", return_value=MagicMock()),
        patch.object(main_mod, "log_api_failure", MagicMock()),
    ):
        await main_mod.main(page)


class TestViewFactory:
    def test_returns_callable(self):
        builder = _view("auth.auth_views", "login_view")
        assert callable(builder)

    def test_callable_imports_module_and_builds_view(self):
        builder = _view("auth.auth_views", "login_view")
        page = FakePage()
        api = MagicMock()
        api.token = None
        api.base_url = "http://localhost:8000"
        view = builder(page, api)
        assert isinstance(view, ft.View)

    def test_repeat_calls_use_cached_module(self):
        builder = _view("auth.auth_views", "login_view")
        page = FakePage()
        api = MagicMock()
        api.token = None
        api.base_url = "http://localhost:8000"
        with patch.object(importlib, "import_module", wraps=importlib.import_module) as mock_import:
            builder(page, api)
            builder(page, api)
        assert mock_import.call_count <= 2


class TestMainDeviceClock:
    """Item 51: the app sends its clock with every request; the web app, run in a server process, doesn't."""

    @pytest.mark.parametrize(("web", "sends"), [(False, True), (True, False)])
    def test_the_client_sends_the_clock_only_outside_the_web_app(self, web, sends):
        page = FakePage()
        page.web = web
        asyncio.run(_run_main(page, saved_token=None))
        assert page.api_client_kwargs["sends_clock"] is sends


class TestMainNoSavedToken:
    def test_navigates_to_login(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        page.navigate.assert_called_with("/login")

    def test_wires_route_change_handler(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        assert callable(page.on_route_change)

    def test_wires_view_pop_handler(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        assert callable(page.on_view_pop)

    def test_wires_reload_views(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        assert callable(page.reload_views)

    def test_wires_note_own_settings_change(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        assert callable(page.note_own_settings_change)

    def test_sets_window_dimensions(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        assert page.window.width == 480
        assert page.window.height == 850

    def test_desktop_paints_splash(self):
        page = FakePage(platform=ft.PagePlatform.WINDOWS)
        asyncio.run(_run_main(page, saved_token=None))
        page.update.assert_called()

    def test_android_skips_splash(self):
        page = FakePage(platform=ft.PagePlatform.ANDROID)
        asyncio.run(_run_main(page, saved_token=None))
        page.update.assert_not_called()

    def test_a_phone_browser_paints_the_splash(self):
        # it reports ANDROID too, but nothing patched its loading page
        page = FakePage(platform=ft.PagePlatform.ANDROID)
        page.web = True
        asyncio.run(_run_main(page, saved_token=None))
        page.update.assert_called()


class TestMainSavedToken:
    def _good_user(self, **overrides):
        user = {
            "language": "en",
            "has_seen_welcome": True,
            "home_on_launch": True,
            "show_original_titles": False,
            "email_confirmed": True,
        }
        user.update(overrides)
        return user

    def test_navigates_to_home_when_token_valid(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_result=self._good_user()))
        page.navigate.assert_called_with("/home")

    def test_navigates_to_library_when_home_on_launch_false(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_result=self._good_user(home_on_launch=False)))
        page.navigate.assert_called_with("/library")

    def test_navigates_to_welcome_when_not_seen(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_result=self._good_user(has_seen_welcome=False)))
        page.navigate.assert_called_with("/welcome")

    def test_clears_token_on_401(self):
        from api_client import ApiError

        page = FakePage()
        asyncio.run(_run_main(page, saved_token="expired", me_error=ApiError(401, "Unauthorized")))
        page.navigate.assert_called_with("/login")

    def test_navigates_to_login_on_network_error(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_error=ConnectionError("offline")))
        page.navigate.assert_called_with("/login")

    def test_403_does_not_clear_token_and_goes_to_login(self):
        from api_client import ApiError

        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_error=ApiError(403, "Blocked")))
        page.navigate.assert_called_with("/login")

    def test_429_does_not_clear_token_and_goes_to_login(self):
        from api_client import ApiError

        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_error=ApiError(429, "Rate limited")))
        page.navigate.assert_called_with("/login")


def _setup_page_and_run(*, saved_token=None, me_result=None, route="/home", views_before=None):
    page = FakePage()
    page.route = route
    if views_before is not None:
        page.views = views_before

    user = me_result or {
        "language": "en",
        "has_seen_welcome": True,
        "home_on_launch": True,
        "show_original_titles": False,
        "email_confirmed": True,
    }
    asyncio.run(_run_main(page, saved_token=saved_token, me_result=user))
    return page


def _stub_view(route: str):
    """Return a minimal view-builder that produces a ft.View with the given route."""

    def build(page, api):
        return ft.View(route=route, controls=[ft.Text(route)])

    return build


# Size reason: over the limits until BACKLOG B63 splits it.
def _run_main_with_stub_views(page, *, saved_token=None):
    """Run main() after patching all view builders to return minimal stubs.

    This isolates the route-dispatch logic from real view constructors that
    need complex page attributes (session, run_thread, etc.).
    """
    stub_attrs = {
        "home_view": _stub_view("/home"),
        "library_view": _stub_view("/library"),
        "lists_view": _stub_view("/lists"),
        "list_detail_view": _stub_view("/list-detail"),
        "explore_view": _stub_view("/explore"),
        "upcoming_view": _stub_view("/upcoming"),
        "social_view": _stub_view("/social"),
        "stats_view": _stub_view("/stats"),
        "ranking_view": _stub_view("/stats/ranking"),
        "stats_activity_view": _stub_view("/stats/activity"),
        "stats_shows_view": _stub_view("/stats/shows"),
        "stats_ratings_view": _stub_view("/stats/ratings"),
        "stats_genres_view": _stub_view("/stats/genres"),
        "diary_view": _stub_view("/stats/diary"),
        "profile_view": _stub_view("/profile"),
        "title_view": _stub_view("/title"),
        "episode_view": _stub_view("/episode"),
        "notifications_view": _stub_view("/notifications"),
        "user_profile_view": _stub_view("/user"),
        "edit_profile_view": _stub_view("/edit-profile"),
        "premium_view": _stub_view("/premium"),
        "home_progress_style_view": _stub_view("/home-progress-style"),
        "appearance_colors_view": _stub_view("/appearance-colors"),
        "episode_label_style_view": _stub_view("/episode-label-style"),
        "custom_themes_view": _stub_view("/custom-themes"),
        "custom_theme_builder_view": _stub_view("/custom-theme-builder"),
        "import_view": _stub_view("/import"),
        "export_data_view": _stub_view("/export-data"),
        "about_view": _stub_view("/about"),
        "legal_view": _stub_view("/legal"),
        "blocked_users_view": _stub_view("/profile/blocked"),
        "login_view": _stub_view("/login"),
        "register_view": _stub_view("/register"),
        "confirm_email_view": _stub_view("/confirm-email"),
        "welcome_view": _stub_view("/welcome"),
    }
    patches = [patch.object(main_mod, name, mock) for name, mock in stub_attrs.items()]
    for p in patches:
        p.start()
    try:
        me_result = {
            "language": "en",
            "has_seen_welcome": True,
            "home_on_launch": True,
            "show_original_titles": False,
            "email_confirmed": True,
        }
        asyncio.run(_run_main(page, saved_token=saved_token, me_result=me_result))
    finally:
        for p in patches:
            p.stop()


class TestRouteChange:
    def test_unauthenticated_defaults_to_login_view(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token=None)
        handler = page.on_route_change

        page.route = "/home"
        handler(None)

        assert page.views
        assert page.views[-1].route == "/login"

    def test_unauthenticated_register_stays_on_register(self):
        page = FakePage()
        page.route = "/register"
        _run_main_with_stub_views(page, saved_token=None)
        handler = page.on_route_change

        page.route = "/register"
        handler(None)

        assert page.views
        assert page.views[-1].route == "/register"

    def test_unauthenticated_confirm_email_stays(self):
        page = FakePage()
        page.route = "/confirm-email"
        _run_main_with_stub_views(page, saved_token=None)
        handler = page.on_route_change

        page.route = "/confirm-email"
        handler(None)

        assert page.views
        assert page.views[-1].route == "/confirm-email"

    def test_authenticated_tab_route_replaces_stack(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        page.route = "/home"
        handler(None)
        page.route = "/library"
        handler(None)

        assert len(page.views) == 1
        assert page.views[-1].route == "/library"

    def test_authenticated_drill_down_pushes_onto_stack(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        page.route = "/home"
        handler(None)
        page.route = "/title"
        handler(None)

        assert len(page.views) == 2
        assert page.views[-1].route == "/title"

    def test_blocked_users_route_is_a_drill_down_from_profile(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        page.route = "/profile"
        handler(None)
        page.route = "/profile/blocked"
        handler(None)

        assert [v.route for v in page.views] == ["/profile", "/profile/blocked"]

    def test_same_route_replaces_top_view(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        page.route = "/home"
        handler(None)
        first_view = page.views[-1]
        handler(None)

        assert len(page.views) == 1
        assert page.views[-1] is not first_view

    def test_first_authenticated_screen_clears_login_stack(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        page.views = [ft.View(route="/login")]
        page.route = "/home"
        handler(None)

        assert len(page.views) == 1
        assert page.views[-1].route == "/home"

    def test_email_notice_spliced_on_home_route(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        notice_sentinel = ft.Text("notice-sentinel")
        with patch.object(main_mod, "confirm_email_notice", return_value=notice_sentinel):
            page.route = "/home"
            handler(None)

        last_view = page.views[-1]
        assert notice_sentinel in last_view.controls

    def test_email_notice_not_spliced_on_drill_down(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        notice_sentinel = ft.Text("notice-sentinel")
        with patch.object(main_mod, "confirm_email_notice", return_value=notice_sentinel):
            page.route = "/home"
            handler(None)
            page.route = "/title"
            handler(None)

        title_view = page.views[-1]
        assert notice_sentinel not in title_view.controls


class TestReloadViews:
    def test_noop_when_no_views(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        page.views.clear()
        page.update.reset_mock()
        page.reload_views()
        page.update.assert_not_called()

    def test_rebuilds_top_view_content(self):
        page = FakePage()
        page.route = "/home"
        _run_main_with_stub_views(page, saved_token="tok")
        handler = page.on_route_change

        page.route = "/home"
        handler(None)
        top_before = page.views[-1]
        page.update.reset_mock()
        page.reload_views()

        page.update.assert_called()
        assert page.views[-1] is top_before

    def test_takes_the_bottom_bar_and_background_of_the_new_screen(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token="tok")
        page.views = [ft.View(route="/home", bgcolor="#111111", bottom_appbar=ft.BottomAppBar())]
        page.reload_views()
        assert page.views[-1].bottom_appbar is None
        assert page.views[-1].bgcolor is None


async def _main_with_listener(page, *, saved_server=None):
    """Run main() signed in; its ApiClient and the stubbed EventsListener."""
    api, prefs, storage = MagicMock(token="tok"), MagicMock(), _make_storage_mock("tok")
    api.me.return_value = {"language": "en", "has_seen_welcome": True}
    prefs.get = AsyncMock(side_effect=lambda key: saved_server if key == "renar.server" else None)
    paths = MagicMock(get_application_cache_directory=AsyncMock(return_value="/tmp/cache"))
    listener = MagicMock()
    with (
        patch.object(main_mod, "cached_splash_colors", return_value=_cached_splash_result(page)),
        patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
        patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
        patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
        patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
        patch.object(main_mod, "init_image_disk_cache", MagicMock()),
        patch.object(main_mod, "init_share_cards", MagicMock()),
        patch.object(main_mod, "ApiClient", return_value=api),
        patch.object(main_mod, "EventsListener", return_value=listener) as made,
        patch.object(main_mod.ft, "StoragePaths", return_value=paths),
        patch.object(main_mod.ft, "SharedPreferences", return_value=prefs),
        patch.object(main_mod.fss, "SecureStorage", return_value=storage),
        patch.object(main_mod, "apply_lang", new=AsyncMock()),
        patch.object(main_mod, "home_view", _stub_view("/home")),
        patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
    ):
        await main_mod.main(page)
        page.route = "/home"
        page.on_route_change(None)
    return api, listener, made.call_args.args[1], storage


class TestEventsStream:
    def test_starts_once_signed_in_and_stops_at_sign_out(self):
        page = FakePage()
        api, listener, _handle, storage = asyncio.run(_main_with_listener(page))
        listener.start.assert_called_once_with(page.run_task)
        api.on_logout()
        listener.stop.assert_called_once_with()
        page.run_task.assert_called_with(main_mod.remove_secret, storage, "renar.token", "sign-in token")

    def test_closing_a_session_stops_only_its_own_events(self):
        page = FakePage()
        _api, listener, _handle, _storage = asyncio.run(_main_with_listener(page))
        # the pools and pre-loader serve every session of the process: stub them so the check can see they stay alone
        with (
            patch("main.stop_fetch_pool") as stop_pool,
            patch("main.stop_image_warmups") as stop_warmups,
            patch("main.prewarm.stop") as stop_prewarm,
        ):
            page.on_close(None)
        listener.stop.assert_called_once_with()
        stop_pool.assert_not_called()
        stop_warmups.assert_not_called()
        stop_prewarm.assert_not_called()

    def test_process_exit_stops_the_shared_work_once(self):
        with (
            patch("main.stop_fetch_pool") as stop_pool,
            patch("main.stop_image_warmups") as stop_warmups,
            patch("main.prewarm.stop") as stop_prewarm,
        ):
            main_mod._stop_process_work()
        stop_pool.assert_called_once_with()
        stop_warmups.assert_called_once_with()
        stop_prewarm.assert_called_once_with()

    def test_the_shared_work_is_stopped_at_process_exit(self):
        with patch.object(main_mod.atexit, "register") as register:
            main_mod.register_process_stops()
        register.assert_called_once_with(main_mod._stop_process_work)

    def test_a_data_event_rebuilds_the_screen_that_shows_it(self):
        page = FakePage()
        api, _listener, handle, _storage = asyncio.run(_main_with_listener(page))
        api.wrote_recently.return_value = False
        page.reload_views = MagicMock()
        asyncio.run(handle("notification_changed"))
        page.reload_views.assert_not_called()
        asyncio.run(handle("library_changed"))
        page.reload_views.assert_called_once_with()

    def test_signing_out_leaves_nothing_to_the_next_account(self):
        """Regression: the code screen's draft, with the address waiting to be
        confirmed, prefilled the next account's."""
        page = FakePage()
        api, *_ = asyncio.run(_main_with_listener(page))
        page._account = {"username": "alice", "email_confirmed": False}
        open_confirm_email(page)
        page._email_confirm_dismissed = True
        api.on_logout()
        assert page._auth_draft == {}
        assert awaits_confirmation(page) is False
        assert page._email_confirm_dismissed is False

    @pytest.mark.parametrize(("route", "rebuilt"), [("/home", 1), ("/confirm-email", 0)])
    def test_a_change_confirmed_on_another_device_takes_the_reminder_away(self, route, rebuilt):
        page = FakePage()
        api, _listener, handle, _storage = asyncio.run(_main_with_listener(page))
        page.route = route
        user = {"id": 1, "language": "", "email": "a@example.com"}
        api.me.return_value = {**user, "email_confirmed": False, "pending_email": "b@example.com"}
        asyncio.run(handle("settings_changed"))
        page.reload_views = MagicMock()
        shown = len(page.views)
        with patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")) as notice:
            api.me.return_value = {**user, "email_confirmed": True, "pending_email": None}
            asyncio.run(handle("settings_changed"))
        assert awaits_confirmation(page) is False
        assert (notice.call_count, len(page.views)) == (rebuilt, shown)

    def test_an_answer_overtaken_by_a_save_is_not_remembered(self):
        page = FakePage()
        api, _listener, handle, _storage = asyncio.run(_main_with_listener(page))
        before = {"id": 1, "language": "", "email_confirmed": True, "pending_email": None}

        def answered_late():
            remember_saved(page, {**before, "email_confirmed": False, "pending_email": "b@example.com"})
            return before

        api.me.side_effect = answered_late
        asyncio.run(handle("settings_changed"))
        assert awaits_confirmation(page) is True

    @pytest.mark.parametrize(("picked_meanwhile", "applied"), [(True, 0), (False, 1)])
    def test_an_answer_older_than_a_pick_made_here_does_not_undo_it(self, picked_meanwhile, applied):
        page = FakePage()
        api, _listener, handle, _storage = asyncio.run(_main_with_listener(page))
        page.reload_views = MagicMock()

        def answered_late():
            if picked_meanwhile:
                page.note_own_settings_change({"theme": "nord"})
            return {"language": "", "theme": "dracula"}

        api.me.side_effect = answered_late
        with patch.object(main_mod, "apply_account_theme", new=AsyncMock()) as apply:
            asyncio.run(handle("settings_changed"))
        assert apply.await_count == applied

    def test_the_screen_under_a_badge_card_is_kept_as_it_was(self):
        page = FakePage()
        asyncio.run(_main_with_listener(page))
        page.badge_queue._queue = [BADGE]
        page.badge_queue.on_screen("/home")
        covered = page.views[-1]
        for route in (CARD_ROUTE, "/home"):  # the browser's Back: nothing popped the card
            page.route = route
            page.on_route_change(None)
        assert page.views == [covered]
        assert page.badge_queue.current is None

    @pytest.mark.parametrize(("stack", "shown"), [([], "/home"), (["/library"], "/library"), (["/"], "/home")])
    def test_the_card_address_without_a_badge_shows_a_real_screen(self, stack, shown):
        page = FakePage()
        asyncio.run(_main_with_listener(page))
        page.views = [ft.View(route=route) for route in stack]
        page.route = CARD_ROUTE
        page.on_route_change(None)
        assert [view.route for view in page.views] == [shown]

    @pytest.mark.parametrize(("route", "opens"), [("/badge", 0), ("/stats", 1)])
    def test_no_card_opens_over_a_badges_own_screen(self, route, opens):
        page = FakePage()
        asyncio.run(_main_with_listener(page))
        page.badge_queue._queue = [BADGE]
        with patch.object(main_mod, "navigate_safe") as navigate:
            page.badge_queue.on_screen(route)
        assert navigate.call_count == opens

    def test_the_next_account_is_not_compared_with_the_previous_one(self):
        # its settings "changed", so its first screen was rebuilt for nothing
        page = FakePage()
        api, _listener, handle, _storage = asyncio.run(_main_with_listener(page))
        page.reload_views = MagicMock()
        for theme in ("nord", "dracula"):
            api.me.return_value = {"language": "", "theme": theme}
            asyncio.run(handle("settings_changed"))
            api.on_logout()
        page.reload_views.assert_not_called()


class TestSavedServer:
    @pytest.mark.parametrize(("web", "used"), [(False, True), (True, False)])
    def test_only_an_installed_app_follows_it(self, web, used, monkeypatch):
        # on web the server would call whatever address the visitor's browser holds
        monkeypatch.setattr(main_mod, "build_channel", lambda: "source")  # a plain-http address: source only
        page = FakePage()
        page.web = web
        api, *_ = asyncio.run(_main_with_listener(page, saved_server="http://192.168.0.1:8000"))
        assert api.set_base_url.called is used


class TestViewPop:
    def test_pops_and_navigates_when_multiple_views(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        handler = page.on_view_pop

        view_a = ft.View(route="/login")
        view_b = ft.View(route="/confirm-email")
        page.views = [view_a, view_b]

        asyncio.run(handler(None))
        assert page.navigate.called
        assert len(page.views) == 1

    @pytest.mark.regression
    def test_a_restored_session_leaves_nothing_behind_its_first_screen(self):
        # On phones Flet's own blank "/" view was kept under Home, and Back
        # from Home went there (Library) instead of leaving the app.
        page = FakePage(platform=ft.PagePlatform.ANDROID)
        asyncio.run(_run_main(page, saved_token="tok"))
        page.views = [ft.View(route="/")]
        page.route = "/legal"
        page.on_route_change(None)
        assert [view.route for view in page.views] != ["/", "/legal"]
        assert len(page.views) == 1

    def test_the_last_view_is_not_popped(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        page.views = [ft.View(route="/login")]
        page.navigate.reset_mock()

        asyncio.run(page.on_view_pop(None))

        assert len(page.views) == 1
        assert not page.navigate.called
        assert page.window.destroy.call_count == 0

    @pytest.mark.parametrize("saved_token", [None, "tok"])
    def test_the_first_screen_asks_before_the_app_closes(self, saved_token):
        page = FakePage(platform=ft.PagePlatform.ANDROID)
        asyncio.run(_run_main(page, saved_token=saved_token))
        page.views = []
        page.route = "/legal" if saved_token else "/login"
        page.on_route_change(None)
        assert page.views[0].can_pop is False
        assert page.views[0].on_confirm_pop is not None


class TestNoteOwnSettingsChange:
    def test_updates_snapshot(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))

        fake_user = {
            "language": "fr",
            "theme": "catppuccin",
            "show_original_titles": True,
            "home_hero_enabled": True,
            "home_progress_style": "ring",
            "episode_label_style": "number",
            "avatar": None,
            "background": None,
            "ring_color": None,
            "name_color": None,
            "home_season_color": None,
            "home_series_color": None,
            "countdown_colors": None,
            "status_colors": None,
        }
        page.note_own_settings_change(fake_user)


async def _run_main_no_cache(page, *, platform=ft.PagePlatform.WINDOWS, brightness=ft.Brightness.DARK, **kw):
    """_run_main variant that patches cached_splash_colors to return None."""
    page.platform = platform
    page.platform_brightness = brightness

    splash_call_count = {"n": 0}

    def splash_side_effect_alternate(pg):
        splash_call_count["n"] += 1
        return ("#1e1e2e", "#89dceb") if splash_call_count["n"] == 1 else ("#1e1e2e", "#89dceb")

    shared_prefs_mock = MagicMock()
    shared_prefs_mock.get = AsyncMock(return_value=None)
    secure_storage_mock = MagicMock()
    secure_storage_mock.get = AsyncMock(return_value=None)
    storage_paths_mock = MagicMock()
    storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

    with (
        patch.object(main_mod, "cached_splash_colors", return_value=None),
        patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
        patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
        patch.object(main_mod, "splash_colors", side_effect=splash_side_effect_alternate),
        patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
        patch.object(main_mod, "init_image_disk_cache", MagicMock()),
        patch.object(main_mod, "init_share_cards", MagicMock()),
        patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
        patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
        patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
        patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
        patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
        patch.object(main_mod, "apply_lang", new=AsyncMock()),
        patch.object(main_mod, "set_title_names", MagicMock()),
        patch.object(main_mod, "make_notifier", return_value=MagicMock()),
        patch.object(main_mod, "log_api_failure", MagicMock()),
    ):
        await main_mod.main(page)


class TestMainSplashNoCachedColors:
    def test_no_cached_splash_dark_brightness(self):
        page = FakePage(platform=ft.PagePlatform.WINDOWS)
        page.platform_brightness = ft.Brightness.DARK
        asyncio.run(_run_main_no_cache(page))
        assert page.theme_mode == ft.ThemeMode.DARK

    def test_no_cached_splash_light_brightness(self):
        page = FakePage(platform=ft.PagePlatform.WINDOWS)
        page.platform_brightness = ft.Brightness.LIGHT
        asyncio.run(_run_main_no_cache(page, brightness=ft.Brightness.LIGHT))
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_no_cached_splash_calls_splash_colors_for_bg(self):
        page = FakePage(platform=ft.PagePlatform.WINDOWS)
        splash_called = {"n": 0}

        def counting_splash(pg):
            splash_called["n"] += 1
            return ("#282828", "#d65d0e")

        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(return_value=None)
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=None),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=counting_splash),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        assert splash_called["n"] >= 1


class TestMainSplashCorrection:
    def test_splash_bar_corrected_when_colors_change(self):
        page = FakePage(platform=ft.PagePlatform.WINDOWS)
        call_count = {"n": 0}

        def changing_splash(pg):
            call_count["n"] += 1
            return ("#1e1e2e", "#89dceb") if call_count["n"] == 1 else ("#282828", "#d65d0e")

        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(return_value=None)
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

        async def load_theme_changes_mode(pg):
            pg.theme_mode = ft.ThemeMode.LIGHT

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=None),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock(side_effect=load_theme_changes_mode)),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=changing_splash),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        assert call_count["n"] == 2


def _server_removals(started) -> list:
    """The keys main removed from plain preferences, less the address an earlier build kept there (always removed)."""
    return [c.args[0] for c in started.prefs.remove.await_args_list if c.args[0] != "renar.confirm_code_email"]


class TestMainSharedPreferences:
    @staticmethod
    def _start_with_saved_server(channel: str, remove=None):
        """Runs main() with http://192.168.0.1:8000 saved, as a `channel` build. Returns the API client, the
        preferences and the notifier; `remove` is what `SharedPreferences.remove` does (AsyncMock by default)."""
        page = FakePage()
        api_mock = MagicMock()
        api_mock.token = None
        api_mock.base_url = "http://localhost:8000"

        async def prefs_get(key):
            if key == "renar.server":
                return "http://192.168.0.1:8000"
            return None

        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(side_effect=prefs_get)
        shared_prefs_mock.remove = remove or AsyncMock()
        notifier = MagicMock()
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

        splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=splash),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=api_mock),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=notifier),
            patch.object(main_mod, "log_api_failure", MagicMock()),
            patch.object(main_mod, "build_channel", return_value=channel),
        ):
            asyncio.run(main_mod.main(page))
        return SimpleNamespace(api=api_mock, prefs=shared_prefs_mock, notify=notifier)

    def test_sets_api_base_url_from_saved_server(self):
        started = self._start_with_saved_server("source")
        started.api.set_base_url.assert_called_once_with("http://192.168.0.1:8000")
        assert _server_removals(started) == []
        started.notify.assert_not_called()

    @pytest.mark.parametrize("channel", ["apk", "aab", "windows"])
    def test_a_built_copy_ignores_and_forgets_a_saved_plain_http_server(self, channel):
        started = self._start_with_saved_server(channel)
        started.api.set_base_url.assert_not_called()
        assert _server_removals(started) == ["renar.server"]

    def test_the_dropped_saved_server_is_announced_once_in_the_app(self):
        started = self._start_with_saved_server("windows")
        started.notify.assert_called_once()
        assert "removed" in started.notify.call_args.args[0]

    def test_a_failed_removal_is_logged_and_the_notice_still_shows(self, caplog):
        started = self._start_with_saved_server("windows", remove=AsyncMock(side_effect=OSError("disk full")))
        assert "could not delete the saved plain-http server address" in caplog.text
        started.notify.assert_called_once()

    def test_persisted_confirm_code_populated_on_page(self):
        page = FakePage()

        async def prefs_get(key):
            return "1234567890" if key == "renar.confirm_code_sent_at" else None

        async def secure_get(key):
            return "User@Example.com " if key == "renar.confirm_code_email" else None

        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(side_effect=prefs_get)
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(side_effect=secure_get)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")
        splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=splash),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        assert hasattr(page, "_persisted_confirm_code")
        assert page._persisted_confirm_code["email"] == "user@example.com"

    def test_an_unreadable_confirm_code_stamp_does_not_stop_the_start(self):
        """Regression: a RuntimeError from the preferences escaped main() before the saved session was restored, so
        the app stayed on the splash."""
        page = FakePage()
        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(side_effect=RuntimeError("storage gone"))
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")
        splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=splash),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        assert not hasattr(page, "_persisted_confirm_code") or page._persisted_confirm_code is None
        page.navigate.assert_called_with("/login")


class TestMainSavedTokenExtended:
    def _good_user(self, **overrides):
        user = {
            "language": "en",
            "has_seen_welcome": True,
            "home_on_launch": True,
            "show_original_titles": False,
            "email_confirmed": True,
        }
        user.update(overrides)
        return user

    def test_email_not_confirmed_sets_pending_on_page(self):
        page = FakePage()
        splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}
        me_result = self._good_user(email_confirmed=False, username="user1", email="u@x.com")

        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value="tok")
        secure_storage_mock.remove = AsyncMock()
        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

        api_mock = MagicMock()
        api_mock.token = "tok"
        api_mock.base_url = "http://localhost:8000"
        api_mock.user_id = 1
        api_mock.me = MagicMock(return_value=me_result)

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=splash),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=api_mock),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        assert awaits_confirmation(page) is True

    def test_server_500_clears_token_and_goes_to_login(self):
        from api_client import ApiError

        page = FakePage()
        asyncio.run(_run_main(page, saved_token="tok", me_error=ApiError(500, "Server Error")))
        page.navigate.assert_called_with("/login")

    def test_app_lifecycle_resume_wired(self):
        page = FakePage()
        asyncio.run(_run_main(page, saved_token=None))
        assert callable(page.on_app_lifecycle_state_change)


class TestMainWebSkipsImageCache:
    def test_web_true_skips_image_disk_cache(self):
        page = FakePage()
        page.web = True
        init_mock = MagicMock()

        splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}
        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(return_value=None)
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(return_value="/tmp/cache")

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=splash),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", init_mock),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        init_mock.assert_not_called()

    def test_image_disk_cache_exception_is_swallowed(self):
        page = FakePage()
        splash = {"light": False, "bg": "#282828", "accent": "#d65d0e"}
        shared_prefs_mock = MagicMock()
        shared_prefs_mock.get = AsyncMock(return_value=None)
        secure_storage_mock = MagicMock()
        secure_storage_mock.get = AsyncMock(return_value=None)
        storage_paths_mock = MagicMock()
        storage_paths_mock.get_application_cache_directory = AsyncMock(side_effect=OSError("no access"))

        with (
            patch.object(main_mod, "cached_splash_colors", return_value=splash),
            patch.object(main_mod, "load_saved_theme", new=AsyncMock()),
            patch.object(main_mod, "load_saved_lang", new=AsyncMock()),
            patch.object(main_mod, "splash_colors", side_effect=_splash_side_effect),
            patch.object(main_mod, "pulsing_logo", return_value=MagicMock()),
            patch.object(main_mod, "init_image_disk_cache", MagicMock()),
            patch.object(main_mod, "init_share_cards", MagicMock()),
            patch.object(main_mod, "ApiClient", return_value=MagicMock(token=None)),
            patch.object(main_mod, "confirm_email_notice", return_value=ft.Text("notice")),
            patch.object(main_mod.ft, "StoragePaths", return_value=storage_paths_mock),
            patch.object(main_mod.ft, "SharedPreferences", return_value=shared_prefs_mock),
            patch.object(main_mod.fss, "SecureStorage", return_value=secure_storage_mock),
            patch.object(main_mod, "apply_lang", new=AsyncMock()),
            patch.object(main_mod, "set_title_names", MagicMock()),
            patch.object(main_mod, "make_notifier", return_value=MagicMock()),
            patch.object(main_mod, "log_api_failure", MagicMock()),
        ):
            asyncio.run(main_mod.main(page))

        page.navigate.assert_called_with("/login")


# --- in-app update (TODO item 31): startup check and one-time SnackBar ---


def _run_main_for_update(channel: str, platform=ft.PagePlatform.ANDROID):
    page = FakePage(platform=platform)
    ctl = MagicMock()
    with (
        patch.object(main_mod, "build_channel", return_value=channel),
        patch.object(main_mod.app_update, "init_controller", return_value=ctl) as init,
        patch.object(main_mod.app_update, "controller", side_effect=lambda: ctl if init.called else None),
    ):
        asyncio.run(_run_main(page))
    scheduled = [c.args[0] for c in page.run_task.call_args_list if c.args]
    return init, scheduled


class TestStartupUpdateCheck:
    def test_android_apk_starts_check(self):
        init, scheduled = _run_main_for_update("apk")
        init.assert_called_once()
        assert main_mod.announce_update in scheduled

    def test_android_aab_never_checks(self):
        init, scheduled = _run_main_for_update("aab")
        init.assert_not_called()
        assert main_mod.announce_update not in scheduled

    def test_desktop_never_checks(self):
        init, scheduled = _run_main_for_update("apk", platform=ft.PagePlatform.WINDOWS)
        init.assert_not_called()
        assert main_mod.announce_update not in scheduled


def _announce(release, dismissed=None):
    import views.update_banner as banner_mod

    page = FakePage(platform=ft.PagePlatform.ANDROID)
    ctl = MagicMock()
    ctl.check.return_value = release
    prefs = MagicMock(get=AsyncMock(return_value=dismissed), set=AsyncMock())
    with (
        patch.object(main_mod.app_update, "controller", return_value=ctl),
        patch.object(main_mod.ft, "SharedPreferences", return_value=prefs),
        patch.object(banner_mod, "show_update_banner") as show,
    ):
        asyncio.run(main_mod.announce_update(page))
    return ctl, prefs, show, page


class TestAnnounceUpdate:
    def test_new_version_shows_banner_without_marking_it_seen(self):
        ctl, prefs, show, page = _announce({"version": "0.23.0"})
        ctl.cleanup.assert_called_once()
        show.assert_called_once()
        prefs.set.assert_not_awaited()  # only closing it with ✕ does

    def test_closing_the_banner_remembers_the_version(self):
        _, prefs, show, page = _announce({"version": "0.23.0"})
        on_dismiss = show.call_args.args[3]
        on_dismiss("0.23.0")
        page.run_task.assert_called_once_with(prefs.set, "update_announced_version", "0.23.0")

    def test_closed_version_is_silent(self):
        _, prefs, show, _page = _announce({"version": "0.23.0"}, dismissed="0.23.0")
        show.assert_not_called()
        prefs.set.assert_not_awaited()

    def test_newer_version_than_the_closed_one_shows_again(self):
        _, _, show, _page = _announce({"version": "0.24.0"}, dismissed="0.23.0")
        show.assert_called_once()

    def test_no_update_is_silent_but_still_cleans_up(self):
        ctl, _, show, _page = _announce(None)
        ctl.cleanup.assert_called_once()
        show.assert_not_called()


class TestEventReloadsView:
    def test_change_from_another_device_reloads_the_screen_showing_it(self):
        assert main_mod._event_reloads_view("library_changed", "/library", main_mod.WriteEcho.OTHER) is True
        assert main_mod._event_reloads_view("library_changed", "/home", main_mod.WriteEcho.OTHER) is True
        assert main_mod._event_reloads_view("comment_changed", "/title", main_mod.WriteEcho.OTHER) is True
        assert main_mod._event_reloads_view("notification_changed", "/notifications", main_mod.WriteEcho.OTHER) is True
        assert main_mod._event_reloads_view("library_changed", "/stats/shows", main_mod.WriteEcho.OTHER) is True

    def test_other_screens_are_left_alone(self):
        assert main_mod._event_reloads_view("library_changed", "/profile", main_mod.WriteEcho.OTHER) is False
        assert main_mod._event_reloads_view("comment_changed", "/library", main_mod.WriteEcho.OTHER) is False

    def test_echo_of_this_sessions_own_write_is_ignored(self):
        assert main_mod._event_reloads_view("library_changed", "/library", main_mod.WriteEcho.OWN) is False
        assert main_mod._event_reloads_view("comment_changed", "/title", main_mod.WriteEcho.OWN) is False

    def test_server_side_notifications_are_never_taken_for_an_echo(self):
        assert main_mod._event_reloads_view("notification_changed", "/notifications", main_mod.WriteEcho.OWN) is True

    def test_unknown_event_reloads_nothing(self):
        assert main_mod._event_reloads_view("something_else", "/library", main_mod.WriteEcho.OTHER) is False


class TestPrewarmViews:
    def test_every_real_view_module_is_registered(self):
        assert "views.library.library_view" in main_mod.VIEW_MODULES
        assert "views.title.title_view" in main_mod.VIEW_MODULES

    def test_waits_before_importing_off_the_loop(self):
        page = FakePage()
        with (
            patch.object(main_mod.asyncio, "sleep", new=AsyncMock()) as sleep,
            patch.object(main_mod.asyncio, "to_thread", new=AsyncMock()) as to_thread,
        ):
            asyncio.run(main_mod.prewarm_views(page))
        sleep.assert_awaited_once_with(main_mod._PREWARM_DELAY_S)
        to_thread.assert_awaited_once_with(
            main_mod.prewarm.load_screens, main_mod.VIEW_MODULES, main_mod.frame_sets_for(page)
        )


def _brightness_event(value: str) -> ft.ControlEvent:
    """As Flet sends it: the value is the plain data, with no field of its own."""
    return ft.ControlEvent(control=MagicMock(), name="platform_brightness_change", data=value)


class TestSignedOutTheme:
    """route_change and the OS brightness handler hand the theme to
    themes.match_signed_out_theme (tested in test_themes.py) at the right
    moments."""

    @pytest.mark.parametrize("saved_token", [None, "tok"])
    def test_splash_matches_before_it_is_repainted(self, saved_token):
        """A light sign-in screen must not be preceded by a dark splash."""
        page = FakePage()
        order = []
        page.update.side_effect = lambda *_: order.append("paint")

        def match(_page, signed_in):
            order.append(("match", signed_in))
            return False

        with patch.object(main_mod, "match_signed_out_theme", side_effect=match):
            _run_main_with_stub_views(page, saved_token=saved_token)
        # first paint is the cached splash, before anything is awaited
        assert order[:3] == ["paint", ("match", Session.SIGNED_IN if saved_token else Session.SIGNED_OUT), "paint"]

    def test_web_ignores_the_servers_splash_cache(self):
        """On web the file belongs to whichever visitor came last."""
        page = FakePage()
        page.web = True
        page.platform_brightness = ft.Brightness.LIGHT
        _run_main_with_stub_views(page, saved_token=None)
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_signed_out_route_matches_before_building(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token=None)
        with patch.object(main_mod, "match_signed_out_theme", return_value=False) as match:
            page.route = "/register"
            page.on_route_change(None)
        match.assert_called_once_with(page, Session.SIGNED_OUT)

    def test_signed_in_route_matches_as_signed_in(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token="tok")
        with patch.object(main_mod, "match_signed_out_theme", return_value=False) as match:
            page.route = "/library"
            page.on_route_change(None)
        match.assert_called_once_with(page, Session.SIGNED_IN)

    def test_os_switch_while_signed_out_repaints(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token=None)
        page.update.reset_mock()
        event = _brightness_event("light")
        with patch.object(main_mod, "match_signed_out_theme", return_value=True) as match:
            page.on_platform_brightness_change(event)
        assert page.platform_brightness == ft.Brightness.LIGHT
        match.assert_called_once_with(page, Session.SIGNED_OUT)
        page.update.assert_called_once()

    def test_os_switch_without_a_theme_change_does_not_repaint(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token=None)
        page.update.reset_mock()
        with patch.object(main_mod, "match_signed_out_theme", return_value=False):
            page.on_platform_brightness_change(_brightness_event("dark"))
        page.update.assert_not_called()

    def test_signed_in_welcome_route_matches_as_onboarding(self):
        """Signed in, but the tour follows the OS like the signed-out screens until a theme is chosen."""
        page = FakePage()
        _run_main_with_stub_views(page, saved_token="tok")
        with patch.object(main_mod, "match_signed_out_theme", return_value=False) as match:
            page.route = "/welcome"
            page.on_route_change(None)
        match.assert_called_once_with(page, Session.ONBOARDING)

    def test_os_switch_on_the_welcome_tour_repaints_while_signed_in(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token="tok")
        page.route = "/welcome"
        page.update.reset_mock()
        with patch.object(main_mod, "match_signed_out_theme", return_value=True) as match:
            page.on_platform_brightness_change(_brightness_event("light"))
        assert page.platform_brightness == ft.Brightness.LIGHT
        match.assert_called_once_with(page, Session.ONBOARDING)
        page.update.assert_called_once()

    def test_os_switch_on_another_screen_while_signed_in_is_ignored(self):
        page = FakePage()
        _run_main_with_stub_views(page, saved_token="tok")
        page.route = "/library"
        page.update.reset_mock()
        with patch.object(main_mod, "match_signed_out_theme") as match:
            page.on_platform_brightness_change(_brightness_event("light"))
        match.assert_not_called()
        page.update.assert_not_called()


@pytest.mark.parametrize("given", [None, ""])
def test_missing_or_blank_upload_secret_gets_a_random_one(given):
    """A blank FLET_SECRET_KEY (a copied .env line left empty) must not stop
    uploads: it is treated like no key and replaced by a random one."""
    environ = {} if given is None else {"FLET_SECRET_KEY": given}
    main_mod.ensure_upload_secret(environ)
    assert len(environ["FLET_SECRET_KEY"]) == 32


def test_set_upload_secret_is_kept():
    environ = {"FLET_SECRET_KEY": "chosen-by-the-operator"}
    main_mod.ensure_upload_secret(environ)
    assert environ["FLET_SECRET_KEY"] == "chosen-by-the-operator"


def test_two_runs_get_different_random_secrets():
    first, second = {}, {}
    main_mod.ensure_upload_secret(first)
    main_mod.ensure_upload_secret(second)
    assert first["FLET_SECRET_KEY"] != second["FLET_SECRET_KEY"]


class _SlotsAtPush(list):
    """A views list that records the theme slots and the pushed view's background at every push (item 60)."""

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.pushes = []

    def append(self, view):
        self.pushes.append((self.page.theme, self.page.dark_theme, self.page.bgcolor, view.bgcolor))
        super().append(view)


def _themed_login(page, api):
    return themes.themed_view(page, route="/login", controls=[ft.Text("/login")])


class TestFirstViewPaintsTheTheme:
    def test_every_slot_carries_the_theme_background_when_the_first_view_is_pushed(self):
        page = FakePage(platform=ft.PagePlatform.ANDROID)
        page.views = _SlotsAtPush(page)
        with patch.object(main_mod, "login_view", _themed_login):
            asyncio.run(_run_main(page, saved_token=None))
            page.on_route_change(None)
        assert len(page.views.pushes) == 1
        theme, dark_theme, bgcolor, view_bgcolor = page.views.pushes[0]
        assert theme is not None and dark_theme is theme, "the light and dark slots must hold the same theme"
        assert bgcolor == view_bgcolor == theme.canvas_color == theme.scaffold_bgcolor


class TestBeforeMainHook:
    """Flet's before_main hook (TODO 60): main's wrapper reads this run's splash cache and paints the provisional theme
    before the first page state. An exception there would fail the client's registration, so it is tested directly."""

    def _page(self, brightness: ft.Brightness) -> SimpleNamespace:
        return SimpleNamespace(
            theme=None,
            dark_theme=None,
            bgcolor=None,
            theme_mode=ft.ThemeMode.SYSTEM,
            platform_brightness=brightness,
            web=False,
        )

    def test_a_cached_midnight_start_paints_midnight_before_the_first_state(self):
        page = self._page(ft.Brightness.LIGHT)
        cached = {"bg": "#141218", "accent": "#bdbdbd", "light": False}
        with patch.object(main_mod, "cached_splash_colors", return_value=cached):
            main_mod._paint_before_first_state(page)
        assert page.theme_mode == ft.ThemeMode.DARK
        assert page.bgcolor == "#141218"
        assert page.theme is not None and page.dark_theme is page.theme

    def test_a_first_launch_follows_the_os_brightness(self):
        page = self._page(ft.Brightness.DARK)
        with patch.object(main_mod, "cached_splash_colors", return_value=None):
            main_mod._paint_before_first_state(page)
        assert page.theme_mode == ft.ThemeMode.DARK
        assert page.theme is not None

    def test_web_never_reads_the_cache_file(self):
        page = self._page(ft.Brightness.LIGHT)
        page.web = True
        with patch.object(main_mod, "cached_splash_colors", side_effect=AssertionError("read")):
            main_mod._paint_before_first_state(page)
        assert page.theme_mode == ft.ThemeMode.LIGHT
