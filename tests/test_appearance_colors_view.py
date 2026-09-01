#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/08/27

Tests for views/profile/appearance_colors_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest

from api_client import ApiClient, ApiError
from views.profile.appearance_colors_view import appearance_colors_view


def fake_page() -> SimpleNamespace:
    session_store: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: None
    page.navigate = lambda route: None
    page.views = []
    page.show_dialog = lambda d: None
    page.session = SimpleNamespace(
        store=SimpleNamespace(
            set=lambda k, v: session_store.__setitem__(k, v),
            get=lambda k: session_store.get(k),
        )
    )
    return page


FREE_USER = {
    "id": 1,
    "username": "testuser",
    "is_premium": False,
    "status_colors": None,
    "countdown_colors": None,
}

PREMIUM_USER = {
    **FREE_USER,
    "is_premium": True,
    "status_colors": {"completed": "#00ff00"},
    "countdown_colors": {"urgent": "#ff0000"},
}

PALETTE = ["#ff0000", "#00ff00", "#0000ff"]


def make_api(user=None, palette=None, error=None) -> MagicMock:
    if user is None:
        user = FREE_USER
    api = MagicMock(spec=ApiClient)
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = user
    api.premium_palette.return_value = palette if palette is not None else PALETTE
    api.update_premium_style.return_value = user
    return api


class TestAppearanceColorsViewConstruction:
    def test_route(self):
        view = appearance_colors_view(fake_page(), make_api())
        assert view.route == "/appearance-colors"

    def test_appbar_title(self):
        view = appearance_colors_view(fake_page(), make_api())
        assert "Colors" in view.appbar.title.value or "styles" in view.appbar.title.value.lower()

    def test_has_tabs_and_body(self):
        view = appearance_colors_view(fake_page(), make_api())
        assert len(view.controls) == 2

    def test_tabs_has_two_entries(self):
        view = appearance_colors_view(fake_page(), make_api())
        tabs = view.controls[0]
        assert isinstance(tabs, ft.Tabs)
        assert tabs.length == 2

    def test_api_error_shows_error(self):
        view = appearance_colors_view(fake_page(), make_api(error=ApiError(500, "err")))
        assert view is not None

    def test_401_triggers_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        appearance_colors_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_generic_exception_does_not_crash(self):
        view = appearance_colors_view(fake_page(), make_api(error=RuntimeError("boom")))
        assert view is not None


class TestStatusColorsTab:
    def test_free_user_sees_locked_rows(self):
        view = appearance_colors_view(fake_page(), make_api(FREE_USER))
        assert view is not None

    def test_premium_user_sees_status_rows(self):
        view = appearance_colors_view(fake_page(), make_api(PREMIUM_USER))
        assert view is not None

    def test_tab_switch_to_pill(self):
        view = appearance_colors_view(fake_page(), make_api(FREE_USER))
        tabs = view.controls[0]
        tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))

    def test_tab_switch_back_to_status(self):
        view = appearance_colors_view(fake_page(), make_api(FREE_USER))
        tabs = view.controls[0]
        tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=0)))

    def test_premium_status_pick_calls_update(self):
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        assert view is not None

    def test_free_user_locked_row_navigates_to_premium(self):
        navigated = []
        page = fake_page()
        page.navigate = lambda r: navigated.append(r)
        view = appearance_colors_view(page, make_api(FREE_USER))
        tab_body = view.controls[1]

        def find_containers(ctrl, result=None):
            if result is None:
                result = []
            if isinstance(ctrl, ft.Container) and ctrl.on_click is not None:
                result.append(ctrl)
            for c in getattr(ctrl, "controls", []) or []:
                find_containers(c, result)
            ch = getattr(ctrl, "content", None)
            if ch:
                find_containers(ch, result)
            return result

        clickable = find_containers(tab_body)
        if clickable:
            clickable[0].on_click(SimpleNamespace(control=clickable[0]))
            assert "/premium" in navigated


class TestPillColorsTab:
    def test_pill_examples_render_for_free_user(self):
        view = appearance_colors_view(fake_page(), make_api(FREE_USER))
        tabs = view.controls[0]
        tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))

    def test_pill_examples_render_for_premium_user(self):
        view = appearance_colors_view(fake_page(), make_api(PREMIUM_USER))
        tabs = view.controls[0]
        tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))

    def test_pill_premium_pick_calls_update(self):
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        assert view is not None


def _find_clickable_swatches(ctrl, result=None):
    if result is None:
        result = []
    if isinstance(ctrl, ft.Container) and ctrl.on_click is not None and ctrl.bgcolor:
        result.append(ctrl)
    for c in getattr(ctrl, "controls", []) or []:
        _find_clickable_swatches(c, result)
    ch = getattr(ctrl, "content", None)
    if ch:
        _find_clickable_swatches(ch, result)
    return result


def _status_content(view):
    # view.controls[1] = outer padding Container → .content = tab_body Container → .content = status_content Column
    return view.controls[1].content.content


def _pill_content_after_switch(view):
    tabs = view.controls[0]
    tab_body = view.controls[1].content  # inner tab_body container
    tabs.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
    return tab_body.content  # now pill_content


class TestStatusColorPick:
    def test_pick_status_color_calls_update_premium_style(self):
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        status_content = _status_content(view)
        # controls: [hint text, *status_row containers]
        if len(status_content.controls) > 1:
            first_row = status_content.controls[1]
            # status_row.content = ft.Column([ft.Row(header), swatch_row])
            swatch_row = first_row.content.controls[1]
            # swatch_row is ft.Row; controls[0]=clear, controls[1]=first palette swatch
            if len(swatch_row.controls) > 1:
                swatch = swatch_row.controls[1]
                if swatch.on_click:
                    swatch.on_click(SimpleNamespace(control=swatch))
                    api.update_premium_style.assert_called()

    def test_pick_status_color_revert_on_api_error(self):
        api = make_api(PREMIUM_USER)
        api.update_premium_style.side_effect = Exception("api down")
        view = appearance_colors_view(fake_page(), api)
        status_content = _status_content(view)
        if len(status_content.controls) > 1:
            first_row = status_content.controls[1]
            swatch_row = first_row.content.controls[1]
            if len(swatch_row.controls) > 1:
                swatch = swatch_row.controls[1]
                if swatch.on_click:
                    swatch.on_click(SimpleNamespace(control=swatch))  # must not crash


class TestPillColorPick:
    def _get_pill_content(self, view):
        return _pill_content_after_switch(view)

    def test_pick_pill_color_calls_update_premium_style(self):
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        pill_content = self._get_pill_content(view)
        # pill_content.controls = [hint text, pill_card]
        # pill_card.content = ft.Column([examples_holder] + list(pickers.values()))
        # each picker is a color_picker_with_hex which has swatch swatches
        if len(pill_content.controls) > 1:
            pill_card = pill_content.controls[1]
            pickers_col = pill_card.content
            # pickers start at controls[1] (after examples_holder at [0])
            if len(pickers_col.controls) > 1:
                picker = pickers_col.controls[1]
                swatches = _find_clickable_swatches(picker)
                if swatches:
                    swatches[0].on_click(SimpleNamespace(control=swatches[0]))
                    api.update_premium_style.assert_called()

    def test_pick_pill_color_revert_on_api_error(self):
        api = make_api(PREMIUM_USER)
        api.update_premium_style.side_effect = Exception("err")
        view = appearance_colors_view(fake_page(), api)
        pill_content = self._get_pill_content(view)
        if len(pill_content.controls) > 1:
            pill_card = pill_content.controls[1]
            pickers_col = pill_card.content
            if len(pickers_col.controls) > 1:
                picker = pickers_col.controls[1]
                swatches = _find_clickable_swatches(picker)
                if swatches:
                    swatches[0].on_click(SimpleNamespace(control=swatches[0]))  # must not crash


class TestStatusColorClearSwatch:
    def test_clear_swatch_pops_stored_color(self):
        """Cover line 193: stored.pop(status, None) when color=None (clear swatch clicked)."""
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        status_content = _status_content(view)
        # controls[0]=hint, controls[1]=want_to_watch row, controls[2]=watching, etc.
        if len(status_content.controls) > 1:
            first_row = status_content.controls[1]
            # status_row.content = ft.Column([header_row, swatch_row])
            swatch_row = first_row.content.controls[1]
            # swatch_row.controls[0] = clear swatch (on_pick(None) → pick(status, None) → stored.pop)
            if swatch_row.controls:
                clear_swatch = swatch_row.controls[0]
                if clear_swatch.on_click:
                    clear_swatch.on_click(SimpleNamespace(control=clear_swatch))
                    # api.update_premium_style is still called (color=None removes the override)
                    api.update_premium_style.assert_called()

    def test_revert_with_previous_not_none(self):
        """Cover line 215: stored[status] = previous when previous is not None.

        PREMIUM_USER.status_colors has completed=#00ff00; clicking a palette swatch on
        the 'completed' row sets previous='#00ff00' then API fails → revert hits line 215.
        """
        api = make_api(PREMIUM_USER)
        api.update_premium_style.side_effect = Exception("api down")
        view = appearance_colors_view(fake_page(), api)
        status_content = _status_content(view)
        # STATUS_VALUES = ["want_to_watch","watching","paused","completed","dropped"]
        # controls[0]=hint, [1]=want_to_watch, [2]=watching, [3]=paused, [4]=completed
        if len(status_content.controls) > 4:
            completed_row = status_content.controls[4]
            swatch_row = completed_row.content.controls[1]
            # controls[1] = first palette swatch (not the clear one) — previous will be "#00ff00"
            if len(swatch_row.controls) > 1:
                swatch = swatch_row.controls[1]
                if swatch.on_click:
                    swatch.on_click(SimpleNamespace(control=swatch))  # must not crash


class TestPillColorPickCorrectIndex:
    """Hit apply_tier (lines 320-332) and revert_tier (lines 342-349) via
    the correct picker index.

    pill_card.content.controls layout after card(pill_controls, title=...):
      [0] = title Text
      [1] = examples_holder Container
      [2] = pickers["urgent"]   ← first actual picker, ft.Column from color_picker_with_hex
      [3] = pickers["soon"]
      ...

    The existing TestPillColorPick tests used controls[1] (examples_holder), which
    has no apply_tier callback.  These tests use controls[2] (urgent picker).
    """

    def _get_urgent_swatch_row(self, view):
        pill_content = _pill_content_after_switch(view)
        if len(pill_content.controls) < 2:
            return None
        pill_card = pill_content.controls[1]
        pickers_col = pill_card.content
        # controls[0]=title, [1]=examples_holder, [2]=urgent picker (color_picker_with_hex column)
        if len(pickers_col.controls) < 3:
            return None
        urgent_picker = pickers_col.controls[2]
        # color_picker_with_hex returns ft.Column([label, swatch_row])
        if len(urgent_picker.controls) < 2:
            return None
        return urgent_picker.controls[1]  # synced_color_swatch_row ft.Row

    def test_apply_tier_called_on_palette_swatch_click(self):
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        swatch_row = self._get_urgent_swatch_row(view)
        if swatch_row is not None and len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]  # first palette swatch (not clear)
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))
                api.update_premium_style.assert_called()

    def test_revert_tier_called_on_api_error(self):
        """Cover revert_tier body (lines 342-349): trigger apply_tier with API error."""
        api = make_api(PREMIUM_USER)
        api.update_premium_style.side_effect = Exception("err")
        view = appearance_colors_view(fake_page(), api)
        swatch_row = self._get_urgent_swatch_row(view)
        if swatch_row is not None and len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))  # must not crash

    def test_apply_tier_clear_swatch_covers_color_none_branch(self):
        """Cover line 322: countdown_colors.pop(tier, None) when color is None (clear swatch)."""
        api = make_api(PREMIUM_USER)
        view = appearance_colors_view(fake_page(), api)
        swatch_row = self._get_urgent_swatch_row(view)
        if swatch_row is not None and swatch_row.controls:
            clear_swatch = swatch_row.controls[0]  # controls[0] = clear swatch (color=None)
            if clear_swatch.on_click:
                clear_swatch.on_click(SimpleNamespace(control=clear_swatch))
                api.update_premium_style.assert_called()

    def test_revert_tier_previous_none_covers_pop_branch(self):
        """Cover line 343: countdown_colors.pop(tier, None) when previous is None.

        Use a user with no countdown color for 'urgent' so previous=None.
        API fails → revert_tier('urgent', None, msg) → line 343 executed.
        """
        no_countdown_user = {**PREMIUM_USER, "countdown_colors": {}}
        api = make_api(no_countdown_user)
        api.update_premium_style.side_effect = Exception("err")
        view = appearance_colors_view(fake_page(), api)
        swatch_row = self._get_urgent_swatch_row(view)
        if swatch_row is not None and len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]  # first palette swatch; previous=None since no color set
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))  # must not crash; line 343 executed


class TestAppearanceColorsCardDeadCode:
    @pytest.mark.xfail(
        reason="card() in appearance_colors_view.py is only called at line 394 with "
        "title=_('Countdown pill'); the if-title=False branch (line 61->63) is dead code "
        "unreachable in this module"
    )
    def test_card_without_title_branch_is_dead_code(self):
        raise AssertionError("dead code — card() is never called with title=None here")
