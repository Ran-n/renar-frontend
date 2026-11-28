#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:03:13.966228
Revised: 2026/11/25 11:34:48.932461

Tests for views/auth/welcome_view.py: the pixel-to-Alignment-fraction
conversion and the full onboarding tour (view construction, per-step
rendering, navigation callbacks, spotlight mask, and finish flow).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest

from api_client import ApiClient
from i18n.translations import TRANSLATIONS
from views.auth.welcome_view import (
    _mock_bottom_tabs,
    _mock_home_bottom_bar,
    _mock_top_bar,
    _spot_alignment,
    _steps,
    welcome_view,
)


class FakePage:
    """Real class (not SimpleNamespace) so that branding.logo's WeakKeyDictionary accepts it."""

    def __init__(self):
        self._renar_lang = "en"
        self.theme_mode = ft.ThemeMode.DARK
        self.width = 480
        self.height = 850
        self.update = lambda: None
        self.run_thread = lambda fn, *a, **k: fn(*a, **k)
        self.run_task = lambda fn, *a, **k: None
        self.navigate = lambda route: None
        self.show_dialog = lambda d: None
        self.session = SimpleNamespace(store=SimpleNamespace(set=lambda *a, **k: None, get=lambda *a, **k: None))


def make_api(**overrides) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.me.return_value = {"home_on_launch": True}
    api.update_profile.return_value = {}
    for k, v in overrides.items():
        getattr(api, k).return_value = v
    return api


def _get_root_stack(view: ft.View) -> ft.Stack:
    return view.controls[0]


def _get_content_layer(view: ft.View) -> ft.Container:
    return _get_root_stack(view).controls[2]


def _get_col(view: ft.View) -> ft.Column:
    return _get_content_layer(view).content.content


def _get_nav_row(view: ft.View) -> ft.Row:
    return _get_col(view).controls[-1]


def _get_next_button(view: ft.View) -> ft.FilledButton:
    return _get_nav_row(view).controls[1]


def _get_prev_button(view: ft.View):
    return _get_nav_row(view).controls[0].controls[0]


def _get_skip_button(view: ft.View):
    return _get_nav_row(view).controls[0].controls[1]


class TestSpotAlignment:
    def test_top_left_corner_is_minus_one_minus_one(self):
        a = _spot_alignment(0, 0, 1000, 800)
        assert a.x == pytest.approx(-1.0)
        assert a.y == pytest.approx(-1.0)

    def test_bottom_right_corner_is_one_one(self):
        a = _spot_alignment(1000, 800, 1000, 800)
        assert a.x == pytest.approx(1.0)
        assert a.y == pytest.approx(1.0)

    def test_center_is_zero_zero(self):
        a = _spot_alignment(500, 400, 1000, 800)
        assert a.x == pytest.approx(0.0)
        assert a.y == pytest.approx(0.0)

    def test_target_outside_the_page_clamps_to_the_edge(self):
        a = _spot_alignment(-500, 2000, 1000, 800)
        assert a.x == pytest.approx(-1.0)
        assert a.y == pytest.approx(1.0)


class TestSteps:
    def test_returns_seven_steps(self):
        steps = _steps(lambda s: s)
        assert len(steps) == 7

    def test_first_step_is_intro(self):
        steps = _steps(lambda s: s)
        assert steps[0][0] == "intro"

    def test_second_step_is_home(self):
        steps = _steps(lambda s: s)
        assert steps[1][0] == "home"

    def test_remaining_steps_are_tabs(self):
        steps = _steps(lambda s: s)
        for kind, _, _, _ in steps[2:]:
            assert kind == "tab"

    def test_tab_indices_cover_zero_to_four(self):
        steps = _steps(lambda s: s)
        tab_indices = [tab_index for kind, tab_index, _, _ in steps if kind == "tab"]
        assert tab_indices == list(range(5))


class TestMockTopBar:
    def test_returns_container(self):
        bar = _mock_top_bar(FakePage(), "Home", None)
        assert isinstance(bar, ft.Container)

    def test_title_text_appears_in_row(self):
        bar = _mock_top_bar(FakePage(), "Library", None)
        row = bar.content
        texts = [c for c in row.controls if isinstance(c, ft.Text)]
        assert any(t.value == "Library" for t in texts)

    def test_on_tap_wired_to_logo_box(self):
        tapped = []
        bar = _mock_top_bar(FakePage(), "Home", lambda e: tapped.append(1))
        row = bar.content
        logo_box = next(c for c in row.controls if isinstance(c, ft.Container) and c.on_click is not None)
        logo_box.on_click(None)
        assert tapped == [1]


class TestMockBottomTabs:
    def test_returns_container(self):
        bar = _mock_bottom_tabs(0, lambda s: s, None)
        assert isinstance(bar, ft.Container)

    def test_has_five_items_in_row(self):
        bar = _mock_bottom_tabs(0, lambda s: s, None)
        assert len(bar.content.controls) == 5

    def test_selected_item_has_fill_color(self):
        bar = _mock_bottom_tabs(0, lambda s: s, None)
        first_item = bar.content.controls[0]
        icon_box = first_item.content.controls[0]
        assert icon_box.bgcolor is not None

    def test_unselected_items_have_no_bgcolor(self):
        bar = _mock_bottom_tabs(0, lambda s: s, None)
        for item in bar.content.controls[1:]:
            icon_box = item.content.controls[0]
            assert icon_box.bgcolor is None

    def test_on_tap_wired_to_each_item(self):
        tapped = []
        bar = _mock_bottom_tabs(1, lambda s: s, lambda e: tapped.append(1))
        for item in bar.content.controls:
            item.on_click(None)
        assert len(tapped) == 5


class TestMockHomeBottomBar:
    def test_returns_container(self):
        bar = _mock_home_bottom_bar(lambda s: s, None)
        assert isinstance(bar, ft.Container)

    def test_has_five_items(self):
        bar = _mock_home_bottom_bar(lambda s: s, None)
        assert len(bar.content.controls) == 5

    def test_all_items_have_columns_for_content(self):
        bar = _mock_home_bottom_bar(lambda s: s, None)
        for item in bar.content.controls:
            assert isinstance(item.content, ft.Column)

    def test_on_tap_wired_to_each_item(self):
        tapped = []
        bar = _mock_home_bottom_bar(lambda s: s, lambda e: tapped.append(1))
        for item in bar.content.controls:
            item.on_click(None)
        assert len(tapped) == 5


class TestWelcomeViewConstruction:
    def test_route_is_welcome(self):
        view = welcome_view(FakePage(), make_api())
        assert view.route == "/welcome"

    def test_root_control_is_stack(self):
        view = welcome_view(FakePage(), make_api())
        assert isinstance(view.controls[0], ft.Stack)

    def test_stack_has_three_layers(self):
        view = welcome_view(FakePage(), make_api())
        assert len(view.controls[0].controls) == 3

    def test_api_me_called_to_get_home_on_launch(self):
        api = make_api()
        welcome_view(FakePage(), api)
        api.me.assert_called_once()

    def test_api_me_error_is_handled_gracefully(self):
        api = make_api()
        api.me.side_effect = RuntimeError("no network")
        view = welcome_view(FakePage(), api)
        assert view.route == "/welcome"


class TestWelcomeViewNavigation:
    def test_next_button_advances_step(self):
        view = welcome_view(FakePage(), make_api())
        title_text = _get_col(view).controls[3]
        initial_title = title_text.value
        _get_next_button(view).on_click(None)
        assert title_text.value != initial_title

    def test_prev_button_does_nothing_on_first_step(self):
        view = welcome_view(FakePage(), make_api())
        title_text = _get_col(view).controls[3]
        initial_title = title_text.value
        _get_prev_button(view).on_click(None)
        assert title_text.value == initial_title

    def test_prev_button_goes_back_after_next(self):
        view = welcome_view(FakePage(), make_api())
        title_text = _get_col(view).controls[3]
        initial_title = title_text.value
        _get_next_button(view).on_click(None)
        assert title_text.value != initial_title
        _get_prev_button(view).on_click(None)
        assert title_text.value == initial_title

    def test_skip_button_triggers_finish(self, monkeypatch):
        navigated = []
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: navigated.append(route))
        view = welcome_view(FakePage(), make_api())
        _get_skip_button(view).on_click(None)
        assert any(r in navigated for r in ["/home", "/library"])

    def test_next_on_last_step_triggers_finish(self, monkeypatch):
        navigated = []
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: navigated.append(route))
        view = welcome_view(FakePage(), make_api())
        next_btn = _get_next_button(view)
        for _ in range(7):
            next_btn.on_click(None)
        assert any(r in navigated for r in ["/home", "/library"])

    def test_finish_calls_update_profile(self, monkeypatch):
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: None)
        api = make_api()
        view = welcome_view(FakePage(), api)
        next_btn = _get_next_button(view)
        for _ in range(7):
            next_btn.on_click(None)
        api.update_profile.assert_called_with(has_seen_welcome=True)

    def test_finish_navigates_to_library_when_home_on_launch_false(self, monkeypatch):
        navigated = []
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: navigated.append(route))
        api = make_api()
        api.me.return_value = {"home_on_launch": False}
        view = welcome_view(FakePage(), api)
        next_btn = _get_next_button(view)
        for _ in range(7):
            next_btn.on_click(None)
        assert "/library" in navigated

    def test_finish_busy_prevents_double_submit(self, monkeypatch):
        """busy guard only blocks concurrent calls; with a non-executing run_thread
        (simulating work still in-flight) a second click must be ignored."""
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: None)
        page = FakePage()
        view = welcome_view(page, make_api())  # synchronous run_thread so load() runs

        run_thread_calls: list = []
        page.run_thread = lambda fn, *a, **k: run_thread_calls.append(fn)  # capture, don't run

        next_btn = _get_next_button(view)
        for _ in range(6):
            next_btn.on_click(None)
        next_btn.on_click(None)  # last step → finish() → busy=True, work queued
        next_btn.on_click(None)  # blocked by busy guard while work is "in flight"
        assert len(run_thread_calls) == 1

    def test_finish_on_error_still_navigates(self, monkeypatch):
        navigated = []
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: navigated.append(route))
        api = make_api()
        api.update_profile.side_effect = RuntimeError("server down")
        view = welcome_view(FakePage(), api)
        next_btn = _get_next_button(view)
        for _ in range(7):
            next_btn.on_click(None)
        assert any(r in navigated for r in ["/home", "/library"])


class TestWelcomeViewSpotlight:
    def _build_at_step(self, step_index: int) -> ft.View:
        view = welcome_view(FakePage(), make_api())
        next_btn = _get_next_button(view)
        for _ in range(step_index):
            next_btn.on_click(None)
        return view

    def test_intro_step_spotlight_has_solid_bgcolor(self):
        view = self._build_at_step(0)
        spotlight = _get_root_stack(view).controls[1]
        assert spotlight.bgcolor is not None

    def test_home_step_spotlight_uses_radial_gradient(self):
        view = self._build_at_step(1)
        spotlight = _get_root_stack(view).controls[1]
        assert isinstance(spotlight.gradient, ft.RadialGradient)

    def test_tab_step_spotlight_uses_radial_gradient(self):
        view = self._build_at_step(2)
        spotlight = _get_root_stack(view).controls[1]
        assert isinstance(spotlight.gradient, ft.RadialGradient)

    def test_home_step_chrome_has_two_bars(self):
        view = self._build_at_step(1)
        chrome = _get_root_stack(view).controls[0]
        assert len(chrome.controls) == 2

    def test_tab_step_chrome_has_two_bars(self):
        view = self._build_at_step(2)
        chrome = _get_root_stack(view).controls[0]
        assert len(chrome.controls) == 2

    def test_intro_step_chrome_is_empty(self):
        view = self._build_at_step(0)
        chrome = _get_root_stack(view).controls[0]
        assert len(chrome.controls) == 0

    def test_page_size_fallback_when_page_dimensions_are_none(self):
        page = FakePage()
        page.width = None
        page.height = None
        view = welcome_view(page, make_api())
        next_btn = _get_next_button(view)
        next_btn.on_click(None)
        spotlight = _get_root_stack(view).controls[1]
        assert isinstance(spotlight.gradient, ft.RadialGradient)


class TestWelcomeViewDots:
    def test_dots_count_matches_step_count(self):
        view = welcome_view(FakePage(), make_api())
        col = _get_col(view)
        dots_row = col.controls[9]
        assert len(dots_row.controls) == 7

    def test_first_dot_highlighted_on_intro(self):
        view = welcome_view(FakePage(), make_api())
        dots_row = _get_col(view).controls[9]
        first_dot = dots_row.controls[0]
        rest = dots_row.controls[1:]
        assert first_dot.bgcolor != rest[0].bgcolor

    def test_prev_button_invisible_on_first_step(self):
        view = welcome_view(FakePage(), make_api())
        assert _get_prev_button(view).visible is False

    def test_prev_button_visible_after_advance(self):
        view = welcome_view(FakePage(), make_api())
        _get_next_button(view).on_click(None)
        assert _get_prev_button(view).visible is True

    def test_skip_button_invisible_on_last_step(self):
        view = welcome_view(FakePage(), make_api())
        next_btn = _get_next_button(view)
        for _ in range(6):
            next_btn.on_click(None)
        assert _get_skip_button(view).visible is False

    def test_next_button_shows_get_started_on_last_step(self):
        view = welcome_view(FakePage(), make_api())
        next_btn = _get_next_button(view)
        for _ in range(6):
            next_btn.on_click(None)
        assert next_btn.content.value == "Get Started"


def test_mock_bar_titles_are_in_the_users_language():
    """Regression: the tour named the tabs in English in every language."""
    page = FakePage()
    page._renar_lang = "gl"
    view = welcome_view(page, make_api())
    titles = set()
    for _step in range(5):
        _get_next_button(view).on_click(None)
        titles.update(_texts(_get_root_stack(view).controls[0]))
    assert TRANSLATIONS["gl"]["Home"] in titles
    assert TRANSLATIONS["gl"]["Stats"] in titles
    assert not titles & {"Home", "Stats", "Explore", "Library"}


def _texts(control):
    if isinstance(control, ft.Text):
        yield control.value
    for child in [
        getattr(control, "content", None),
        getattr(control, "title", None),
        *(getattr(control, "controls", None) or []),
    ]:
        if isinstance(child, ft.Control):
            yield from _texts(child)


def test_the_text_and_buttons_keep_clear_of_the_system_bars():
    """The mock bars behind them stay edge to edge."""
    view = welcome_view(FakePage(), make_api())
    assert isinstance(_get_content_layer(view).content, ft.SafeArea)
    chrome, spotlight = _get_root_stack(view).controls[:2]
    assert not isinstance(chrome, ft.SafeArea) and not isinstance(spotlight, ft.SafeArea)
