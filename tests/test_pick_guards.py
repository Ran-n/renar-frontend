#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:37:49.053792
Revised: 2026/12/16 01:27:35.909754
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import flet as ft
from test_appearance_colors_view import PREMIUM_USER as APPEARANCE_PREMIUM
from test_appearance_colors_view import _find_clickable_swatches, _pill_content_after_switch, _status_content
from test_appearance_colors_view import fake_page as appearance_page
from test_appearance_colors_view import make_api as appearance_api
from test_premium_view import fake_page as premium_page
from test_premium_view import make_api as premium_api
from test_profile_view import MINIMAL_SERVER, MINIMAL_SOCIAL, MINIMAL_STATS, MINIMAL_USER
from test_profile_view import fake_page as profile_page
from test_profile_view import make_api as profile_api

from api_client import ApiError
from views.premium.premium_view import premium_view
from views.profile.appearance_colors_view import appearance_colors_view
from views.profile.profile_view import profile_view

_BUSY = "The server is busy, please try again"
_TOLD = "Could not save this setting"
_STILL_SAVING = "Still saving the last change."
_STILL_APPLYING = "An image is still being applied."


def _status_rows(view) -> list:
    return [c for c in _status_content(view).controls if isinstance(getattr(c, "data", None), dict)]


def _swatch(row, index: int) -> ft.Control:
    return row.content.controls[1].controls[index]


def _tap(control) -> None:
    control.on_click(SimpleNamespace(control=control))


def _sent(api, field: str, index: int = 0) -> str | None:
    """The one colour a pick sent: `field` is `status_colors` or `countdown_colors`."""
    sent = api.update_premium_style.call_args_list[index].args[0]
    return next(iter(getattr(sent, field).values()))


def _urgent_picker(view) -> ft.Column:
    """The 'Today / tomorrow' countdown picker of the pill tab."""
    return _pill_content_after_switch(view).controls[1].content.controls[2]


def _switches(ctrl) -> list[ft.Switch]:
    """Every Switch under a control, through the attributes the tiles nest them in."""
    found: list[ft.Switch] = []
    if isinstance(ctrl, ft.Switch):
        found.append(ctrl)
    for attr in ("controls", "content", "trailing"):
        value = getattr(ctrl, attr, None)
        for child in value if isinstance(value, list) else [value]:
            if child is not None and not isinstance(child, str):
                found.extend(_switches(child))
    return found


class TestColourPickRefusal:
    def test_a_pick_while_another_is_saving_is_refused_and_its_row_shows_the_saved_colour(self):
        api = appearance_api({**APPEARANCE_PREMIUM, "status_colors": {}})
        page = appearance_page()
        page.show_dialog = MagicMock()
        view = appearance_colors_view(page, api)
        first, second = _status_rows(view)[:2]
        back = MagicMock()
        second.data["set_value"] = back

        def busy_then_fail(_style):
            _tap(_swatch(second, 1))  # the second tap, while this save is still running
            raise ApiError(500, _BUSY)

        api.update_premium_style.side_effect = busy_then_fail
        _tap(_swatch(first, 1))
        assert api.update_premium_style.call_count == 1  # the refused pick sent nothing
        back.assert_called_once_with(None)  # nothing saved for that status: the row shows none
        told = [c.args[0].content.value for c in page.show_dialog.call_args_list]
        assert _STILL_SAVING in told  # the refusal says the last change is still saving, not that it failed
        assert _TOLD not in told

    def test_a_failed_pick_goes_back_to_the_last_saved_colour(self):
        api = appearance_api({**APPEARANCE_PREMIUM, "status_colors": {}})
        view = appearance_colors_view(appearance_page(), api)
        row = _status_rows(view)[0]
        spy = MagicMock()
        row.data["set_value"] = spy
        api.update_premium_style.side_effect = [APPEARANCE_PREMIUM, ApiError(500, _BUSY)]
        _tap(_swatch(row, 1))  # saved
        _tap(_swatch(row, 2))  # fails
        saved = next(iter(api.update_premium_style.call_args_list[0].args[0].status_colors.values()))
        assert spy.call_args_list[-1] == call(saved)


class TestSwitchRefusal:
    def test_a_toggle_while_the_switch_is_saving_is_refused_and_the_switch_shows_the_saved_value(self):
        api = profile_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.token = "session token"  # the profile load reads the session token; a bare mock has none
        page = profile_page()
        view = profile_view(page, api)
        sw = _switches(view)[0]
        original = sw.value

        def busy_then_fail(*_args, **_kwargs):
            sw.value = not sw.value
            sw.on_change(SimpleNamespace(control=sw))  # the second toggle, while this one saves
            raise ApiError(500, _BUSY)

        api.update_profile.side_effect = busy_then_fail
        sw.value = not original
        sw.on_change(SimpleNamespace(control=sw))
        assert api.update_profile.call_count == 1
        assert sw.value == original
        shown = [d.content.value for d in page._dialogs if isinstance(d, ft.SnackBar)]
        assert _STILL_SAVING in shown  # the refused toggle says the last change is still saving
        assert _TOLD not in shown


class TestBackgroundApplyOnce:
    def test_a_second_background_while_one_applies_is_refused(self):
        captured: dict = {}

        def fake_picker(*args):  # (page, on_pick, set_status, _): only the pick callback matters here
            captured["pick"] = args[1]
            return lambda e=None: None

        def confirm_at_once(pg, raw, **options):  # the position dialog, confirmed straight away
            captured["confirm"] = options["on_confirm"]
            options["on_confirm"](raw, None)

        api = premium_api({"id": 1, "username": "u", "is_premium": True}, ["#ff0000"])

        def busy_then_fail(*_args, **_kwargs):
            captured["confirm"](b"second", None)  # a second upload while this one applies
            raise ApiError(500, _BUSY)

        api.update_profile.side_effect = busy_then_fail
        page = premium_page()
        page.show_dialog = MagicMock()
        with (
            patch("views.premium.premium_view.image_file_picker", fake_picker),
            patch("views.premium.premium_view.open_position_dialog", confirm_at_once),
        ):
            premium_view(page, api)
            captured["pick"](b"first")
        assert api.update_profile.call_count == 1
        told = [c.args[0].content.value for c in page.show_dialog.call_args_list]
        assert _STILL_APPLYING in told  # the refused second upload is said out loud, not dropped
        assert _TOLD not in told  # and not as a failed setting save


class TestSameRowRefusal:
    def test_a_pick_refused_on_the_status_row_being_saved_shows_the_colour_in_flight(self):
        api = appearance_api({**APPEARANCE_PREMIUM, "status_colors": {}})
        api.token = None
        view = appearance_colors_view(appearance_page(), api)
        row = _status_rows(view)[0]
        spy = MagicMock()
        row.data["set_value"] = spy

        def busy_then_succeed(_style):
            _tap(_swatch(row, 2))  # the same row again, while its first colour saves
            return APPEARANCE_PREMIUM

        api.update_premium_style.side_effect = busy_then_succeed
        _tap(_swatch(row, 1))
        assert api.update_premium_style.call_count == 1
        assert spy.call_args_list == [call(_sent(api, "status_colors"))]

    def test_a_refused_status_pick_goes_back_to_the_saved_colour_when_the_save_fails(self):
        api = appearance_api({**APPEARANCE_PREMIUM, "status_colors": {}})
        api.token = None
        view = appearance_colors_view(appearance_page(), api)
        row = _status_rows(view)[0]
        spy = MagicMock()
        row.data["set_value"] = spy

        def busy_then_fail(_style):
            _tap(_swatch(row, 2))
            raise ApiError(500, _BUSY)

        api.update_premium_style.side_effect = busy_then_fail
        _tap(_swatch(row, 1))
        assert spy.call_args_list == [call(_sent(api, "status_colors")), call(None)]

    def test_a_refused_countdown_pick_shows_the_colour_in_flight_when_the_save_succeeds(self):
        api = appearance_api(APPEARANCE_PREMIUM)
        api.token = None
        view = appearance_colors_view(appearance_page(), api)
        picker = _urgent_picker(view)
        spy = MagicMock()
        picker.data["set_value"] = spy
        blue, green = _find_clickable_swatches(picker)[-1], _find_clickable_swatches(picker)[-2]

        def busy_then_succeed(_style):
            _tap(green)  # the same tier again, while its first colour saves
            return APPEARANCE_PREMIUM

        api.update_premium_style.side_effect = busy_then_succeed
        _tap(blue)
        assert api.update_premium_style.call_count == 1
        assert spy.call_args_list == [call(_sent(api, "countdown_colors"))]

    def test_a_refused_countdown_pick_goes_back_to_the_saved_colour_when_the_save_fails(self):
        api = appearance_api(APPEARANCE_PREMIUM)
        api.token = None
        view = appearance_colors_view(appearance_page(), api)
        picker = _urgent_picker(view)
        spy = MagicMock()
        picker.data["set_value"] = spy
        blue, green = _find_clickable_swatches(picker)[-1], _find_clickable_swatches(picker)[-2]

        def busy_then_fail(_style):
            _tap(green)
            raise ApiError(500, _BUSY)

        api.update_premium_style.side_effect = busy_then_fail
        _tap(blue)
        saved = APPEARANCE_PREMIUM["countdown_colors"]["urgent"]
        assert spy.call_args_list == [call(_sent(api, "countdown_colors")), call(saved)]


class TestPremiumPickRefusal:
    def test_a_colour_tap_refused_while_another_saves_is_said_out_loud_and_moves_nothing(self):
        api = premium_api({"id": 1, "username": "u", "is_premium": True}, ["#ff0000", "#00ff00", "#0000ff"])
        api.token = None
        page = premium_page()
        page.show_dialog = MagicMock()
        view = premium_view(page, api)
        swatches = _find_clickable_swatches(view)
        assert len(swatches) == 6  # ring row, then name row
        ring, name = swatches[:3], swatches[3:]
        before = [s.border for s in swatches]

        def busy_then_fail(_style):
            _tap(name[0])  # the name colour, tapped while the ring colour saves
            raise ApiError(500, _BUSY)

        api.update_premium_style.side_effect = busy_then_fail
        _tap(ring[0])
        assert api.update_premium_style.call_count == 1
        told = [c.args[0].content.value for c in page.show_dialog.call_args_list]
        assert _STILL_SAVING in told  # said as a refusal of the save still running, not as a failed save
        assert _TOLD not in told
        assert [s.border for s in swatches] == before


class TestSwitchPendingValue:
    def test_a_refused_toggle_keeps_the_switch_on_the_value_being_saved_when_the_save_succeeds(self):
        api = profile_api(MINIMAL_USER, MINIMAL_STATS, MINIMAL_SOCIAL, MINIMAL_SERVER)
        api.token = None
        view = profile_view(profile_page(), api)
        sw = _switches(view)[0]
        original = sw.value
        seen: dict = {}

        def toggle_back_then_succeed(*_args, **_kwargs):
            sw.value = original
            sw.on_change(SimpleNamespace(control=sw))  # a second toggle, while this one saves
            seen["refused"] = sw.value
            return MINIMAL_USER

        api.update_profile.side_effect = toggle_back_then_succeed
        sw.value = not original
        sw.on_change(SimpleNamespace(control=sw))
        assert api.update_profile.call_count == 1
        assert seen["refused"] == (not original)
        assert sw.value == (not original)
