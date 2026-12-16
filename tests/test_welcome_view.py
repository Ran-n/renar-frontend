#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:03:13.966228
Revised: 2026/12/13 23:31:09.930972

Tests for views/auth/welcome_view.py: the pixel-to-Alignment-fraction
conversion and the full onboarding tour (view construction, per-step
rendering, navigation callbacks, spotlight mask, and finish flow), plus the
tour's look (which theme it is shown in, and that a device switch repaints
the same page) and the contrast of every text and icon pair in both looks.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B39 lands (the view it tests is split there).

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from api_client import ApiClient
from api_params import ProfileUpdate
from branding.themes import (
    DEFAULT_THEME,
    SIGNED_OUT_LIGHT_THEME,
    Session,
    _shift,
    contrast_on,
    match_signed_out_theme,
    relative_luminance,
)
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
        self.web = False
        self.platform = None  # no boot screen (branding/boot_look.py), as on a desktop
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
        api.update_profile.assert_called_with(ProfileUpdate(has_seen_welcome=True))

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

    def test_a_failed_save_is_logged_once_by_the_error_handler_and_the_tour_still_leaves(self, monkeypatch, caplog):
        navigated = []
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: navigated.append(route))
        api = make_api()
        api.update_profile.side_effect = RuntimeError("server down")
        view = welcome_view(FakePage(), api)
        next_btn = _get_next_button(view)
        for _ in range(7):
            next_btn.on_click(None)
        assert navigated == ["/home"]
        # api_error_message logs the failure (once, at error level for an unknown one); the welcome screen adds none
        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert [r.name for r in errors] == ["views.ui"]
        assert not [r for r in caplog.records if r.name == "views.auth.welcome_view" and r.levelno >= logging.WARNING]

    def test_a_successful_save_logs_no_warning(self, monkeypatch, caplog):
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: None)
        view = welcome_view(FakePage(), make_api())
        next_btn = _get_next_button(view)
        for _ in range(7):
            next_btn.on_click(None)
        assert not [r for r in caplog.records if r.levelno == logging.WARNING]

    def test_tapping_the_logo_on_the_home_step_advances_the_tour(self, monkeypatch):
        monkeypatch.setattr("views.auth.welcome_view.navigate_safe", lambda page, route: None)
        view = welcome_view(FakePage(), make_api())
        _get_next_button(view).on_click(None)  # intro -> home step
        title_text = _get_col(view).controls[3]
        home_title = title_text.value
        top_bar = _get_root_stack(view).controls[0].controls[0]
        logo_box = next(c for c in top_bar.content.controls if isinstance(c, ft.Container) and c.on_click is not None)
        logo_box.on_click(None)
        assert title_text.value != home_title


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


def _tour_page(brightness: ft.Brightness, theme: str = DEFAULT_THEME, chosen: bool = False) -> FakePage:
    page = FakePage()
    page.window = MagicMock(parent=None)
    page.platform_brightness = brightness
    page._renar_theme = theme
    page._renar_custom_theme = None
    page._renar_theme_chosen = chosen
    return page


def _match_for_tour(page: FakePage, session: Session = Session.ONBOARDING) -> bool:
    """What main.py does for the tour when it is built or the OS switches: Session.ONBOARDING."""
    with (
        patch("branding.sync_logo_theme"),
        patch("branding.themes.cache_splash_colors"),
        patch("os.path.isfile", return_value=False),
    ):
        return match_signed_out_theme(page, session)


class TestTourLook:
    """The look the tour is shown in: the device's until a theme is chosen, the chosen theme's after that."""

    def test_no_theme_chosen_on_a_light_device_shows_gruvbox_light(self):
        page = _tour_page(ft.Brightness.LIGHT)
        assert _match_for_tour(page) is True
        assert page._renar_theme == SIGNED_OUT_LIGHT_THEME
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_no_theme_chosen_on_a_dark_device_keeps_gruvbox_soft(self):
        page = _tour_page(ft.Brightness.DARK)
        assert _match_for_tour(page) is False
        assert page._renar_theme == DEFAULT_THEME
        assert page.theme_mode == ft.ThemeMode.DARK

    def test_a_chosen_theme_is_its_own_look_on_any_device(self):
        page = _tour_page(ft.Brightness.LIGHT, theme="nord", chosen=True)
        assert _match_for_tour(page) is False
        assert page._renar_theme == "nord"
        assert page.theme_mode == ft.ThemeMode.DARK

    def test_the_theme_after_the_tour_is_the_signed_in_default_again(self):
        """The tour's look is only for the tour: once signed in and off the tour, the default comes back."""
        page = _tour_page(ft.Brightness.LIGHT)
        _match_for_tour(page)
        assert _match_for_tour(page, Session.SIGNED_IN) is True
        assert page._renar_theme == DEFAULT_THEME


class TestRecolourKeepsThePage:
    """A device switch while the tour is open repaints it in place: the same view, on the same page."""

    def test_switch_keeps_the_view_and_the_page(self):
        page = _tour_page(ft.Brightness.LIGHT)
        _match_for_tour(page)
        view = welcome_view(page, make_api())
        for _ in range(3):
            _get_next_button(view).on_click(None)
        title_before = _get_col(view).controls[3].value
        dots_before = len(_get_col(view).controls[9].controls)

        page.platform_brightness = ft.Brightness.DARK
        assert _match_for_tour(page) is True

        assert _get_col(view).controls[3].value == title_before
        assert len(_get_col(view).controls[9].controls) == dots_before
        assert page.theme_mode == ft.ThemeMode.DARK

    def test_switching_back_restores_the_light_look(self):
        page = _tour_page(ft.Brightness.DARK)
        _match_for_tour(page)
        welcome_view(page, make_api())
        page.platform_brightness = ft.Brightness.LIGHT
        _match_for_tour(page)
        page.platform_brightness = ft.Brightness.DARK
        _match_for_tour(page)
        assert page.theme_mode == ft.ThemeMode.DARK


# The resolved colours of the two looks, read off the tour in the web build (uv run web, Gruvbox light and dark).
# Each role is either declared in themes.py's ColorScheme (surface, on_surface, on_surface_variant,
# primary_container, on_primary_container) or derived by Flet from the seed (surface_container_high, the panel).
RESOLVED_LOOKS = {
    "light": {
        "surface": "#fbf1c7",
        "surface_container_high": "#f3e6da",
        "on_surface": "#3c3836",
        "on_surface_variant": "#7c6f64",
        "primary_container": "#d5c4a1",
        "on_primary_container": "#282828",
    },
    "dark": {
        "surface": "#282828",
        "surface_container_high": "#2e2921",
        "on_surface": "#ebdbb2",
        "on_surface_variant": "#a89984",
        "primary_container": "#504945",
        "on_primary_container": "#fbf1c7",
    },
}

# (text or icon role, ground role, minimum ratio, where it is used). Text is 4.5:1, icons and dots 3:1.
TOUR_PAIRS = [
    ("_ROLE_TEXT", "_ROLE_BG", 4.5, "title, description, hint, Previous and Skip"),
    ("_ROLE_TEXT", "_ROLE_PANEL", 4.5, "top bar title, tab and Home bar labels"),
    ("_ROLE_ON_ACCENT", "_ROLE_ACCENT", 4.5, "Next label"),
    ("_ROLE_ON_ACCENT", "_ROLE_ACCENT", 3.0, "selected tab icon"),
    ("_ROLE_TEXT", "_ROLE_BG", 3.0, "active dot"),
    ("_ROLE_TEXT_DIM", "_ROLE_BG", 3.0, "inactive dots"),
    ("_ROLE_TEXT_DIM", "_ROLE_PANEL", 3.0, "unselected tab and Home bar icons"),
]

_ROLE_TO_RESOLVED = {
    "_ROLE_BG": "surface",
    "_ROLE_PANEL": "surface_container_high",
    "_ROLE_TEXT": "on_surface",
    "_ROLE_TEXT_DIM": "on_surface_variant",
    "_ROLE_ACCENT": "primary_container",
    "_ROLE_ON_ACCENT": "on_primary_container",
}


def _ratio(a: str, b: str) -> float:
    hi, lo = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class TestTourContrast:
    @pytest.mark.parametrize("look", sorted(RESOLVED_LOOKS))
    @pytest.mark.parametrize(("text_role", "ground_role", "minimum", "used"), TOUR_PAIRS, ids=lambda v: str(v)[:20])
    def test_every_pair_meets_its_minimum_in_both_looks(self, look, text_role, ground_role, minimum, used):
        colours = RESOLVED_LOOKS[look]
        text = colours[_ROLE_TO_RESOLVED[text_role]]
        ground = colours[_ROLE_TO_RESOLVED[ground_role]]
        ratio = _ratio(text, ground)
        assert ratio >= minimum, f"{look}: {used} is {ratio:.2f}:1 ({text} on {ground})"

    def test_every_role_the_tour_uses_has_a_resolved_colour(self):
        from views.auth import welcome_view as wv

        roles = {name for name in dir(wv) if name.startswith("_ROLE_")}
        assert roles == set(_ROLE_TO_RESOLVED)

    @pytest.mark.parametrize("primary", ["#8c8c8c", "#ffffff", "#000000", "#fabd2f", "#2a6df4", "#777777"])
    @pytest.mark.parametrize("light", [True, False])
    def test_text_on_the_accent_holds_for_a_custom_primary(self, primary, light):
        """A user's own primary colour: the accent container and the text on it are built together (see
        build_theme_from_palette), so the Next label and the selected tab stay readable whatever the colour."""
        toward = "#ffffff" if light else "#000000"
        container = _shift(primary, toward, 0.55)
        assert _ratio(contrast_on(container), container) >= 4.5

    def test_no_fixed_palette_is_left_in_the_source(self):
        from pathlib import Path

        import views.auth.welcome_view as wv

        source = Path(wv.__file__).read_text(encoding="utf-8")
        assert "GRUVBOX" not in source
        assert "_GB_" not in source
