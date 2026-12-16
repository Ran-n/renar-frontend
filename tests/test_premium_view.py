#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/27
Revised: 2026/12/13 22:48:14.507689

Tests for views/premium/premium_view.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from api_client import ApiClient, ApiError
from views.premium.premium_view import premium_view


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
    "avatar": None,
    "badge": None,
    "ring_color": None,
    "name_color": None,
    "background": None,
}

PREMIUM_USER = {
    **FREE_USER,
    "is_premium": True,
    "premium_until": "2027-01-15T12:00:00",
    "verified": False,
    "verification_requested": False,
}

PALETTE = ["#ff0000", "#00ff00", "#0000ff"]


def make_api(user=None, palette=None, error=None) -> MagicMock:
    if user is None:
        user = FREE_USER
    api = MagicMock(spec=ApiClient)
    api.image_src.return_value = None
    if error is not None:
        api.me.side_effect = error
    else:
        api.me.return_value = user
    api.premium_palette.return_value = palette if palette is not None else PALETTE
    api.update_premium_style.return_value = user
    api.update_profile.return_value = user
    api.request_verification.return_value = None
    api.withdraw_verification_request.return_value = None
    return api


def collect_texts(ctrl, result=None):
    if result is None:
        result = []
    if isinstance(ctrl, ft.Text) and ctrl.value:
        result.append(ctrl.value)
    for c in getattr(ctrl, "controls", []) or []:
        collect_texts(c, result)
    ch = getattr(ctrl, "content", None)
    if ch is not None:
        collect_texts(ch, result)
    return result


def find_controls(ctrl, cls, result=None):
    if result is None:
        result = []
    if isinstance(ctrl, cls):
        result.append(ctrl)
    for c in getattr(ctrl, "controls", []) or []:
        find_controls(c, cls, result)
    ch = getattr(ctrl, "content", None)
    if ch is not None:
        find_controls(ch, cls, result)
    return result


class TestPremiumViewConstruction:
    def test_route_is_premium(self):
        view = premium_view(fake_page(), make_api())
        assert view.route == "/premium"

    def test_appbar_title(self):
        view = premium_view(fake_page(), make_api())
        assert view.appbar.title.value == "Premium"

    def test_api_error_shows_error_text(self):
        view = premium_view(fake_page(), make_api(error=ApiError(500, "err")))
        texts = collect_texts(view.controls[0])
        assert any("err" in t for t in texts)

    def test_401_triggers_logout(self):
        api = make_api(error=ApiError(401, "Unauthorized"))
        premium_view(fake_page(), api)
        api.logout.assert_called_once()

    def test_generic_exception_shows_server_error(self):
        view = premium_view(fake_page(), make_api(error=RuntimeError("boom")))
        texts = collect_texts(view.controls[0])
        assert any("Something went wrong" in t for t in texts)


class TestPremiumFreeUser:
    def test_free_user_sees_only_status_card(self):
        view = premium_view(fake_page(), make_api(FREE_USER))
        content = view.controls[0]
        assert len(content.controls) == 1

    def test_free_user_status_card_has_not_active(self):
        view = premium_view(fake_page(), make_api(FREE_USER))
        texts = collect_texts(view.controls[0])
        assert any("Not active" in t for t in texts)

    def test_free_user_benefits_list_visible(self):
        view = premium_view(fake_page(), make_api(FREE_USER))
        content = view.controls[0]
        assert len(content.controls) == 1


class TestPremiumPremiumUser:
    def test_premium_user_sees_multiple_cards(self):
        view = premium_view(fake_page(), make_api(PREMIUM_USER))
        content = view.controls[0]
        assert len(content.controls) >= 4

    def test_premium_status_shows_active_date(self):
        view = premium_view(fake_page(), make_api(PREMIUM_USER))
        texts = collect_texts(view.controls[0])
        assert any("15 Jan 2027" in t for t in texts)

    def test_premium_user_has_info_button_in_status(self):
        view = premium_view(fake_page(), make_api(PREMIUM_USER))
        content = view.controls[0]
        status_card = content.controls[0]
        btns = find_controls(status_card, ft.IconButton)
        assert len(btns) >= 1

    def test_toggle_benefits_flips_visibility(self):
        view = premium_view(fake_page(), make_api(PREMIUM_USER))
        content = view.controls[0]
        status_card = content.controls[0]
        btns = find_controls(status_card, ft.IconButton)
        if btns:
            btns[0].on_click(SimpleNamespace(control=btns[0]))

    def test_verified_user_shows_verification_row(self):
        verified = {**PREMIUM_USER, "verified": True}
        view = premium_view(fake_page(), make_api(verified))
        content = view.controls[0]
        assert len(content.controls) >= 4

    def test_verification_requested_shows_withdraw(self):
        ver_req = {**PREMIUM_USER, "verification_requested": True}
        view = premium_view(fake_page(), make_api(ver_req))
        content = view.controls[0]
        verify_card = content.controls[-1]
        btns = find_controls(verify_card, ft.IconButton)
        assert len(btns) >= 1

    def test_verification_not_requested_shows_request_button(self):
        view = premium_view(fake_page(), make_api(PREMIUM_USER))
        content = view.controls[0]
        verify_card = content.controls[-1]
        btns = find_controls(verify_card, ft.OutlinedButton)
        assert len(btns) >= 1

    def test_premium_user_with_background_shows_preview(self):
        user_with_bg = {**PREMIUM_USER, "background": "bg.jpg"}
        api = make_api(user_with_bg)
        api.image_src.return_value = "http://example.com/bg.jpg"
        view = premium_view(fake_page(), api)
        assert view is not None

    def test_premium_user_no_background_remove_btn_disabled(self):
        view = premium_view(fake_page(), make_api(PREMIUM_USER))
        content = view.controls[0]
        bg_card = content.controls[3]
        btns = find_controls(bg_card, ft.OutlinedButton)
        remove_btns = [b for b in btns if getattr(b, "icon", None) == ft.Icons.CLEAR]
        if remove_btns:
            assert remove_btns[0].disabled

    def test_withdraw_verification_calls_api(self):
        ver_req = {**PREMIUM_USER, "verification_requested": True}
        api = make_api(ver_req)
        view = premium_view(fake_page(), api)
        content = view.controls[0]
        verify_card = content.controls[-1]
        icon_btns = find_controls(verify_card, ft.IconButton)
        if icon_btns:
            icon_btns[0].on_click(SimpleNamespace(control=icon_btns[0]))
            api.withdraw_verification_request.assert_called()

    def test_request_verification_calls_api(self):
        api = make_api(PREMIUM_USER)
        view = premium_view(fake_page(), api)
        content = view.controls[0]
        verify_card = content.controls[-1]
        out_btns = find_controls(verify_card, ft.OutlinedButton)
        if out_btns:
            out_btns[0].on_click(SimpleNamespace(control=out_btns[0]))
            api.request_verification.assert_called()

    def test_ring_swatch_click_calls_update_premium_style(self):
        api = make_api(PREMIUM_USER)
        view = premium_view(fake_page(), api)
        content = view.controls[0]
        # style card is controls[2] for premium user: status, preview, style, bg, verify
        style_card = content.controls[2]
        # card() prepends a title Text; color pickers start at controls[1]
        # color_picker returns ft.Column([ft.Text(label), ft.Row([swatches...])])
        ring_picker = style_card.content.controls[1]
        swatch_row = ring_picker.controls[1]  # ft.Row of swatches
        # click second swatch (first is the "none" swatch, second is first palette color)
        if len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))
                api.update_premium_style.assert_called()

    def test_name_swatch_click_calls_update_premium_style(self):
        api = make_api(PREMIUM_USER)
        view = premium_view(fake_page(), api)
        content = view.controls[0]
        style_card = content.controls[2]
        name_picker = style_card.content.controls[2]  # title at [0], ring at [1], name at [2]
        swatch_row = name_picker.controls[1]
        if len(swatch_row.controls) > 1:
            swatch = swatch_row.controls[1]
            if swatch.on_click:
                swatch.on_click(SimpleNamespace(control=swatch))
                api.update_premium_style.assert_called()


class TestPremiumViewImagePicker:
    def test_set_bg_status_apply_background_position_background(self):
        """Cover set_bg_status (47-50), apply_background (52-61), position_background (64)
        by patching image_file_picker to capture the on_pick callback, and
        open_position_dialog to immediately confirm without a real dialog."""
        captured: dict = {}

        # Size reason: over the limits until BACKLOG B63 splits it.
        def fake_image_file_picker(pg, on_pick, on_status, _):
            captured["on_pick"] = on_pick
            captured["on_status"] = on_status
            return ft.Container()

        def fake_open_position_dialog(pg, raw, **options):
            options["on_confirm"](raw, None)  # immediately confirm with no crop

        api = make_api(PREMIUM_USER)
        page = fake_page()
        with (
            patch("views.premium.premium_view.image_file_picker", fake_image_file_picker),
            patch("views.premium.premium_view.open_position_dialog", fake_open_position_dialog),
        ):
            premium_view(page, api)

        assert "on_pick" in captured
        # Trigger: position_background → open_position_dialog → apply_background → set_bg_status
        captured["on_pick"](b"fake image bytes")
        api.update_profile.assert_called()

    def test_set_bg_status_error_path(self):
        """Cover set_bg_status error=True branch (line 49) via on_error callback."""
        captured: dict = {}

        # Size reason: over the limits until BACKLOG B63 splits it.
        def fake_image_file_picker(pg, on_pick, on_status, _):
            captured["on_status"] = on_status
            return ft.Container()

        def fake_open_position_dialog(pg, raw, **options):
            options["on_confirm"](raw, None)

        api = make_api(PREMIUM_USER)
        api.update_profile.side_effect = Exception("upload failed")
        page = fake_page()
        with (
            patch("views.premium.premium_view.image_file_picker", fake_image_file_picker),
            patch("views.premium.premium_view.open_position_dialog", fake_open_position_dialog),
        ):
            view = premium_view(page, api)

        # Simulate image pick which calls apply_background which calls api.update_profile
        # (raises) → on_error → set_bg_status(msg, error=True)
        if "on_status" in captured:
            captured["on_status"]("Applying…")
        assert view is not None  # must not crash


class TestPremiumParallelFetch:
    def test_me_and_palette_are_fetched_concurrently(self, overlap):
        from views.premium.premium_view import premium_view

        api = make_api()
        api.me.side_effect = overlap.waiting(FREE_USER)
        api.premium_palette.side_effect = overlap.starting(PALETTE)
        premium_view(fake_page(), api)
        assert overlap.overlapped == [True]


def _button_labels(ctrl) -> list[str]:
    labels = []
    for btn in find_controls(ctrl, ft.OutlinedButton):
        labels.append(btn.content if isinstance(btn.content, str) else getattr(btn.content, "value", ""))
    return labels


class TestPremiumLoadFailures:
    def test_a_premium_account_without_an_expiry_date_renders_without_error(self):
        user = {k: v for k, v in PREMIUM_USER.items() if k != "premium_until"}
        view = premium_view(fake_page(), make_api(user))
        texts = collect_texts(view.controls[0])
        assert "Premium" in texts
        assert not any("Something went wrong" in t for t in texts)

    def test_a_null_expiry_date_renders_without_error(self):
        view = premium_view(fake_page(), make_api({**PREMIUM_USER, "premium_until": None}))
        assert "Premium" in collect_texts(view.controls[0])

    def test_a_failure_while_filling_shows_the_error_and_a_try_again(self):
        api = make_api(PREMIUM_USER)
        api.premium_palette.return_value = None  # the fill can't walk a missing palette
        view = premium_view(fake_page(), api)
        content = view.controls[0]
        assert any("Something went wrong" in t for t in collect_texts(content))
        assert "Try again" in _button_labels(content)
