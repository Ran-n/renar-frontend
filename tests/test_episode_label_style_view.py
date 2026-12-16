#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/14 04:43:12.929887

Tests for views/home/episode_label_style_view.py.

Covers:
- episode_label_style_view() construction — route, appbar, back button.
- fill() for non-premium users: default style selected, premium styles locked
  and navigating to /premium on click.
- fill() for premium users: custom style selected, all options unlocked.
- choose_style() — no-op for current style, calls update_profile otherwise,
  invalidates home cache on success (via on_synced).
- load() error paths — ApiError (including 401), generic Exception.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_social import route_to_navigate

from api_client import ApiClient, ApiError
from api_params import ProfileUpdate
from views.home.episode_label_style_view import episode_label_style_view


def _page_without_thread() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    route_to_navigate(page)
    page.navigate = MagicMock()
    page.views = []
    page.show_dialog = lambda d: None
    page.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a: None, get=lambda *a: None))
    return page


def fake_page() -> SimpleNamespace:
    """A page whose worker threads run at once, inline."""
    page = _page_without_thread()
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return page


def fake_page_with_parked_threads() -> SimpleNamespace:
    """A page whose worker threads are accepted and never run, as while a load is still in flight."""
    page = _page_without_thread()
    page.run_thread = lambda fn, *a, **k: None
    return page


def make_api(user: dict | None = None, error: Exception | None = None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    api.token = "tok"
    api.cache_get.return_value = None
    api.cache_invalidate.return_value = None
    api.update_profile.return_value = None
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = user or {"is_premium": False}
    return api


NON_PREMIUM_USER = {"is_premium": False}

PREMIUM_USER_LITERAL = {"is_premium": True, "episode_label_style": "literal"}


def _content(view: ft.View) -> ft.Column:
    return view.controls[0]


class TestEpisodeLabelStyleViewConstruction:
    def test_route(self):
        view = episode_label_style_view(fake_page(), make_api())
        assert view.route == "/episode-label-style"

    def test_appbar_title(self):
        view = episode_label_style_view(fake_page(), make_api())
        assert view.appbar.title.value == "Episode label"

    def test_leading_is_icon_button(self):
        view = episode_label_style_view(fake_page(), make_api())
        assert isinstance(view.appbar.leading, ft.IconButton)

    def test_back_button_navigates_to_profile(self):
        page = fake_page()
        view = episode_label_style_view(page, make_api())
        view.appbar.leading.on_click(SimpleNamespace())
        page.navigate.assert_called_with("/profile")

    def test_single_control_which_is_column(self):
        view = episode_label_style_view(fake_page(), make_api())
        assert len(view.controls) == 1
        assert isinstance(view.controls[0], ft.Column)

    def test_api_me_called_during_construction(self):
        api = make_api()
        episode_label_style_view(fake_page(), api)
        api.me.assert_called_once()


class TestFillNonPremium:
    def _build(self):
        api = make_api(user=NON_PREMIUM_USER)
        page = fake_page()
        view = episode_label_style_view(page, api)
        return view, api, page, _content(view)

    def test_content_has_description_plus_four_options(self):
        _, _, _, content = self._build()
        assert len(content.controls) == 5

    def test_first_control_is_description_text(self):
        _, _, _, content = self._build()
        assert isinstance(content.controls[0], ft.Text)

    def test_all_option_containers(self):
        _, _, _, content = self._build()
        for ctrl in content.controls[1:]:
            assert isinstance(ctrl, ft.Container)

    def test_first_option_cross_is_selected_has_border(self):
        _, _, _, content = self._build()
        cross_option = content.controls[1]
        assert cross_option.border is not None

    def test_premium_options_have_reduced_opacity(self):
        _, _, _, content = self._build()
        for ctrl in content.controls[2:]:
            assert ctrl.opacity < 1.0

    def test_cross_option_has_full_opacity(self):
        _, _, _, content = self._build()
        assert content.controls[1].opacity == 1.0


class TestFillPremium:
    def _build(self):
        api = make_api(user=PREMIUM_USER_LITERAL)
        page = fake_page()
        view = episode_label_style_view(page, api)
        return view, api, page, _content(view)

    def test_all_options_have_full_opacity(self):
        _, _, _, content = self._build()
        for ctrl in content.controls[1:]:
            assert ctrl.opacity == 1.0

    def test_literal_option_is_selected_has_border(self):
        # EPISODE_LABEL_STYLES order: cross(1), standard(2), literal(3), verbose(4)
        _, _, _, content = self._build()
        literal_option = content.controls[3]
        assert literal_option.border is not None

    def test_non_selected_options_have_no_border(self):
        _, _, _, content = self._build()
        for idx in (1, 2, 4):
            assert content.controls[idx].border is None


class TestChooseStyle:
    def test_clicking_current_style_does_not_call_update_profile(self):
        api = make_api(user=NON_PREMIUM_USER)
        page = fake_page()
        view = episode_label_style_view(page, api)
        api.update_profile.reset_mock()
        # cross is selected and unlocked for non-premium; clicking it is a no-op
        content = _content(view)
        content.controls[1].on_click(SimpleNamespace())
        api.update_profile.assert_not_called()

    def test_clicking_locked_premium_option_navigates_to_premium(self):
        api = make_api(user=NON_PREMIUM_USER)
        page = fake_page()
        view = episode_label_style_view(page, api)
        content = _content(view)
        # standard (index 2) is premium-only, locked for free user
        content.controls[2].on_click(SimpleNamespace())
        page.navigate.assert_called_with("/premium")

    def test_clicking_different_unlocked_style_calls_update_profile(self):
        api = make_api(user=PREMIUM_USER_LITERAL)
        page = fake_page()
        view = episode_label_style_view(page, api)
        api.update_profile.reset_mock()
        content = _content(view)
        # cross (index 1) is not current for premium user with literal selected
        content.controls[1].on_click(SimpleNamespace())
        api.update_profile.assert_called_once()

    def test_on_synced_invalidates_home_cache(self):
        api = make_api(user=PREMIUM_USER_LITERAL)
        page = fake_page()
        view = episode_label_style_view(page, api)
        api.cache_invalidate.reset_mock()
        content = _content(view)
        content.controls[1].on_click(SimpleNamespace())
        api.cache_invalidate.assert_called_with("home")

    def test_choose_style_calls_update_profile_with_correct_key(self):
        api = make_api(user=PREMIUM_USER_LITERAL)
        page = fake_page()
        view = episode_label_style_view(page, api)
        api.update_profile.reset_mock()
        content = _content(view)
        # verbose (index 4) is not "literal"
        content.controls[4].on_click(SimpleNamespace())
        api.update_profile.assert_called_once_with(ProfileUpdate(episode_label_style="verbose"))


class TestNewestPickWins:
    def test_picks_made_while_one_is_on_its_way_are_saved_in_order_and_the_last_one_stays(self):
        api = make_api(user=PREMIUM_USER_LITERAL)
        page = fake_page()
        view = episode_label_style_view(page, api)
        content = _content(view)
        api.update_profile.reset_mock()
        sent: list[str] = []

        def answer(payload):
            sent.append(payload.episode_label_style)
            if len(sent) == 1:
                content.controls[4].on_click(SimpleNamespace())  # a second pick while the first is on its way
            return None

        api.update_profile.side_effect = answer
        content.controls[1].on_click(SimpleNamespace())
        assert sent == ["cross", "verbose"]
        api.cache_invalidate.assert_called_with("home")


class TestLoadErrors:
    def test_api_error_shows_error_text(self):
        api = make_api(error=ApiError(500, "The server is busy, please try again"))
        view = episode_label_style_view(fake_page(), api)
        content = _content(view)
        assert len(content.controls) == 1
        failure = content.controls[0]
        assert isinstance(failure, ft.Column)
        assert failure.controls[0].color == ft.Colors.ERROR
        assert failure.controls[0].value == "The server is busy, please try again"
        assert isinstance(failure.controls[1], ft.OutlinedButton)  # Try again

    def test_401_error_calls_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        episode_label_style_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_network_error_shows_error_text(self):
        api = make_api(error=ConnectionError("unreachable"))
        view = episode_label_style_view(fake_page(), api)
        content = _content(view)
        assert len(content.controls) == 1
        assert isinstance(content.controls[0], ft.Column)
        assert content.controls[0].controls[0].color == ft.Colors.ERROR
        assert isinstance(content.controls[0].controls[1], ft.OutlinedButton)  # Try again

    def test_loading_spinner_shown_when_run_thread_is_noop(self):
        api = make_api()
        page = fake_page_with_parked_threads()
        view = episode_label_style_view(page, api)
        content = _content(view)
        assert len(content.controls) == 1
