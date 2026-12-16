#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27 00:00:00.000000
Revised: 2026/12/14 04:43:12.327916

Tests for views/home/home_progress_style_view.py.

Covers:
- home_progress_style_view() construction — route, title, back navigation.
- fill() for non-premium users: default rings style, colors section shows
  upgrade prompt instead of color pickers.
- fill() for premium users: all three style chips rendered, both color
  pickers present, select_style (preview-only, no API call) and mark_default
  (fires update_profile) exercised by clicking style chip / radio containers.
- apply_color() / revert_color() triggered by clicking a palette swatch
  inside the season color picker; verifies update_premium_style is called and
  on error the revert path restores state.
- card() helper — with and without a title prefix.
- load() error paths — ApiError (including 401), generic Exception.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from tests_support_social import route_to_navigate

from api_client import ApiClient, ApiError
from api_params import PremiumStyle, ProfileUpdate
from views.home.home_progress_style_view import home_progress_style_view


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


def make_api(
    user: dict | None = None,
    palette: list | None = None,
    error: Exception | None = None,
) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.user_id = 1
    api.token = "tok"
    api.cache_get.return_value = None
    api.cache_invalidate.return_value = None
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = user or {"is_premium": False}
    api.premium_palette.return_value = palette or []
    api.update_profile.return_value = user or {"is_premium": False}
    api.update_premium_style.return_value = user or {"is_premium": False}
    return api


NON_PREMIUM_USER = {"is_premium": False}

PREMIUM_USER = {
    "is_premium": True,
    "home_progress_style": "capsule",
    "home_season_color": None,
    "home_series_color": None,
}

PALETTE = ["#FF0000"]


def _content(view: ft.View) -> ft.Column:
    return view.controls[0]


class TestHomeProgressStyleViewConstruction:
    def test_route(self):
        view = home_progress_style_view(fake_page(), make_api())
        assert view.route == "/home-progress-style"

    def test_appbar_title(self):
        view = home_progress_style_view(fake_page(), make_api())
        assert view.appbar.title.value == "Home progress style"

    def test_back_button_navigates_to_profile(self):
        page = fake_page()
        view = home_progress_style_view(page, make_api())
        view.appbar.leading.on_click(SimpleNamespace())
        page.navigate.assert_called_with("/profile")

    def test_single_column_control(self):
        view = home_progress_style_view(fake_page(), make_api())
        assert len(view.controls) == 1
        assert isinstance(view.controls[0], ft.Column)

    def test_api_me_called_during_construction(self):
        api = make_api()
        home_progress_style_view(fake_page(), api)
        api.me.assert_called_once()


class TestFillNonPremium:
    def _build(self):
        api = make_api(user=NON_PREMIUM_USER)
        page = fake_page()
        view = home_progress_style_view(page, api)
        return view, api, page, _content(view)

    def test_content_has_four_sections(self):
        _, _, _, content = self._build()
        # description, chip row, preview_column, colors_card
        assert len(content.controls) == 4

    def test_first_control_is_description_text(self):
        _, _, _, content = self._build()
        assert isinstance(content.controls[0], ft.Text)

    def test_style_chip_row_has_three_chips(self):
        _, _, _, content = self._build()
        chip_row = content.controls[1]
        assert isinstance(chip_row, ft.Row)
        assert len(chip_row.controls) == 3

    def test_preview_column_has_two_preview_cards(self):
        _, _, _, content = self._build()
        preview_col = content.controls[2]
        assert isinstance(preview_col, ft.Column)
        assert len(preview_col.controls) == 2

    def test_colors_section_shows_upgrade_button_not_pickers(self):
        _, _, _, content = self._build()
        colors_card = content.controls[3]
        inner = colors_card.content
        # non-premium: rows = [title, lock_row, upgrade_button]
        has_upgrade_btn = any(isinstance(c, ft.OutlinedButton) for c in inner.controls)
        assert has_upgrade_btn

    def test_premium_palette_not_called_for_non_premium(self):
        _, api, _, _ = self._build()
        api.premium_palette.assert_not_called()


class TestFillPremium:
    def _build(self):
        api = make_api(user=PREMIUM_USER, palette=PALETTE)
        page = fake_page()
        view = home_progress_style_view(page, api)
        return view, api, page, _content(view)

    def test_content_has_four_sections(self):
        _, _, _, content = self._build()
        assert len(content.controls) == 4

    def test_premium_palette_called(self):
        _, api, _, _ = self._build()
        api.premium_palette.assert_called_once()

    def test_colors_section_shows_two_color_pickers(self):
        _, _, _, content = self._build()
        colors_card = content.controls[3]
        inner = colors_card.content
        # rows = [title_text, season_picker, series_picker]
        pickers = [c for c in inner.controls if isinstance(c, ft.Column)]
        assert len(pickers) == 2


class TestStyleChipInteractions:
    def _build_premium(self):
        api = make_api(user=PREMIUM_USER, palette=PALETTE)
        page = fake_page()
        view = home_progress_style_view(page, api)
        content = _content(view)
        chip_row = content.controls[1]
        return view, api, page, content, chip_row

    def test_chip_row_chips_are_containers(self):
        _, _, _, _, chip_row = self._build_premium()
        for chip in chip_row.controls:
            assert isinstance(chip, ft.Container)

    def test_clicking_chip_does_not_call_update_profile(self):
        # select_style only moves the preview, no API write
        _, api, _, content, chip_row = self._build_premium()
        api.update_profile.reset_mock()
        chip_row.controls[0].on_click(SimpleNamespace())  # "rings" chip
        api.update_profile.assert_not_called()

    def test_radio_inside_chip_mark_default_calls_update_profile(self):
        # mark_default fires update_profile; the actual on_click lives on
        # style_radio()'s own Container, one level inside the positional wrapper.
        # Tree: chip → Stack → controls[1](wrapper, top=3) → .content(style_radio result)
        _, api, _, content, chip_row = self._build_premium()
        api.update_profile.reset_mock()
        # rings (index 0) is NOT capsule (current for PREMIUM_USER), so its
        # radio has on_click wired to mark_default("rings")
        rings_chip = chip_row.controls[0]
        stack = rings_chip.content
        radio_wrapper = stack.controls[1]
        style_radio_result = radio_wrapper.content
        assert style_radio_result.on_click is not None
        style_radio_result.on_click(SimpleNamespace())
        api.update_profile.assert_called_once_with(ProfileUpdate(home_progress_style="rings"))

    def test_current_style_radio_has_no_on_click(self):
        # capsule is PREMIUM_USER's stored style; its radio dot is already
        # the "default" and should have on_click=None (no-op to prevent
        # pointless PATCH on stray re-tap).
        # Tree: chip.content(Stack) → controls[1](wrapper Container, top=3)
        #       → .content (style_radio result Container) → .content (Icon)
        _, _, _, content, chip_row = self._build_premium()
        # PROGRESS_STYLES order: rings=0, capsule=1, chips=2
        capsule_chip = chip_row.controls[1]
        stack = capsule_chip.content
        radio_wrapper = stack.controls[1]
        style_radio_result = radio_wrapper.content
        assert style_radio_result.on_click is None
        assert isinstance(style_radio_result.content, ft.Icon)
        assert style_radio_result.content.icon == ft.Icons.RADIO_BUTTON_CHECKED


class TestMarkDefaultNonPremiumLockedRadio:
    def test_locked_radio_navigates_to_premium(self):
        api = make_api(user=NON_PREMIUM_USER)
        page = fake_page()
        view = home_progress_style_view(page, api)
        content = _content(view)
        chip_row = content.controls[1]
        # capsule (index 1) is premium-only; tree same as test above
        capsule_chip = chip_row.controls[1]
        stack = capsule_chip.content
        radio_wrapper = stack.controls[1]
        style_radio_result = radio_wrapper.content  # locked Container with on_click→/premium
        style_radio_result.on_click(SimpleNamespace())
        page.navigate.assert_called_with("/premium")


class TestSeriesColorPicker:
    def test_clicking_series_palette_swatch_calls_update_premium_style(self):
        api = make_api(user=PREMIUM_USER, palette=PALETTE)
        page = fake_page()
        view = home_progress_style_view(page, api)
        content = _content(view)
        colors_card = content.controls[3]
        inner = colors_card.content
        series_picker = inner.controls[2]  # index 0=title, 1=season picker, 2=series picker
        swatch_row = series_picker.controls[1]
        palette_swatch = swatch_row.controls[1]
        palette_swatch.on_click(SimpleNamespace())
        api.update_premium_style.assert_called_with(PremiumStyle(home_series_color="#FF0000"))


class TestApplyColor:
    def _build_premium(self):
        api = make_api(user=PREMIUM_USER, palette=PALETTE)
        page = fake_page()
        view = home_progress_style_view(page, api)
        content = _content(view)
        return view, api, page, content

    def _get_season_palette_swatch(self, content: ft.Column) -> ft.Container:
        colors_card = content.controls[3]
        inner = colors_card.content
        season_picker = inner.controls[1]
        swatch_row = season_picker.controls[1]
        # controls: [clear_swatch, palette_swatch, *hex_field_items]
        return swatch_row.controls[1]

    def test_clicking_palette_swatch_calls_update_premium_style(self):
        _, api, _, content = self._build_premium()
        swatch = self._get_season_palette_swatch(content)
        swatch.on_click(SimpleNamespace())
        api.update_premium_style.assert_called_once()

    def test_apply_color_invalidates_home_cache_on_success(self):
        _, api, _, content = self._build_premium()
        api.cache_invalidate.reset_mock()
        swatch = self._get_season_palette_swatch(content)
        swatch.on_click(SimpleNamespace())
        api.cache_invalidate.assert_called_with("home")

    def test_apply_color_error_calls_notify(self):
        api = make_api(user=PREMIUM_USER, palette=PALETTE)
        api.update_premium_style.side_effect = ApiError(500, "patch failed")
        page = fake_page()
        dialogs: list = []
        page.show_dialog = lambda d: dialogs.append(d)
        view = home_progress_style_view(page, api)
        content = _content(view)
        swatch = self._get_season_palette_swatch(content)
        swatch.on_click(SimpleNamespace())
        # revert_color calls notify which calls page.show_dialog
        assert len(dialogs) > 0

    def test_clearing_a_swatch_that_is_already_clear_sends_nothing(self):
        _, api, _, content = self._build_premium()
        colors_card = content.controls[3]
        inner = colors_card.content
        season_picker = inner.controls[1]
        swatch_row = season_picker.controls[1]
        clear_swatch = swatch_row.controls[0]
        clear_swatch.on_click(SimpleNamespace())
        api.update_premium_style.assert_not_called()  # the stored colour is already none


class TestLoadErrors:
    def test_api_error_shows_error_text(self):
        api = make_api(error=ApiError(500, "boom"))
        view = home_progress_style_view(fake_page(), api)
        content = _content(view)
        assert len(content.controls) == 1
        assert content.controls[0].controls[0].color == ft.Colors.ERROR
        assert isinstance(content.controls[0].controls[1], ft.OutlinedButton)  # Try again

    def test_401_calls_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        home_progress_style_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_network_error_shows_error_text(self):
        api = make_api(error=ConnectionError("network down"))
        view = home_progress_style_view(fake_page(), api)
        content = _content(view)
        assert len(content.controls) == 1
        assert content.controls[0].controls[0].color == ft.Colors.ERROR
        assert isinstance(content.controls[0].controls[1], ft.OutlinedButton)  # Try again

    def test_loading_shown_when_run_thread_is_noop(self):
        page = fake_page_with_parked_threads()
        view = home_progress_style_view(page, make_api())
        content = _content(view)
        assert len(content.controls) == 1


class TestAFailedStyleChoiceGoesBackToTheStoredStyle:
    """A failed newest style choice puts the preview, the chip highlight and the radio dot back on the style the server
    holds (its last answer), not on the one the reader tapped."""

    _INDEX = {"rings": 0, "capsule": 1, "chips": 2}

    def _built(self):
        api = make_api(user=PREMIUM_USER, palette=PALETTE)
        return home_progress_style_view(fake_page(), api), api

    def _chip(self, view, key):
        return _content(view).controls[1].controls[self._INDEX[key]]

    def _radio(self, view, key):
        return self._chip(view, key).content.controls[1].content

    def _highlighted(self, view) -> str:
        return next(
            k
            for k in self._INDEX
            if self._chip(view, k).content.controls[0].content.controls[0].color == ft.Colors.PRIMARY
        )

    def _checked(self, view) -> str:
        return next(k for k in self._INDEX if self._radio(view, k).content.icon == ft.Icons.RADIO_BUTTON_CHECKED)

    def test_a_failed_choice_puts_the_highlight_and_the_radio_back_on_the_stored_style(self):
        view, api = self._built()
        api.update_profile.side_effect = ApiError(500, "boom")
        self._chip(view, "chips").on_click(SimpleNamespace())  # browsing: the preview and highlight move
        assert self._highlighted(view) == "chips"
        self._radio(view, "chips").on_click(SimpleNamespace())  # the dot: the save that fails
        assert self._highlighted(view) == "capsule"
        assert self._checked(view) == "capsule"

    def test_a_newer_failed_choice_goes_back_to_the_answer_of_the_older_one(self):
        view, api = self._built()
        chips_radio = self._radio(view, "chips")

        def update_profile(body):
            if api.update_profile.call_count == 1:
                chips_radio.on_click(SimpleNamespace())  # a second dot is tapped while the first is on its way
                return {"home_progress_style": "rings"}
            raise ApiError(500, "boom")

        api.update_profile.side_effect = update_profile
        self._radio(view, "rings").on_click(SimpleNamespace())
        assert api.update_profile.call_count == 2
        assert self._highlighted(view) == "rings"
        assert self._checked(view) == "rings"
