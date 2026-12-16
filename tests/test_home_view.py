#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:02:45.563935
Revised: 2026/12/14 18:45:38.829887

Tests for views/home/home_view.py.

Covers:
- _visible_row_count() and next_episode_label() — pure helpers (pre-existing).
- _ring_badge() — all combinatorial paths: both-None (→None), show-only,
  season-only, both, backed vs unbacked, neutral colors adding a border rim.
- _capsule_bar() — same set of paths.
- _chip() — normal and neutral-color variants.
- _percent_chips() — both/season-only/series-only/both-None.
- progress_control() — dispatches correctly to each style; None guard.
- render_hero_card() — constructs ft.Container, wires set_progress_colors,
  correct ring_slot vs strip_slot behavior per style, favorite badge.
- render_continuing_row() — rings badge appended vs strip_slot for capsule,
  favorite icon in title row, set_progress_colors hook.
- home_view() — route, appbar, bottom_appbar; synchronous refresh path with
  empty list (empty-state UI), with items + hero enabled (hero card + rows),
  with hero disabled (plain rows); api-error and network-error notify paths.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs

from api_client import ApiClient, ApiError
from api_params import EpisodeKey, EpisodeWrite, MediaQuery
from i18n import TitleNames
from views.home.home_view import (
    _capsule_bar,
    _chip,
    _percent_chips,
    _ring_badge,
    _visible_row_count,
    home_view,
    next_episode_label,
    progress_control,
    render_continuing_row,
    render_hero_card,
    season_fraction,
)


def fake_page(height=850):
    return SimpleNamespace(height=height, _renar_lang="en", theme_mode=ft.ThemeMode.DARK)


class TestVisibleRowCount:
    def test_default_height_with_hero(self):
        assert _visible_row_count(fake_page(850), hero_enabled=True) == 4

    def test_default_height_without_hero(self):
        assert _visible_row_count(fake_page(850), hero_enabled=False) == 7

    def test_none_height_falls_back_to_850(self):
        assert _visible_row_count(fake_page(None), hero_enabled=True) == _visible_row_count(
            fake_page(850), hero_enabled=True
        )

    def test_tiny_screen_with_hero_clamps_to_zero_not_negative(self):
        assert _visible_row_count(fake_page(100), hero_enabled=True) == 0

    def test_tiny_screen_without_hero_clamps_to_one_minimum(self):
        assert _visible_row_count(fake_page(100), hero_enabled=False) == 1

    def test_huge_screen_with_hero_clamps_to_max_fetch_minus_one(self):
        assert _visible_row_count(fake_page(100_000), hero_enabled=True) == 19

    def test_huge_screen_without_hero_clamps_to_max_fetch(self):
        assert _visible_row_count(fake_page(100_000), hero_enabled=False) == 20

    def test_taller_screen_never_shows_fewer_rows(self):
        short = _visible_row_count(fake_page(700), hero_enabled=False)
        tall = _visible_row_count(fake_page(1200), hero_enabled=False)
        assert tall >= short


class TestNextEpisodeLabel:
    def test_missing_season_returns_none(self):
        assert next_episode_label({"next_episode": 5}, "literal", page=None) is None

    def test_missing_episode_returns_none(self):
        assert next_episode_label({"next_season": 2}, "literal", page=None) is None

    def test_empty_item_returns_none(self):
        assert next_episode_label({}, "literal", page=None) is None

    def test_present_season_and_episode_formats_the_label(self):
        item = {"next_season": 2, "next_episode": 5}
        assert next_episode_label(item, "literal", page=None) == "S02E05"


# ---------------------------------------------------------------------------
# _ring_badge
# ---------------------------------------------------------------------------

RED = "#FF0000"
WHITE = "#FFFFFF"  # needs_halo → True (neutral)


class TestRingBadge:
    def test_both_none_returns_none(self):
        assert _ring_badge(None, None, RED, RED, 34, "white24", backed=False) is None

    def test_show_only_returns_container(self):
        result = _ring_badge(None, 0.5, RED, RED, 34, "white24", backed=False)
        assert isinstance(result, ft.Container)

    def test_season_only_returns_container(self):
        result = _ring_badge(0.5, None, RED, RED, 34, "white24", backed=False)
        assert isinstance(result, ft.Container)

    def test_both_returns_container(self):
        result = _ring_badge(0.4, 0.6, RED, RED, 34, "white24", backed=False)
        assert isinstance(result, ft.Container)

    def test_backed_adds_blur(self):
        result = _ring_badge(0.5, 0.5, RED, RED, 64, "white24", backed=True)
        assert result.blur is not None

    def test_backed_adds_bgcolor(self):
        result = _ring_badge(0.5, 0.5, RED, RED, 64, "white24", backed=True)
        assert result.bgcolor is not None

    def test_unbacked_no_blur(self):
        result = _ring_badge(0.5, 0.5, RED, RED, 34, "white24", backed=False)
        assert result.blur is None

    def test_neutral_color_adds_border(self):
        result = _ring_badge(0.5, 0.5, WHITE, WHITE, 34, "white24", backed=False)
        assert result.border is not None

    def test_non_neutral_non_backed_no_border(self):
        result = _ring_badge(0.5, 0.5, RED, RED, 34, "white24", backed=False)
        assert result.border is None

    def test_backed_always_adds_border(self):
        # backed gets a white-tint rim regardless of color neutrality
        result = _ring_badge(0.5, 0.5, RED, RED, 64, "white24", backed=True)
        assert result.border is not None


# ---------------------------------------------------------------------------
# _capsule_bar
# ---------------------------------------------------------------------------


class TestCapsuleBar:
    def test_both_none_returns_none(self):
        assert _capsule_bar(None, None, RED, RED, 6, "outline") is None

    def test_season_only_returns_container(self):
        result = _capsule_bar(0.5, None, RED, RED, 6, "outline")
        assert isinstance(result, ft.Container)

    def test_series_only_returns_container(self):
        result = _capsule_bar(None, 0.5, RED, RED, 6, "outline")
        assert isinstance(result, ft.Container)

    def test_both_returns_container_with_two_bands(self):
        result = _capsule_bar(0.4, 0.6, RED, RED, 6, "outline")
        assert isinstance(result, ft.Container)
        inner_col = result.content
        assert isinstance(inner_col, ft.Column)
        assert len(inner_col.controls) == 2

    def test_single_band_for_season_only(self):
        result = _capsule_bar(0.5, None, RED, RED, 6, "outline")
        inner_col = result.content
        assert len(inner_col.controls) == 1

    def test_neutral_color_adds_border(self):
        result = _capsule_bar(0.5, 0.5, WHITE, WHITE, 6, "outline")
        assert result.border is not None

    def test_non_neutral_no_border(self):
        result = _capsule_bar(0.5, 0.5, RED, RED, 6, "outline")
        assert result.border is None


# ---------------------------------------------------------------------------
# _chip and _percent_chips
# ---------------------------------------------------------------------------


class TestChip:
    def test_returns_container(self):
        assert isinstance(_chip("50%", RED), ft.Container)

    def test_text_matches_input(self):
        chip = _chip("75%", RED)
        row = chip.content
        text_ctrl = row.controls[1]
        assert text_ctrl.value == "75%"

    def test_neutral_color_adds_border(self):
        chip = _chip("50%", WHITE)
        assert chip.border is not None

    def test_non_neutral_no_border(self):
        chip = _chip("50%", RED)
        assert chip.border is None


class TestPercentChips:
    def test_both_none_returns_none(self):
        assert _percent_chips(None, None, RED, RED) is None

    def test_season_only_returns_row_with_one_chip(self):
        row = _percent_chips(0.5, None, RED, RED)
        assert isinstance(row, ft.Row)
        assert len(row.controls) == 1

    def test_series_only_returns_row_with_one_chip(self):
        row = _percent_chips(None, 0.5, RED, RED)
        assert isinstance(row, ft.Row)
        assert len(row.controls) == 1

    def test_both_returns_row_with_two_chips(self):
        row = _percent_chips(0.4, 0.6, RED, RED)
        assert isinstance(row, ft.Row)
        assert len(row.controls) == 2

    def test_chip_text_shows_rounded_percent(self):
        row = _percent_chips(0.333, None, RED, RED)
        assert row.controls[0].content.controls[1].value == "33%"


# ---------------------------------------------------------------------------
# progress_control
# ---------------------------------------------------------------------------


class TestProgressControl:
    PAGE = fake_page()

    def test_none_when_both_values_none(self):
        assert progress_control("rings", None, None, RED, RED, context="hero") is None

    def test_capsule_hero_context_returns_container(self):
        result = progress_control("capsule", 0.5, 0.5, RED, RED, context="hero")
        assert isinstance(result, ft.Container)

    def test_capsule_row_context_returns_container(self):
        result = progress_control("capsule", 0.5, None, RED, RED, context="row")
        assert isinstance(result, ft.Container)

    def test_chips_returns_row(self):
        result = progress_control("chips", 0.5, 0.5, RED, RED, context="row")
        assert isinstance(result, ft.Row)

    def test_rings_hero_returns_larger_badge(self):
        hero = progress_control("rings", 0.5, 0.5, RED, RED, context="hero")
        row_b = progress_control("rings", 0.5, 0.5, RED, RED, context="row")
        assert hero.width > row_b.width

    def test_chips_both_none_returns_none(self):
        assert progress_control("chips", None, None, RED, RED, context="row") is None


# ---------------------------------------------------------------------------
# render_hero_card
# ---------------------------------------------------------------------------


def make_api_mock() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    return api


class TestRenderHeroCard:
    def _card(self, **overrides):
        kwargs = dict(
            title="Breaking Bad",
            meta_bits=["3×05", "Say My Name"],
            backdrop_url=None,
            poster_url=None,
            media_type="tv_show",
            is_favorite=False,
            style="rings",
            season_progress=0.5,
            show_progress=0.3,
            season_color=RED,
            series_color=RED,
            status_color="#FFCC00",
            watch_label="Mark next episode watched",
        )
        kwargs.update(overrides)
        return render_hero_card(make_api_mock(), lambda s: s, **kwargs)

    def test_returns_container(self):
        assert isinstance(self._card(), ft.Container)

    def test_data_has_set_progress_colors_hook(self):
        card = self._card()
        assert callable(card.data["set_progress_colors"])

    def test_set_progress_colors_rings_style_updates_ring_slot(self):
        card = self._card(style="rings")
        card.data["set_progress_colors"]("#0000FF", "#00FF00")

    def test_set_progress_colors_capsule_style_updates_strip_slot(self):
        card = self._card(style="capsule")
        card.data["set_progress_colors"]("#0000FF", "#00FF00")

    def test_set_progress_colors_chips_style_updates_strip_slot(self):
        card = self._card(style="chips")
        card.data["set_progress_colors"]("#0000FF", "#00FF00")

    def test_no_on_click_means_no_ink(self):
        card = self._card()
        assert not card.ink

    def test_on_click_wired_enables_ink(self):
        def cb(e):
            pass

        card = self._card(on_click=cb)
        assert card.ink

    def test_meta_bits_empty_skips_meta_text(self):
        self._card(meta_bits=[])  # should construct without error even with no meta

    def test_favorite_flag_places_heart_in_badge_row(self):
        card = self._card(is_favorite=True)
        # card is a Stack; walk to find the row with CONTINUE badge
        stack = card.content
        badge_row_container = stack.controls[4]
        row = badge_row_container.content
        heart = row.controls[0]
        assert isinstance(heart, ft.Icon)
        assert heart.icon == ft.Icons.FAVORITE

    @staticmethod
    def _find_text(control, value):
        if isinstance(control, ft.Text) and control.value == value:
            return control
        for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
            if isinstance(child, ft.Control):
                found = TestRenderHeroCard._find_text(child, value)
                if found is not None:
                    return found
        return None

    def test_continue_badge_text_is_dark_on_a_light_status_colour(self):
        label = self._find_text(self._card(status_color="#FFCC00"), "CONTINUE")
        assert label is not None
        assert label.color == "#000000"

    def test_continue_badge_text_is_light_on_a_dark_status_colour(self):
        label = self._find_text(self._card(status_color="#202020"), "CONTINUE")
        assert label is not None
        assert label.color == "#ffffff"

    def test_no_favorite_has_empty_container_in_badge_row(self):
        card = self._card(is_favorite=False)
        stack = card.content
        badge_row_container = stack.controls[4]
        row = badge_row_container.content
        placeholder = row.controls[0]
        assert isinstance(placeholder, ft.Container)
        assert placeholder.content is None


# ---------------------------------------------------------------------------
# render_continuing_row
# ---------------------------------------------------------------------------


class TestRenderContinuingRow:
    def _row(self, **overrides):
        kwargs = dict(
            title="Better Call Saul",
            meta="2×03 · Amarillo",
            poster_url=None,
            media_type="tv_show",
            is_favorite=False,
            style="rings",
            season_progress=0.4,
            show_progress=0.25,
            season_color=RED,
            series_color=RED,
            watch_tooltip="Mark next episode watched",
        )
        kwargs.update(overrides)
        return render_continuing_row(make_api_mock(), **kwargs)

    def test_returns_container(self):
        assert isinstance(self._row(), ft.Container)

    def test_data_has_set_progress_colors_hook(self):
        assert callable(self._row().data["set_progress_colors"])

    def test_set_progress_colors_rings_style(self):
        row = self._row(style="rings")
        row.data["set_progress_colors"]("#0000FF", "#00FF00")

    def test_set_progress_colors_capsule_style(self):
        row = self._row(style="capsule")
        row.data["set_progress_colors"]("#0000FF", "#00FF00")

    def test_rings_with_progress_appends_ring_slot_to_main_row(self):
        row = self._row(style="rings")
        main_row = row.content
        # art(0), ring_slot(1), column(2), icon_button(3)
        assert len(main_row.controls) == 4

    def test_capsule_with_progress_appends_strip_in_content_column(self):
        row = self._row(style="capsule")
        main_row = row.content
        # art(0), column(1), icon_button(2) — ring slot NOT prepended
        assert len(main_row.controls) == 3

    def test_rings_with_no_progress_skips_ring_slot(self):
        row = self._row(style="rings", season_progress=None, show_progress=None)
        main_row = row.content
        # art(0), column(1), icon_button(2)
        assert len(main_row.controls) == 3

    def test_favorite_adds_heart_to_title_row(self):
        row = self._row(is_favorite=True)
        main_row = row.content
        col = main_row.controls[-2]  # expand=True column, before the icon button
        title_row = col.controls[0]
        heart = title_row.controls[1]
        assert isinstance(heart, ft.Icon)
        assert heart.icon == ft.Icons.FAVORITE

    def test_no_on_click_means_no_ink(self):
        assert not self._row().ink

    def test_on_click_wired_enables_ink(self):
        assert self._row(on_click=lambda e: None).ink

    def test_capsule_no_progress_skips_strip_slot(self):
        # elif progress_ctrl is not None: is False → branch 516→518, strip_slot
        # not appended; row_children = [art, column, icon_button] only
        row = self._row(style="capsule", season_progress=None, show_progress=None)
        main_row = row.content
        assert len(main_row.controls) == 3


# ---------------------------------------------------------------------------
# home_view()
# ---------------------------------------------------------------------------


def _run_queued(queued: list[tuple]) -> None:
    """Runs the worker-thread work a fake page queued, in order, until none is left (work can queue more)."""
    while queued:
        fn, args, kwargs = queued.pop(0)
        fn(*args, **kwargs)


def fake_full_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.height = 850
    page.update = lambda: None
    page.run_task = lambda fn, *a, **k: None
    page.navigate = MagicMock()
    page.show_dialog = lambda d: None
    page.route = "/home"
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


def make_home_api(items=None, user=None, error=None) -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.token = "tok"
    api.cache_get.return_value = None
    api.cache_set_changed.return_value = True
    api.poster_src.return_value = None
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = user or {"is_premium": False, "home_hero_enabled": True}
        api.list_media.return_value = items or []
    return api


TV_ITEM = {
    "id": 1,
    "media_type": "tv_show",
    "title": "Breaking Bad",
    "poster_url": None,
    "backdrop_url": None,
    "next_season": 3,
    "next_episode": 5,
    "next_episode_name": "Say My Name",
    "next_season_total_episodes": 13,
    "episodes_watched": 28,
    "total_episodes": 62,
    "title_id": 1396,
    "is_favorite": False,
    "status": "watching",
}

FILM_ITEM = {
    "id": 2,
    "media_type": "film",
    "title": "Heat",
    "poster_url": None,
    "backdrop_url": None,
    "next_season": None,
    "next_episode": None,
    "next_episode_name": None,
    "next_season_total_episodes": None,
    "episodes_watched": None,
    "total_episodes": None,
    "title_id": 949,
    "is_favorite": False,
    "status": "watching",
}


class TestHomeViewConstruction:
    def _build(self, items=None, user=None):
        page = fake_full_page()
        api = make_home_api(items=items, user=user)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, api)
        return view, api, page

    def test_route_is_home(self):
        view, _, _ = self._build()
        assert view.route == "/home"

    def test_appbar_title_is_home(self):
        view, _, _ = self._build()
        assert view.appbar.title.value == "Home"

    def test_has_bottom_appbar(self):
        view, _, _ = self._build()
        assert view.bottom_appbar is not None

    def test_has_notifications_action_in_appbar(self):
        view, _, _ = self._build()
        actions = view.appbar.actions
        assert len(actions) == 1

    def test_single_body_container(self):
        view, _, _ = self._build()
        assert len(view.controls) == 1

    def test_empty_items_shows_empty_state_column(self):
        view, _, _ = self._build(items=[])
        body = view.controls[0].content
        assert len(body.controls) == 1
        assert isinstance(body.controls[0], ft.Container)

    def test_one_tv_item_with_hero_enabled_shows_hero_card(self):
        view, _, _ = self._build(items=[TV_ITEM])
        body = view.controls[0].content
        # controls: [hero_card, "ALSO IN PROGRESS" label?, see_full_library]
        # with only one item, no "also in progress" row
        hero = body.controls[0]
        assert isinstance(hero, ft.Container)
        assert hero.height == 216  # _HERO_HEIGHT

    def test_two_items_with_hero_shows_also_in_progress_label(self):
        view, _, _ = self._build(items=[TV_ITEM, FILM_ITEM])
        body = view.controls[0].content
        # controls: [hero, label_container, film_row, see_full_library]
        label_ctrl = body.controls[1]
        assert isinstance(label_ctrl, ft.Container)
        label_text = label_ctrl.content
        assert "PROGRESS" in label_text.value

    def test_hero_disabled_renders_plain_rows(self):
        user = {"is_premium": False, "home_hero_enabled": False}
        view, _, _ = self._build(items=[TV_ITEM, FILM_ITEM], user=user)
        body = view.controls[0].content
        # all items are plain rows, last control is "See full library"
        rows = body.controls[:-1]
        for row in rows:
            assert isinstance(row, ft.Container)
            assert row.height != 216  # not a hero card

    def test_see_full_library_button_always_last(self):
        view, _, _ = self._build(items=[TV_ITEM])
        body = view.controls[0].content
        last = body.controls[-1]
        assert isinstance(last, ft.Container)
        assert isinstance(last.content, ft.TextButton)

    def test_api_me_called_during_refresh(self):
        _, api, _ = self._build()
        api.me.assert_called()

    def test_api_list_media_called_with_watching_filter(self):
        _, api, _ = self._build()
        api.list_media.assert_called_once_with(
            MediaQuery(status_filter="watching", order_by="last_watched", limit=20, lang="en")
        )


def _record_timers(monkeypatch) -> list[float]:
    """Retry timers are recorded and never fire, so a test decides when (or whether) a retry runs."""
    import views.home.home_view as home_view_mod

    scheduled: list[float] = []

    class RecordingTimer:
        def __init__(self, interval, function):
            scheduled.append(interval)

        def start(self):
            pass

    monkeypatch.setattr(home_view_mod.threading, "Timer", RecordingTimer)
    return scheduled


class TestPercentChipTextShade:
    def test_the_figure_takes_the_readable_shade_and_the_dot_keeps_the_colour(self, monkeypatch):
        import views.home.home_view as home_view_mod

        monkeypatch.setattr(home_view_mod, "text_user_colour", lambda colour: "READABLE")
        chip = home_view_mod._chip("42%", "#ff0000")
        dot, figure = chip.content.controls
        assert figure.color == "READABLE"
        assert dot.bgcolor == "#ff0000"
        assert chip.bgcolor == ft.Colors.with_opacity(0.16, "#ff0000")

    def test_outside_a_page_the_figure_keeps_the_colour(self):
        import views.home.home_view as home_view_mod

        chip = home_view_mod._chip("42%", "#ff0000")
        assert chip.content.controls[1].color == "#ff0000"


class TestHomeViewErrorPaths:
    def _build_error(self, error):
        page = fake_full_page()
        dialogs = []
        page.show_dialog = lambda d: dialogs.append(d)
        api = make_home_api(error=error)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, api)
        # prevent retry-timer callbacks from producing noise after the test:
        # clear the side_effect so api.me() succeeds on deferred calls, suppress
        # any render it might trigger (cache_set_changed=False), and null the
        # token so _retry_if_stuck() short-circuits if me() somehow still fails
        api.me.side_effect = None
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.cache_set_changed.return_value = False
        api.token = None
        return view, api, page, dialogs

    def test_api_error_while_retries_remain_shows_no_toast(self, monkeypatch):
        scheduled = _record_timers(monkeypatch)
        _, _, _, dialogs = self._build_error(ApiError(500, "The server is busy, please try again"))
        assert scheduled == [2.0]  # the first retry is queued; the user is not told yet
        assert dialogs == []

    def test_401_calls_logout(self):
        _, api, _, _ = self._build_error(ApiError(401, "Unauthorized"))
        api.logout.assert_called_once()

    def test_network_error_while_retries_remain_shows_no_toast(self, monkeypatch):
        scheduled = _record_timers(monkeypatch)
        _, _, _, dialogs = self._build_error(ConnectionError("unreachable"))
        assert scheduled == [2.0]
        assert dialogs == []

    def test_the_spent_budget_shows_one_inline_error_and_no_toast(self, monkeypatch):
        import views.home.home_view as home_view_mod

        class ImmediateTimer:
            def __init__(self, interval, function):
                self._function = function

            def start(self):
                self._function()

        monkeypatch.setattr(home_view_mod.threading, "Timer", ImmediateTimer)
        page = fake_full_page()
        dialogs = []
        page.show_dialog = lambda d: dialogs.append(d)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, make_home_api(error=ApiError(500, "The server is busy, please try again")))
        assert dialogs == []  # all four attempts failed, and only the inline error says so
        body = view.controls[0].content
        assert body.controls[0].value == "The server is busy, please try again"

    def test_network_error_with_cache_shows_the_refresh_notice(self):
        page = fake_full_page()
        dialogs = []
        page.show_dialog = lambda d: dialogs.append(d)
        api = MagicMock(spec=ApiClient)
        api.token = "tok"
        api.poster_src.return_value = None
        api.cache_get.return_value = (
            True,
            {"style": "rings", "season_color": None, "series_color": None, "episode_style": "cross"},
            [TV_ITEM],
        )
        api.cache_set_changed.return_value = True
        api.me.side_effect = ConnectionError("unreachable")
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        home_view(page, api)
        # prevent deferred retry-timer noise after the test
        api.me.side_effect = None
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.cache_set_changed.return_value = False
        api.token = None
        # the last-known list stays; the refresh that failed is said so
        assert [d.content.value for d in dialogs if isinstance(d, ft.SnackBar)] == ["Could not refresh the list"]

    def test_with_cache_api_error_shows_the_refresh_notice(self):
        page = fake_full_page()
        dialogs = []
        page.show_dialog = lambda d: dialogs.append(d)
        api = MagicMock(spec=ApiClient)
        api.token = "tok"
        api.poster_src.return_value = None
        # cache has data, api raises: the cached list stays and the refresh notice says it did not happen
        api.cache_get.return_value = (
            True,
            {"style": "rings", "season_color": None, "series_color": None, "episode_style": "cross"},
            [TV_ITEM],
        )
        api.cache_set_changed.return_value = True
        api.me.side_effect = ApiError(500, "The server is busy, please try again")
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        home_view(page, api)
        # prevent deferred retry-timer noise after the test
        api.me.side_effect = None
        api.me.return_value = {"is_premium": False}
        api.list_media.return_value = []
        api.cache_set_changed.return_value = False
        api.token = None
        assert [d.content.value for d in dialogs if isinstance(d, ft.SnackBar)] == ["Could not refresh the list"]


class TestHomeViewCacheNoChange:
    def test_unchanged_cache_does_not_re_render(self):
        # When cache_set_changed returns False, render() is not called a second
        # time and the view body stays at whatever the first paint produced.
        page = fake_full_page()
        api = make_home_api(items=[TV_ITEM])
        api.cache_set_changed.return_value = False
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, api)
        body = view.controls[0].content
        # cache_get returned None (fresh visit) so body shows loading until
        # render() is called — with cache_set_changed=False render() is
        # skipped, body still has a single loading control
        assert len(body.controls) == 1

    def test_retry_exhaustion_with_no_cache_shows_error_state(self, monkeypatch):
        # This drives the exhaustion path by making threading.Timer fire its callback immediately instead
        # of after a real delay — with page.run_thread already synchronous
        # in tests, that cascades all 3 retries through real (recursive)
        # calls to refresh() within this one call. Before the fix, the
        # final frame's except block just returned, leaving `body` on
        # [loading_row(page)] forever with nothing left to repaint it.
        import views.home.home_view as home_view_mod

        class ImmediateTimer:
            def __init__(self, interval, function):
                self._function = function

            def start(self):
                self._function()

        monkeypatch.setattr(home_view_mod.threading, "Timer", ImmediateTimer)

        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api = make_home_api(error=ApiError(500, "The server is busy, please try again"))
        view = home_view(page, api)

        body = view.controls[0].content
        assert len(body.controls) == 2
        assert isinstance(body.controls[0], ft.Text)
        assert body.controls[0].color == ft.Colors.ERROR
        assert isinstance(body.controls[1], ft.TextButton)

    def test_try_again_after_the_error_starts_a_fresh_load(self, monkeypatch):
        """The error state's "Try again" runs the load once more, with its retry budget refilled."""
        import views.home.home_view as home_view_mod

        class ImmediateTimer:
            def __init__(self, interval, function):
                self._function = function

            def start(self):
                self._function()

        monkeypatch.setattr(home_view_mod.threading, "Timer", ImmediateTimer)
        page = fake_full_page()
        queued: list[tuple] = []
        page.run_thread = lambda fn, *a, **k: queued.append((fn, a, k))
        api = make_home_api(error=ApiError(500, "The server is busy, please try again"))
        view = home_view(page, api)
        _run_queued(queued)
        calls_before = api.list_media.call_count
        body = view.controls[0].content
        body.controls[1].on_click(SimpleNamespace())
        assert api.list_media.call_count == calls_before  # queued, not run yet
        _run_queued(queued)
        assert api.list_media.call_count > calls_before

    def test_retries_stop_after_the_three_backoffs_then_the_error_is_shown(self, monkeypatch):
        """Exactly the three scheduled backoffs are used; the fourth failure gives up and says so."""
        import views.home.home_view as home_view_mod

        scheduled: list[float] = []

        class ImmediateTimer:
            def __init__(self, interval, function):
                scheduled.append(interval)
                self._function = function

            def start(self):
                self._function()

        monkeypatch.setattr(home_view_mod.threading, "Timer", ImmediateTimer)
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api = make_home_api(error=ApiError(500, "The server is busy, please try again"))
        view = home_view(page, api)

        assert scheduled == [2.0, 5.0, 10.0]
        # counted on `me`: _fetch_home raises as soon as `me` fails, without joining the list call's pool thread,
        # so the list's call count races this assertion; `me` is awaited in every attempt
        assert api.me.call_count == 4  # the first load plus one per backoff
        body = view.controls[0].content
        assert body.controls[0].value == "The server is busy, please try again"
        assert body.controls[0].color == ft.Colors.ERROR


class TestHomeViewCallbacks:
    def test_open_detail_wires_title_ctx_and_navigates(self):
        session_store = {}
        page = fake_full_page()
        page.session.store.set = lambda k, v: session_store.__setitem__(k, v)
        page.session.store.get = lambda k: session_store.get(k)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api = make_home_api(items=[FILM_ITEM])
        view = home_view(page, api)
        body = view.controls[0].content
        # For a film with hero enabled, body.controls[0] is the hero card
        hero = body.controls[0]
        # hero's on_click goes to open_item → open_detail for film
        hero.on_click(SimpleNamespace())
        assert session_store.get("title_ctx") is not None

    def test_tv_show_hero_click_navigates_to_episode(self):
        session_store = {}
        page = fake_full_page()
        page.session.store.set = lambda k, v: session_store.__setitem__(k, v)
        page.session.store.get = lambda k: session_store.get(k)
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api = make_home_api(items=[TV_ITEM])
        view = home_view(page, api)
        body = view.controls[0].content
        hero = body.controls[0]
        hero.on_click(SimpleNamespace())
        assert session_store.get("episode_ctx") is not None

    def test_notifications_button_navigates_to_notifications(self):
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, make_home_api())
        view.appbar.actions[0].on_click(SimpleNamespace())
        page.navigate.assert_called_with("/notifications")

    def test_library_button_in_empty_state_navigates(self):
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, make_home_api(items=[]))
        body = view.controls[0].content
        empty_container = body.controls[0]
        library_btn = empty_container.content.controls[3]
        library_btn.on_click(SimpleNamespace())
        page.navigate.assert_called_with("/library")

    def test_see_full_library_button_navigates(self):
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, make_home_api(items=[TV_ITEM]))
        body = view.controls[0].content
        last = body.controls[-1]
        last.content.on_click(SimpleNamespace())
        page.navigate.assert_called_with("/library")

    def test_watch_next_episode_film_calls_update_media_completed(self):
        page = fake_full_page()
        api = make_home_api(items=[FILM_ITEM])
        api.update_media.return_value = FILM_ITEM
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, api)
        body = view.controls[0].content
        hero = body.controls[0]
        stack = hero.content
        # the bottom column → watch button row → button
        bottom_col_container = stack.controls[5]
        watch_row = bottom_col_container.content.controls[3]
        watch_btn = watch_row.controls[0]
        watch_btn.on_click(SimpleNamespace(control=watch_btn))
        api.update_media.assert_called_once_with(FILM_ITEM["id"], {"status": "completed"})

    @staticmethod
    def _tap_watch_button(page, api):
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        view = home_view(page, api)
        hero = view.controls[0].content.controls[0]
        watch_btn = hero.content.controls[5].content.controls[3].controls[0]
        watch_btn.on_click(SimpleNamespace(control=watch_btn))

    def test_watch_next_episode_marks_the_episode_itself(self):
        """Regression: the tap only raised a counter, so the episode had no
        watch and the last one finished a show that was still airing."""
        item = {**TV_ITEM, "episodes_watched": 61, "total_episodes": 62, "next_season": 5, "next_episode": 16}
        page = fake_full_page()
        api = make_home_api(items=[item])
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 62}
        self._tap_watch_button(page, api)
        api.set_episode.assert_called_once_with(EpisodeKey(item["id"], 5, 16), EpisodeWrite(watched=True))
        api.update_media.assert_not_called()

    def test_watch_next_episode_without_a_known_one_raises_the_counter(self):
        item = {**TV_ITEM, "next_season": None, "next_episode": None, "status": "want_to_watch"}
        page = fake_full_page()
        api = make_home_api(items=[item])
        self._tap_watch_button(page, api)
        api.update_media.assert_called_once_with(item["id"], {"episodes_watched": 29, "status": "watching"})

    def test_a_double_tap_on_watch_next_sends_one_request(self):
        """One tap, one request: the button is busy from the first tap, so the second is refused, not sent."""
        item = {**TV_ITEM, "episodes_watched": 61, "total_episodes": 62, "next_season": 5, "next_episode": 16}
        page = fake_full_page()
        api = make_home_api(items=[item])
        api.set_episode.return_value = {"item_status": "watching", "item_episodes_watched": 62}
        queued: list[tuple] = []
        page.run_thread = lambda fn, *a, **k: queued.append((fn, a, k))
        view = home_view(page, api)
        _run_queued(queued)  # the first paint of the list
        watch_btn = view.controls[0].content.controls[0].content.controls[5].content.controls[3].controls[0]
        watch_btn.on_click(SimpleNamespace(control=watch_btn))
        watch_btn.on_click(SimpleNamespace(control=watch_btn))
        _run_queued(queued)
        assert api.set_episode.call_count == 1

    @pytest.mark.parametrize(("status", "told"), [("watching", True), ("completed", False)])
    def test_reaching_the_last_known_episode_is_said(self, status, told):
        """Regression: marking another one did nothing, without a word."""
        item = {**TV_ITEM, "next_season": None, "next_episode": None, "episodes_watched": 61, "total_episodes": 62}
        page = fake_full_page()
        dialogs = add_dialogs(page)
        api = make_home_api(items=[item])
        api.update_media.return_value = {**item, "episodes_watched": 62, "status": status}
        self._tap_watch_button(page, api)
        notes = [d.content.value for d in dialogs if isinstance(d, ft.SnackBar)]
        assert ("That was the last episode known so far" in notes) is told


class TestSeasonFraction:
    """next_episode is the episode to watch next, so the episodes before it are the watched ones."""

    @pytest.mark.parametrize(
        ("next_episode", "total", "expected"),
        [(1, 10, 0.0), (5, 10, 0.4), (0, 10, 0.0), (None, 10, 0.0), (11, 10, 1.0)],
    )
    def test_the_watched_share_of_the_season(self, next_episode, total, expected):
        item = {"next_episode": next_episode, "next_season_total_episodes": total}
        assert season_fraction(item) == pytest.approx(expected)

    def test_a_fresh_season_shows_no_progress_rather_than_a_tenth(self):
        assert season_fraction({"next_episode": 1, "next_season_total_episodes": 10}) == 0.0

    def test_an_unknown_season_size_has_no_ring(self):
        assert season_fraction({"next_episode": 3, "next_season_total_episodes": None}) is None


def _text_values(control) -> list[str]:
    found = [control.value] if isinstance(control, ft.Text) else []
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            found += _text_values(child)
    return found


class TestHomeTitlesFollowTheLanguageAndTitleSetting:
    def test_home_asks_the_server_for_titles_in_the_app_language(self):
        page = fake_full_page()
        page._renar_lang = "es"
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api = make_home_api(items=[])
        home_view(page, api)
        assert api.list_media.call_args.args[0].lang == "es"

    def test_rows_show_the_original_title_when_the_account_asks_for_it(self):
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        item = {**TV_ITEM, "display_title": "Localized", "original_title": "Original"}
        api = make_home_api(items=[item], user={"is_premium": False, "home_hero_enabled": False})
        with patch("views.library.library_view.get_title_names", return_value=TitleNames.ORIGINAL):
            view = home_view(page, api)
        texts = _text_values(view)
        assert "Original" in texts
        assert "Breaking Bad" not in texts and "Localized" not in texts


class TestHomeViewParallelFetch:
    def test_me_and_watching_list_are_fetched_concurrently(self, overlap):
        page = fake_full_page()
        api = make_home_api()
        user = {"is_premium": False, "home_hero_enabled": True}
        api.me.side_effect = overlap.waiting(user)
        api.list_media.side_effect = overlap.starting([TV_ITEM])
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        home_view(page, api)
        assert overlap.overlapped == [True]
        api.list_media.assert_called_once_with(
            MediaQuery(status_filter="watching", order_by="last_watched", limit=20, lang="en")
        )
        key, (hero, _prefs, items) = api.cache_set_changed.call_args.args
        assert key == "home" and hero is True and items == [TV_ITEM]

    def test_me_failure_caches_nothing(self):
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        api = make_home_api(error=RuntimeError("down"))
        api.list_media.return_value = []
        home_view(page, api)
        api.cache_set_changed.assert_not_called()

    def test_retry_timer_is_daemon_so_quitting_never_waits_on_it(self, monkeypatch):
        import views.home.home_view as hv

        timers = []

        class FakeTimer:
            def __init__(self, interval, fn):
                self.interval, self.daemon = interval, False
                timers.append(self)

            def start(self):
                pass

        monkeypatch.setattr(hv.threading, "Timer", FakeTimer)
        page = fake_full_page()
        page.run_thread = lambda fn, *a, **k: fn(*a, **k)
        home_view(page, make_home_api(error=RuntimeError("down")))
        assert timers and all(t.daemon for t in timers)


@pytest.mark.parametrize(
    ("color", "haloed"), [("#ffffff", True), ("#000000", True), ("#808080", True), ("#ff0000", False)]
)
def test_a_chip_color_that_could_vanish_gets_its_halo(color, haloed):
    """Regression: a white or black percentage was invisible in one theme."""
    dot, text = _chip("40%", color).content.controls
    assert bool(text.style and text.style.shadow) is haloed
    assert bool(dot.border) is haloed
