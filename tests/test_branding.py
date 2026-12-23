#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29
Revised: 2026/12/23 13:12:12.772975

Tests for branding/__init__.py: logo variants, badges, avatar, username
controls, animated logo inner classes, and interactive-mark gesture
machinery — exercised by constructing real widgets with a hashable
FakePage (WeakKeyDictionary-compatible) and asserting on the control tree.

Async inner-class lifecycle methods (_loop, _play_draw, did_mount,
will_unmount) are invoked directly since Flet's lifecycle callbacks are
plain Python callables; asyncio.run() drives coroutines. _mounted_page()
returns None for unmounted controls, so the methods exit early/cleanly
without a real server — see individual test docstrings for the exact path
each covers.
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
import weakref
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

import branding
from branding import Look, mark_gesture
from branding.mark_gesture import MarkLook, MarkOptions
from branding.name_contrast import SCRIM_BACKDROP, app_backdrop, contrast_ratio


class FakePage(SimpleNamespace):
    """Hashable so branding._page_logos (WeakKeyDictionary) can hold it."""

    __hash__ = object.__hash__


def make_page(theme_mode=ft.ThemeMode.DARK) -> FakePage:
    page = FakePage()
    page.theme_mode = theme_mode
    page.run_task = lambda fn, *a, **k: None
    return page


_FAKE_FRAMES = [("data:image/png;base64,abc", 50), ("data:image/png;base64,def", 50)]
_FAKE_B64 = "data:image/png;base64,abc"


# ---------- _mounted_page ----------


class TestMountedPage:
    def test_returns_page_for_a_mounted_control(self):
        ctrl = SimpleNamespace(page="fake-page")
        assert branding._mounted_page(ctrl) == "fake-page"

    def test_returns_none_when_page_raises_runtime_error(self):
        class Unmounted:
            @property
            def page(self):
                raise RuntimeError("not mounted")

        assert branding._mounted_page(Unmounted()) is None


# ---------- _asset_b64 / _load_frames ----------


class TestAssetLoading:
    def test_asset_b64_returns_none_for_missing_file(self):
        result = branding._asset_b64("does_not_exist_xyz.png")
        assert result is None

    def test_load_frames_returns_none_for_missing_file(self):
        result = branding._load_frames("does_not_exist_xyz.bin")
        assert result is None


# ---------- _frames / __getattr__ ----------


class TestFramesLazyLoad:
    def test_frames_calls_getattr_when_key_not_cached(self):
        mod_globals = vars(branding)
        mod_globals.pop("DRAW_LOGO_FRAMES", None)
        result = branding._frames("DRAW_LOGO_FRAMES")
        assert result is None or isinstance(result, list)
        assert "DRAW_LOGO_FRAMES" in mod_globals

    def test_frames_returns_cached_value_on_second_call(self):
        vars(branding).pop("SPIN_LOGO_FRAMES", None)
        first = branding._frames("SPIN_LOGO_FRAMES")
        second = branding._frames("SPIN_LOGO_FRAMES")
        assert first is second

    @pytest.mark.parametrize("mode", [ft.ThemeMode.LIGHT, ft.ThemeMode.DARK])
    def test_frame_sets_for_a_page_are_its_looks_own(self, mode):
        names = branding.frame_sets_for(SimpleNamespace(theme_mode=mode))
        assert len(names) == 3
        assert all(name.endswith("_LIGHT") == (mode == ft.ThemeMode.LIGHT) for name in names)

    def test_load_frame_sets_loads_exactly_the_named_ones(self):
        for name in branding.FRAME_SETS:
            vars(branding).pop(name, None)
        branding.load_frame_sets(("SPIN_LOGO_FRAMES",))
        assert [name for name in branding.FRAME_SETS if name in vars(branding)] == ["SPIN_LOGO_FRAMES"]

    def test_getattr_raises_attribute_error_for_unknown_name(self):
        with pytest.raises(AttributeError):
            branding.__getattr__("NO_SUCH_FRAME_SET")


# ---------- logo ----------


class TestLogo:
    def test_returns_image_when_b64_available(self):
        result = branding.logo(40)
        assert isinstance(result, ft.Image)

    def test_called_without_page_does_not_register_in_page_logos(self):
        page = make_page()
        before = len(list(branding._page_logos.get(page, [])))
        branding.logo(40)
        after = len(list(branding._page_logos.get(page, [])))
        assert before == after

    def test_called_with_page_registers_image_for_sync(self):
        page = make_page()
        img = branding.logo(40, page=page)
        assert img in branding._page_logos.get(page, set())

    def test_returns_icon_fallback_when_no_b64(self):
        with patch.object(branding, "LOGO_B64", None), patch.object(branding, "LOGO_LIGHT_B64", None):
            result = branding.logo(40)
        assert isinstance(result, ft.Icon)

    def test_light_theme_page_gets_light_logo(self):
        page = make_page(ft.ThemeMode.LIGHT)
        with patch.object(branding, "LOGO_LIGHT_B64", "data:image/png;base64,light"):
            img = branding.logo(40, page=page)
        assert img.src == "data:image/png;base64,light"


# ---------- sync_logo_theme ----------


class TestSyncLogoTheme:
    def test_no_logos_registered_is_a_noop(self):
        page = make_page()
        branding.sync_logo_theme(page)

    def test_updates_src_on_all_registered_logos(self):
        page = make_page(ft.ThemeMode.DARK)
        img = branding.logo(40, page=page)
        page.theme_mode = ft.ThemeMode.LIGHT
        with patch.object(branding, "LOGO_LIGHT_B64", "data:image/png;base64,light"):
            branding.sync_logo_theme(page)
        assert img.src == "data:image/png;base64,light"

    def test_no_op_when_b64_is_none(self):
        page = make_page()
        img = branding.logo(40, page=page)
        assert img is not None
        with patch.object(branding, "LOGO_B64", None), patch.object(branding, "LOGO_LIGHT_B64", None):
            branding.sync_logo_theme(page)


# ---------- interactive_mark ----------


class TestInteractiveMark:
    def test_returns_gesture_detector_when_no_b64(self):
        result = branding.interactive_mark(MarkLook(None, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        assert isinstance(result, ft.GestureDetector)

    def test_returns_interactive_mark_with_b64(self):
        result = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        assert type(result).__name__ == "InteractiveMark"

    def test_no_double_tap_when_no_spin_frames(self):
        result = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, []), 40)
        assert result.on_double_tap is None

    def test_double_tap_wired_when_spin_frames_present(self):
        result = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        assert result.on_double_tap is not None

    def test_draw_calls_on_tap_when_provided(self):
        fired = []
        mark = branding.interactive_mark(
            MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40, MarkOptions(on_tap=lambda e: fired.append(e))
        )
        mark.draw(None)
        assert len(fired) == 1

    def test_draw_without_on_tap_does_not_raise(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40, MarkOptions(on_tap=None))
        mark.draw(None)

    def test_spin_returns_early_when_not_mounted(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        mark.spin(None)
        assert mark._playing is False

    def test_spin_done_clears_playing_flag(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        mark._playing = True
        mark._spin_done()
        assert mark._playing is False

    def test_start_draw_returns_early_when_not_mounted(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        mark._start_draw()

    def test_play_draw_exits_early_when_not_mounted(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        asyncio.run(mark._play_draw(mark._generation))
        assert mark._playing is False

    def test_play_draw_runtime_error_on_update_is_handled(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        mark._generation = 5

        class FakeMountedControl:
            @property
            def page(self):
                return "mounted"

        with patch.object(mark_gesture, "_mounted_page", return_value="mounted"):
            asyncio.run(mark._play_draw(5))

    def test_did_mount_triggers_auto_draw_when_flagged(self):
        mark = branding.interactive_mark(
            MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40, MarkOptions(auto_draw=True)
        )
        calls = []
        with patch.object(mark, "_start_draw", side_effect=lambda: calls.append(1)):
            mark.did_mount()
        assert len(calls) == 1

    def test_did_mount_no_auto_draw_skips_start_draw(self):
        mark = branding.interactive_mark(
            MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40, MarkOptions(auto_draw=False)
        )
        calls = []
        with patch.object(mark, "_start_draw", side_effect=lambda: calls.append(1)):
            mark.did_mount()
        assert calls == []

    def test_start_draw_schedules_task_when_page_is_mounted(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        run_calls = []
        fake_page = SimpleNamespace(run_task=lambda fn, *a: run_calls.append(fn))
        with patch.object(mark_gesture, "_mounted_page", return_value=fake_page):
            mark._start_draw()
        assert len(run_calls) == 1

    def test_spin_executes_when_mounted(self):
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)
        mark.content.update = lambda: None
        fake_page = SimpleNamespace(run_task=lambda fn, *a: None)
        with patch.object(mark_gesture, "_mounted_page", return_value=fake_page):
            mark.spin(None)
        assert mark._spin_angle > 0

    def test_play_draw_completes_all_frames_when_update_succeeds(self):
        frames = [("data:image/png;base64,a", 1), ("data:image/png;base64,b", 1)]
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, frames, frames), 40)
        mark.content.content.update = lambda: None
        fake_page = SimpleNamespace(run_task=lambda fn, *a: None)
        mark._generation = 0
        with patch.object(mark_gesture, "_mounted_page", return_value=fake_page):
            asyncio.run(mark._play_draw(0))
        assert mark._playing is False
        assert mark.content.content.src == frames[-1][0]

    def test_play_draw_leaves_playing_set_when_superseded(self):
        frames = [("data:image/png;base64,a", 1)]
        mark = branding.interactive_mark(MarkLook(_FAKE_B64, frames, frames), 40)
        mark.content.content.update = lambda: None
        fake_page = SimpleNamespace(run_task=lambda fn, *a: None)
        mark._generation = 1
        with patch.object(mark_gesture, "_mounted_page", return_value=fake_page):
            asyncio.run(mark._play_draw(0))
        assert mark._playing is True


# ---------- drawing_logo ----------


class TestDrawingLogo:
    def test_returns_logo_fallback_when_no_draw_frames(self):
        with patch.object(branding, "_frames", return_value=None):
            result = branding.drawing_logo(40)
        assert isinstance(result, ft.Image)

    def test_returns_container_with_frames(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            result = branding.drawing_logo(40)
        assert isinstance(result, ft.Container)


# ---------- animated_logo ----------


class TestAnimatedLogo:
    def test_returns_logo_fallback_when_no_frames(self):
        with patch.object(branding, "_frames", return_value=None):
            result = branding.animated_logo(40)
        assert isinstance(result, ft.Image)

    def test_returns_spinning_logo_with_frames(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            result = branding.animated_logo(40)
        assert type(result).__name__ == "_SpinningLogo"

    def test_did_mount_runs_without_page(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.animated_logo(40)
        logo.did_mount()

    def test_will_unmount_increments_generation(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.animated_logo(40)
        gen_before = logo._generation
        logo.will_unmount()
        assert logo._generation == gen_before + 1

    def test_loop_exits_when_generation_mismatches(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.animated_logo(40)
        asyncio.run(logo._loop(999))

    def test_loop_exits_on_img_update_runtime_error(self):
        frames = [("data:image/png;base64,abc", 1)]
        with patch.object(branding, "_frames", return_value=frames):
            logo = branding.animated_logo(40)
        asyncio.run(logo._loop(0))

    def test_did_mount_calls_run_task_when_page_mounted(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.animated_logo(40)
        run_calls = []
        fake_page = SimpleNamespace(run_task=lambda fn, *a: run_calls.append(fn))
        with patch.object(branding, "_mounted_page", return_value=fake_page):
            logo.did_mount()
        assert len(run_calls) == 1

    def test_loop_sets_img_src_and_sleeps_when_update_succeeds(self):
        frames = [("data:image/png;base64,abc", 1)]
        with patch.object(branding, "_frames", return_value=frames):
            logo = branding.animated_logo(40)
        logo.content.update = lambda: None
        logo._generation = 1

        async def run():
            task = asyncio.create_task(logo._loop(1))
            await asyncio.sleep(0.02)
            logo._generation = 2
            await task

        asyncio.run(run())
        assert logo.content.src == frames[0][0]


# ---------- pulsing_logo ----------


class TestPulsingLogo:
    def test_returns_logo_fallback_when_no_frames(self):
        with patch.object(branding, "_frames", return_value=None):
            result = branding.pulsing_logo(40)
        assert isinstance(result, ft.Image)

    def test_returns_pulsing_logo_with_frames(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            result = branding.pulsing_logo(40)
        assert type(result).__name__ == "_PulsingLogo"

    def test_did_mount_runs_without_page(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.pulsing_logo(40)
        logo.did_mount()

    def test_will_unmount_increments_generation(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.pulsing_logo(40)
        gen_before = logo._generation
        logo.will_unmount()
        assert logo._generation == gen_before + 1

    def test_loop_exits_when_generation_mismatches(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.pulsing_logo(40)
        asyncio.run(logo._loop(999))

    def test_loop_exits_on_img_update_runtime_error(self):
        frames = [("data:image/png;base64,abc", 1)]
        with patch.object(branding, "_frames", return_value=frames):
            logo = branding.pulsing_logo(40)
        asyncio.run(logo._loop(0))

    def test_did_mount_calls_run_task_when_page_mounted(self):
        with patch.object(branding, "_frames", return_value=_FAKE_FRAMES):
            logo = branding.pulsing_logo(40)
        run_calls = []
        fake_page = SimpleNamespace(run_task=lambda fn, *a: run_calls.append(fn))
        with patch.object(branding, "_mounted_page", return_value=fake_page):
            logo.did_mount()
        assert len(run_calls) == 1

    def test_loop_sets_img_src_and_sleeps_when_update_succeeds(self):
        frames = [("data:image/png;base64,abc", 1)]
        with patch.object(branding, "_frames", return_value=frames):
            logo = branding.pulsing_logo(40)
        logo.content.update = lambda: None
        logo._generation = 1

        async def run():
            task = asyncio.create_task(logo._loop(1))
            await asyncio.sleep(0.02)
            logo._generation = 2
            await task

        asyncio.run(run())
        assert logo.content.src == frames[0][0]


# ---------- primary_button ----------


class TestPrimaryButton:
    def test_returns_icon_button(self):
        btn = branding.primary_button(ft.Icons.LOGIN, "Log in")
        assert isinstance(btn, ft.IconButton)

    def test_default_width(self):
        btn = branding.primary_button(ft.Icons.LOGIN, "Log in")
        assert btn.width == 320

    def test_custom_width(self):
        btn = branding.primary_button(ft.Icons.LOGIN, "Log in", width=240)
        assert btn.width == 240

    def test_has_per_state_bgcolor(self):
        btn = branding.primary_button(ft.Icons.LOGIN, "Log in")
        assert isinstance(btn.style.bgcolor, dict)
        assert ft.ControlState.DISABLED in btn.style.bgcolor


# ---------- avatar ----------


class TestAvatar:
    def _user(self, **kwargs):
        return {"username": "alice", "avatar": None, "ring_color": None, **kwargs}

    def test_circle_avatar_when_no_src(self):
        result = branding.avatar(self._user(), 24)
        assert isinstance(result, ft.CircleAvatar)

    def test_ring_wraps_avatar_in_container(self):
        result = branding.avatar(self._user(ring_color="#ff0000"), 24)
        assert isinstance(result, ft.Container)
        assert result.border is not None

    def test_api_with_cached_src_returns_container_image(self):
        api = MagicMock()
        api.image_src.return_value = "http://example.com/img.jpg"
        with patch("image_disk_cache.cached_path", return_value="/local/img.jpg"), patch("image_disk_cache.warm"):
            result = branding.avatar(self._user(avatar="/images/abc"), 24, api)
        assert isinstance(result, ft.Container)

    def test_api_with_no_local_cache_calls_warm(self):
        api = MagicMock()
        api.image_src.return_value = "http://example.com/img.jpg"
        warm_calls = []
        with (
            patch("image_disk_cache.cached_path", return_value=None),
            patch("image_disk_cache.warm", side_effect=warm_calls.append),
        ):
            branding.avatar(self._user(avatar="/images/abc"), 24, api)
        assert len(warm_calls) == 1


# ---------- badge_icon / premium_icon / locked_premium_icon / reviewer ----------


class TestBadgeIcons:
    def test_verified_badge_returns_image_or_icon(self):
        result = branding.badge_icon({"badge": "verified"})
        assert result is not None

    def test_premium_badge_returns_image_or_icon(self):
        result = branding.badge_icon({"badge": "premium"})
        assert result is not None

    def test_no_badge_returns_none(self):
        assert branding.badge_icon({"badge": None}) is None

    def test_premium_icon_returns_image_or_icon(self):
        result = branding.premium_icon(20)
        assert result is not None

    def test_locked_premium_icon_returns_stack(self):
        result = branding.locked_premium_icon(24)
        assert isinstance(result, ft.Stack)

    def test_reviewer_badge_returns_none_when_not_reviewer(self):
        assert branding.reviewer_badge_icon({"is_reviewer": False}) is None

    def test_reviewer_badge_returns_icon_when_reviewer(self):
        result = branding.reviewer_badge_icon({"is_reviewer": True})
        assert result is not None

    def test_badge_icon_offset_is_set(self):
        result = branding.badge_icon({"badge": "verified"})
        assert result.offset is not None


# ---------- display_user ----------


class TestDisplayUser:
    def test_premium_user_passed_through_unchanged(self):
        user = {"is_premium": True, "ring_color": "#ff0000", "name_color": "#ff0000"}
        assert branding.display_user(user) is user

    def test_non_premium_user_has_flair_blanked(self):
        user = {"is_premium": False, "ring_color": "#ff0000", "name_color": "#ff0000", "background": "/bg.jpg"}
        result = branding.display_user(user)
        assert result["ring_color"] is None
        assert result["name_color"] is None
        assert result["background"] is None

    def test_public_payload_without_premium_flag_assumed_premium(self):
        user = {"ring_color": "#ff0000"}
        assert branding.display_user(user) is user


# ---------- tappable_avatar ----------


class TestTappableAvatar:
    def _user(self):
        return {"username": "alice", "avatar": None, "ring_color": None}

    def test_returns_gesture_detector(self):
        api = MagicMock()
        api.image_src.return_value = None
        result = branding.tappable_avatar(self._user(), 24, api, on_tap=lambda e: None)
        assert isinstance(result, ft.GestureDetector)

    def test_camera_badge_wraps_in_stack(self):
        api = MagicMock()
        api.image_src.return_value = None
        result = branding.tappable_avatar(self._user(), 24, api, on_tap=lambda e: None, camera_badge=True)
        assert isinstance(result, ft.GestureDetector)
        assert isinstance(result.content, ft.Stack)


# ---------- profile_header_stack ----------


class TestProfileHeaderStack:
    def _user_no_bg(self):
        return {"background": None}

    def _user_with_bg(self):
        return {"background": "/images/bg123"}

    def test_no_background_returns_plain_container(self):
        api = MagicMock()
        api.image_src.return_value = None
        result = branding.profile_header_stack(self._user_no_bg(), api, ft.Text("fg"))
        assert isinstance(result, ft.Container)
        assert result.content is not None

    def test_background_returns_rounded_container_with_stack(self):
        api = MagicMock()
        api.image_src.return_value = "http://example.com/bg.jpg"
        with patch("image_disk_cache.cached_path", return_value=None), patch("image_disk_cache.warm"):
            result = branding.profile_header_stack(self._user_with_bg(), api, ft.Text("fg"))
        assert isinstance(result, ft.Container)
        assert result.border_radius == 12
        assert isinstance(result.content, ft.Stack)

    def test_cached_bg_image_uses_local_path(self):
        api = MagicMock()
        api.image_src.return_value = "http://example.com/bg.jpg"
        with (
            patch("image_disk_cache.cached_path", return_value="/local/bg.jpg"),
            patch("image_disk_cache.warm") as warm,
        ):
            branding.profile_header_stack(self._user_with_bg(), api, ft.Text("fg"))
        warm.assert_not_called()

    def test_custom_padding_is_applied(self):
        api = MagicMock()
        api.image_src.return_value = None
        result = branding.profile_header_stack(self._user_no_bg(), api, ft.Text("fg"), padding=20)
        assert result.padding == 20


# ---------- needs_halo / _name_halo ----------


class TestNeedsHalo:
    def test_grey_color_returns_true(self):
        assert branding.needs_halo("#808080") is True

    def test_saturated_color_returns_false(self):
        assert branding.needs_halo("#ff0000") is False

    def test_invalid_hex_length_returns_false(self):
        assert branding.needs_halo("invalid") is False

    def test_pure_white_returns_true(self):
        assert branding.needs_halo("#ffffff") is True

    def test_pure_black_returns_true(self):
        assert branding.needs_halo("#000000") is True

    def test_a_named_material_accent_is_not_measured_and_does_not_crash(self):
        # Found while checking TODO 60: Midnight's accents are named Material colours ("red300", ...). Measuring one
        # read its name as hex and crashed the title screen with ValueError.
        for name in ("red300", "orange400", "bluegrey300", "amber400", "purple300", "green400", "teal300", "blue300"):
            assert branding.needs_halo(name) is False, name

    def test_a_six_letter_name_that_is_not_hex_is_not_measured(self):
        assert branding.needs_halo("orange") is False
        assert branding.needs_halo("#zzzzzz") is False

    def test_name_halo_returns_text_style(self):
        style = branding._name_halo()
        assert isinstance(style, ft.TextStyle)
        assert len(style.shadow) == 4


# ---------- username_controls ----------


class TestUsernameControls:
    def _user(self, **kwargs):
        return {"username": "alice", "badge": None, "is_reviewer": False, "name_color": None, **kwargs}

    def _page(self, mode=ft.ThemeMode.DARK):
        return SimpleNamespace(theme_mode=mode, platform_brightness=ft.Brightness.DARK)

    def _controls(self, user, **kwargs):
        return branding.username_controls(user, page=self._page(), **kwargs)

    def test_plain_user_has_only_text_control(self):
        controls = self._controls(self._user())
        assert len(controls) == 1
        assert isinstance(controls[0], ft.Text)

    def test_verified_badge_appended(self):
        controls = self._controls(self._user(badge="verified"))
        assert len(controls) == 2

    def test_premium_badge_appended(self):
        controls = self._controls(self._user(badge="premium"))
        assert len(controls) == 2

    def test_reviewer_badge_prepended_before_regular_badge(self):
        controls = self._controls(self._user(badge="premium", is_reviewer=True))
        assert len(controls) == 3

    def test_reviewer_only_adds_one_badge(self):
        controls = self._controls(self._user(is_reviewer=True))
        assert len(controls) == 2

    def test_tester_sailboat_stands_beside_the_other_badges(self):
        controls = self._controls(self._user(badge="premium", is_reviewer=True, is_tester=True), _=str)
        assert [c.tooltip for c in controls[1:]] == ["First crew", "Reviewer", "Premium"]

    def test_tester_sailboat_stays_without_premium(self):
        controls = self._controls(self._user(is_tester=True))
        assert len(controls) == 2

    def test_grey_name_color_triggers_halo_style(self):
        controls = self._controls(self._user(name_color="#808080"))
        text = controls[0]
        assert text.style is not None

    def test_saturated_name_color_no_halo(self):
        controls = self._controls(self._user(name_color="#ff0000"))
        text = controls[0]
        assert text.style is None

    def test_expand_sets_text_expand(self):
        controls = self._controls(self._user(), expand=True)
        assert controls[0].expand is True

    def test_name_color_is_made_readable_on_the_app_surface(self):
        controls = self._controls(self._user(name_color="#3F51B5"))
        assert controls[0].color.lower() != "#3f51b5"
        assert contrast_ratio(controls[0].color, app_backdrop(False)) >= 4.5

    def test_name_color_is_made_readable_on_the_light_surface_in_a_light_theme(self):
        page = self._page(ft.ThemeMode.LIGHT)
        controls = branding.username_controls(self._user(name_color="#ffffff"), page=page)
        assert contrast_ratio(controls[0].color, app_backdrop(True)) >= 4.5

    def test_a_profile_header_name_reads_on_the_scrim_backdrop(self):
        controls = branding.username_controls(self._user(name_color="#ffffff"), page=self._page(), on_image=True)
        assert contrast_ratio(controls[0].color, SCRIM_BACKDROP) >= 4.5

    def test_a_theme_switch_rereads_the_name_colour(self):
        page = self._page(ft.ThemeMode.DARK)
        controls = branding.username_controls(self._user(name_color="#ffffff"), page=page)
        dark_readable = controls[0].color
        page.theme_mode = ft.ThemeMode.LIGHT
        branding._refresh_followers(page)
        assert controls[0].color != dark_readable
        assert contrast_ratio(controls[0].color, app_backdrop(True)) >= 4.5


class TestColorsThatCouldVanish:
    @pytest.mark.parametrize("color", ["#0a0012", "#1a0000", "#fff5f5", "#f0f0ff"])
    def test_near_black_and_near_white_of_any_hue_need_the_halo(self, color):
        # saturation alone called them colors: full saturation, no contrast
        assert branding.needs_halo(color) is True

    @pytest.mark.parametrize("color", ["#d65d0e", "#0090ff", "#46a758", "#8b0000"])
    def test_a_readable_color_does_not(self, color):
        assert branding.needs_halo(color) is False

    @pytest.mark.parametrize("color", ["#ffffff", "#000000", "#808080"])
    def test_a_neutral_ring_is_outlined(self, color):
        ring = branding.avatar({"username": "x", "ring_color": color}, 20)
        assert "onsurface" in ring.shadow.color.lower()

    def test_a_colored_ring_is_not(self):
        assert branding.avatar({"username": "x", "ring_color": "#ff0000"}, 20).shadow is None


class TestFramesOfOneLook:
    @pytest.mark.parametrize(
        ("mode", "wanted"),
        [(ft.ThemeMode.LIGHT, "DRAW_LOGO_FRAMES_LIGHT"), (ft.ThemeMode.DARK, "DRAW_LOGO_FRAMES")],
    )
    def test_only_the_shown_look_is_loaded(self, mode, wanted):
        # the home button of every tab loaded both, a few MB each
        loaded = []
        with patch.object(branding, "_frames", side_effect=lambda name: loaded.append(name) or [("src", 1)]):
            assert branding.draw_frames_for(SimpleNamespace(theme_mode=mode)) == [("src", 1)]
        assert loaded == [wanted]

    def test_a_missing_light_set_falls_back_to_the_dark_one(self):
        page = SimpleNamespace(theme_mode=ft.ThemeMode.LIGHT)
        with patch.object(branding, "_frames", side_effect=lambda name: None if "LIGHT" in name else [("d", 1)]):
            assert branding.draw_frames_for(page) == [("d", 1)]


# ---------- a mark on a light/dark switch (item 41) ----------


def _mounted_on(page):
    return patch.object(mark_gesture, "_mounted_page", return_value=page)


class TestMarkLook:
    def test_each_look_gets_its_own_image_and_frames(self):
        dark, light = [("d", 1)], [("l", 1)]

        def fake_frames(name):
            return light if name.endswith("_LIGHT") else dark

        with (
            patch.object(branding, "_frames", side_effect=fake_frames),
            patch.object(branding, "LOGO_B64", "dark-img"),
            patch.object(branding, "LOGO_LIGHT_B64", "light-img"),
        ):
            assert branding.mark_look(Look.LIGHT) == ("light-img", light, light)
            assert branding.mark_look(Look.DARK) == ("dark-img", dark, dark)

    def test_a_light_look_without_its_own_frames_falls_back_to_the_dark_ones(self):
        def fake_frames(name):
            return None if name.endswith("_LIGHT") else [("d", 1)]

        with patch.object(branding, "_frames", side_effect=fake_frames):
            assert branding.mark_look(Look.LIGHT)[1] == [("d", 1)]

    def test_look_loaded_needs_both_sets_in_memory(self, monkeypatch):
        monkeypatch.delitem(branding.__dict__, "SPIN_LOGO_FRAMES_LIGHT", raising=False)
        assert not branding._look_loaded(Look.LIGHT)
        monkeypatch.setitem(branding.__dict__, "SPIN_LOGO_FRAMES_LIGHT", [])
        monkeypatch.setitem(branding.__dict__, "DRAW_LOGO_FRAMES_LIGHT", [])
        assert branding._look_loaded(Look.LIGHT)


class TestInteractiveMarkLookChanges:
    def _mark(self, look=Look.DARK):
        return branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES, look), 40)

    def test_did_mount_registers_the_mark_for_theme_sync(self):
        page = make_page(ft.ThemeMode.DARK)
        mark = self._mark()
        with _mounted_on(page):
            mark.did_mount()
        assert mark in branding._page_marks[page]

    def test_a_mark_mounted_in_the_other_look_is_refreshed_on_mount(self):
        page = make_page(ft.ThemeMode.LIGHT)
        mark = self._mark()
        with (
            _mounted_on(page),
            patch.object(mark, "set_look") as set_look,
            patch.object(mark_gesture, "_look_loaded", return_value=True),
            patch.object(mark_gesture, "mark_look", return_value=("b", "d", "s")),
        ):
            mark.did_mount()
        set_look.assert_called_once_with("b", "d", "s")
        assert mark._look is Look.LIGHT

    def test_a_registered_mark_gets_the_new_look_on_a_switch(self):
        page = make_page(ft.ThemeMode.LIGHT)
        mark = self._mark()
        branding._page_marks.setdefault(page, weakref.WeakSet()).add(mark)
        with (
            patch.object(mark, "set_look") as set_look,
            patch.object(mark_gesture, "_look_loaded", return_value=True),
            patch.object(mark_gesture, "mark_look", return_value=("b", "d", "s")),
        ):
            branding.sync_logo_theme(page)
        set_look.assert_called_once_with("b", "d", "s")
        assert mark._look is Look.LIGHT

    def test_a_mark_already_showing_the_look_is_left_alone(self):
        page = make_page(ft.ThemeMode.DARK)
        mark = self._mark()
        branding._page_marks.setdefault(page, weakref.WeakSet()).add(mark)
        with patch.object(mark, "set_look") as set_look:
            branding.sync_logo_theme(page)
        set_look.assert_not_called()

    def test_an_unloaded_look_is_read_on_a_worker_thread_not_the_ui_loop(self):
        page = make_page(ft.ThemeMode.LIGHT)
        page.run_thread = MagicMock()
        mark = self._mark()
        with (
            _mounted_on(page),
            patch.object(mark_gesture, "_look_loaded", return_value=False),
            patch.object(mark_gesture, "mark_look") as mark_look,
        ):
            mark.look_changed(Look.LIGHT)
        page.run_thread.assert_called_once_with(mark._load_look, Look.LIGHT, page)
        mark_look.assert_not_called()

    def test_a_loaded_look_that_the_page_no_longer_shows_is_not_applied(self):
        page = make_page(ft.ThemeMode.DARK)
        mark = self._mark()
        with (
            patch.object(mark, "set_look") as set_look,
            patch.object(mark_gesture, "mark_look", return_value=("b", "d", "s")),
        ):
            mark._load_look(Look.LIGHT, page)
        set_look.assert_not_called()
        assert mark._look is Look.DARK

    def test_a_loaded_look_the_page_shows_is_applied(self):
        page = make_page(ft.ThemeMode.LIGHT)
        mark = self._mark()
        with (
            patch.object(mark, "set_look") as set_look,
            patch.object(mark_gesture, "mark_look", return_value=("b", "d", "s")),
        ):
            mark._load_look(Look.LIGHT, page)
        set_look.assert_called_once_with("b", "d", "s")
        assert mark._look is Look.LIGHT

    def test_set_look_ends_a_reveal_in_progress_and_swaps_the_image(self):
        mark = self._mark()
        generation = mark._generation
        mark._playing = True
        mark.set_look("new", [("n", 1)], [("m", 1)])
        assert mark._generation == generation + 1
        assert mark._playing is False
        assert mark._draw_frames == [("n", 1)]
        assert mark._spin_frames == [("m", 1)]
        assert mark.content.content.src == "new"

    def test_set_look_updates_the_picture_when_mounted(self):
        mark = self._mark()
        with _mounted_on(make_page()), patch.object(mark.content.content, "update") as update:
            mark.set_look("x", [], [])
        update.assert_called_once()

    def test_set_look_survives_a_session_torn_down_mid_update(self):
        mark = self._mark()
        with (
            _mounted_on(make_page()),
            patch.object(mark.content.content, "update", side_effect=RuntimeError("torn down")),
        ):
            mark.set_look("x", [], [])
        assert mark.content.content.src == "x"

    def test_a_tap_after_a_switch_starts_the_new_reveal(self):
        mark = self._mark()
        mark.set_look("x", [("n", 1), ("o", 1)], None)
        started = []
        fake_page = SimpleNamespace(run_task=lambda fn, *args: started.append((fn, args)))
        with _mounted_on(fake_page):
            mark._start_draw()
        assert started == [(mark._play_draw, (mark._generation,))]


class TestDrawingLogoLook:
    def test_drawing_logo_in_light_uses_the_light_frames(self):
        page = make_page(ft.ThemeMode.LIGHT)

        def fake_frames(name):
            return [("light-frame", 1)] if name.endswith("_LIGHT") else [("dark-frame", 1)]

        with (
            patch.object(branding, "_frames", side_effect=fake_frames),
            patch.object(branding, "LOGO_LIGHT_B64", "light-img"),
            patch.object(branding, "LOGO_B64", "dark-img"),
        ):
            container = branding.drawing_logo(40, page=page)
        mark = container.content
        assert mark._look is Look.LIGHT
        assert mark.content.content.src == "light-img"
        assert mark._draw_frames == [("light-frame", 1)]


class TestFixedLookMark:
    """A mark built with no look (the About previews' "always light" and "always dark") keeps its own drawing: a mount
    or a theme switch must never swap it for the page's look."""

    def _fixed_mark(self):
        return branding.interactive_mark(MarkLook(_FAKE_B64, _FAKE_FRAMES, _FAKE_FRAMES), 40)

    def test_a_fixed_look_mark_keeps_its_drawing_after_mount(self):
        page = make_page(ft.ThemeMode.LIGHT)
        mark = self._fixed_mark()
        with (
            _mounted_on(page),
            patch.object(mark, "set_look") as set_look,
            patch.object(mark_gesture, "_look_loaded", return_value=True),
            patch.object(mark_gesture, "mark_look", return_value=("other", "d", "s")),
        ):
            mark.did_mount()
        set_look.assert_not_called()
        assert mark._look is None
        assert mark.content.content.src == _FAKE_B64
        assert mark._draw_frames == _FAKE_FRAMES

    def test_a_fixed_look_mark_keeps_its_drawing_after_a_theme_switch(self):
        page = make_page(ft.ThemeMode.DARK)
        mark = self._fixed_mark()
        with _mounted_on(page):
            mark.did_mount()
        page.theme_mode = ft.ThemeMode.LIGHT
        with (
            patch.object(mark, "set_look") as set_look,
            patch.object(mark_gesture, "_look_loaded", return_value=True),
            patch.object(mark_gesture, "mark_look", return_value=("other", "d", "s")),
        ):
            branding.sync_logo_theme(page)
            mark.look_changed(Look.DARK)
        set_look.assert_not_called()
        assert mark.content.content.src == _FAKE_B64
        assert mark not in branding._page_marks.get(page, ())

    def test_a_fixed_look_mark_is_not_registered_for_theme_sync(self):
        page = make_page(ft.ThemeMode.LIGHT)
        mark = self._fixed_mark()
        with _mounted_on(page):
            mark.did_mount()
        assert mark not in branding._page_marks.get(page, ())
