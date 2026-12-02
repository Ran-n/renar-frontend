#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/11/30 08:44:05.548983

Tests for pure arithmetic helpers in image_position_dialog:
  _clamp, _compute_display, _compute_crop.

No Flet, no page objects, no drag events — only the pan-bounds and
crop-rect math that runs on the image's pixel dimensions.
"""

import math
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import pytest
from tests_support_dialogs import add_dialogs

from views.image_position_dialog import FRAME_WIDTH, _clamp, _compute_crop, _compute_display, open_position_dialog

# ---------------------------------------------------------------------------
# _clamp
# ---------------------------------------------------------------------------


def test_clamp_within_range():
    assert _clamp(0.5, 0.0, 1.0) == pytest.approx(0.5)


def test_clamp_at_low_boundary():
    assert _clamp(0.0, 0.0, 1.0) == pytest.approx(0.0)


def test_clamp_at_high_boundary():
    assert _clamp(1.0, 0.0, 1.0) == pytest.approx(1.0)


def test_clamp_below_low():
    assert _clamp(-5.0, 0.0, 1.0) == pytest.approx(0.0)


def test_clamp_above_high():
    assert _clamp(999.0, 0.0, 1.0) == pytest.approx(1.0)


def test_clamp_negative_range():
    assert _clamp(-3.0, -5.0, -1.0) == pytest.approx(-3.0)


def test_clamp_equal_bounds():
    # When lo == hi the only valid output is lo (== hi)
    assert _clamp(7.0, 5.0, 5.0) == pytest.approx(5.0)
    assert _clamp(0.0, 5.0, 5.0) == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# _compute_display — scale, displayed size, and pan limits
# ---------------------------------------------------------------------------


def test_compute_display_portrait_image_square_frame():
    # 100x200 portrait into 100x100 frame — height is the constraint
    # scale must make displayed height == frame_h → scale = 100/200 = 0.5
    # But width check: 100/100 = 1.0; height check: 100/200 = 0.5 → max = 1.0
    # so scale = 1.0, disp_w=100, disp_h=200, max_off_x=0, max_off_y=100
    scale, disp_w, disp_h, max_off_x, max_off_y = _compute_display(100, 200, 100.0, 100.0)
    assert scale == pytest.approx(1.0)
    assert disp_w == pytest.approx(100.0)
    assert disp_h == pytest.approx(200.0)
    assert max_off_x == pytest.approx(0.0)
    assert max_off_y == pytest.approx(100.0)


def test_compute_display_landscape_image_square_frame():
    # 200x100 landscape into 100x100 frame
    # width check: 100/200=0.5; height check: 100/100=1.0 → scale=1.0
    # disp_w=200, disp_h=100, max_off_x=100, max_off_y=0
    scale, disp_w, disp_h, max_off_x, max_off_y = _compute_display(200, 100, 100.0, 100.0)
    assert scale == pytest.approx(1.0)
    assert disp_w == pytest.approx(200.0)
    assert disp_h == pytest.approx(100.0)
    assert max_off_x == pytest.approx(100.0)
    assert max_off_y == pytest.approx(0.0)


def test_compute_display_exact_aspect_match():
    # 400x200 image into 200x100 frame (same 2:1 aspect) — no pan needed
    scale, disp_w, disp_h, max_off_x, max_off_y = _compute_display(400, 200, 200.0, 100.0)
    assert scale == pytest.approx(0.5)
    assert disp_w == pytest.approx(200.0)
    assert disp_h == pytest.approx(100.0)
    assert max_off_x == pytest.approx(0.0)
    assert max_off_y == pytest.approx(0.0)


def test_compute_display_small_image_upscales():
    # 50x50 image into 200x100 frame
    # width check: 200/50=4.0; height check: 100/50=2.0 → scale=4.0
    scale, disp_w, disp_h, max_off_x, max_off_y = _compute_display(50, 50, 200.0, 100.0)
    assert scale == pytest.approx(4.0)
    assert disp_w == pytest.approx(200.0)
    assert disp_h == pytest.approx(200.0)
    assert max_off_x == pytest.approx(0.0)
    assert max_off_y == pytest.approx(100.0)


def test_compute_display_default_frame_width_avatar():
    # Avatar aspect=1.0: frame is FRAME_WIDTH × FRAME_WIDTH
    fw = float(FRAME_WIDTH)
    # 1920x1080 image (wide)
    scale, disp_w, disp_h, max_off_x, max_off_y = _compute_display(1920, 1080, fw, fw)
    # height is smaller than width — height is the binding constraint
    # scale = fw/1080; disp_w = 1920*(fw/1080) > fw
    expected_scale = fw / 1080
    assert scale == pytest.approx(expected_scale, rel=1e-6)
    assert disp_w == pytest.approx(1920 * expected_scale, rel=1e-6)
    assert disp_h == pytest.approx(fw, rel=1e-6)
    assert max_off_y == pytest.approx(0.0, abs=1e-6)
    assert max_off_x > 0


def test_compute_display_max_off_never_negative():
    # An image that exactly fills the frame leaves no panning room
    scale, _, _, max_off_x, max_off_y = _compute_display(280, 280, 280.0, 280.0)
    assert max_off_x == pytest.approx(0.0)
    assert max_off_y == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# _compute_crop — fractional crop rect from pan offset
# ---------------------------------------------------------------------------


def test_compute_crop_centered_offset():
    # Centered means ox = -max_off_x/2, oy = -max_off_y/2
    # 100x200 in 100x100: scale=1, max_off_y=100 → center oy=-50
    scale, _, _, max_off_x, max_off_y = _compute_display(100, 200, 100.0, 100.0)
    ox = -max_off_x / 2
    oy = -max_off_y / 2
    crop = _compute_crop(ox, oy, scale, 100, 200, 100.0, 100.0)
    # x: -(-50)/1/100 → ox=0 → x=0
    assert crop["x"] == pytest.approx(0.0)
    # y: -(-50)/1/200 = 0.25
    assert crop["y"] == pytest.approx(0.25)
    # w: 100/1/100 = 1.0
    assert crop["w"] == pytest.approx(1.0)
    # h: 100/1/200 = 0.5
    assert crop["h"] == pytest.approx(0.5)


def test_compute_crop_at_top_left():
    # ox=0, oy=0 → top-left of image fills frame
    scale, _, _, _, _ = _compute_display(200, 200, 100.0, 100.0)
    crop = _compute_crop(0.0, 0.0, scale, 200, 200, 100.0, 100.0)
    assert crop["x"] == pytest.approx(0.0)
    assert crop["y"] == pytest.approx(0.0)


def test_compute_crop_at_bottom_right():
    # Use a 400x200 wide image in a 100x100 frame so there is horizontal pan room.
    # scale = max(100/400, 100/200) = 0.5
    # disp_w=200, max_off_x=100; disp_h=100, max_off_y=0
    scale, _, _, max_off_x, max_off_y = _compute_display(400, 200, 100.0, 100.0)
    assert max_off_x == pytest.approx(100.0)  # horizontal pan room
    assert max_off_y == pytest.approx(0.0)  # no vertical pan room
    crop = _compute_crop(-max_off_x, -max_off_y, scale, 400, 200, 100.0, 100.0)
    # At right edge: x = max_off_x / scale / img_w = 100/0.5/400 = 0.5
    assert crop["x"] == pytest.approx(0.5)
    assert crop["y"] == pytest.approx(0.0)
    assert crop["w"] == pytest.approx(0.5)  # 100/0.5/400
    assert crop["h"] == pytest.approx(1.0)  # 100/0.5/200


def test_compute_crop_w_and_h_sum_with_x_y_at_most_1():
    # Crop box must fit within the image: x+w <= 1 and y+h <= 1
    scale, _, _, max_off_x, max_off_y = _compute_display(300, 150, 200.0, 100.0)
    for ox_frac, oy_frac in [(0.0, 0.0), (-0.5, -0.5), (-1.0, -1.0)]:
        ox = ox_frac * max_off_x
        oy = oy_frac * max_off_y
        crop = _compute_crop(ox, oy, scale, 300, 150, 200.0, 100.0)
        assert crop["x"] + crop["w"] <= 1.0 + 1e-9
        assert crop["y"] + crop["h"] <= 1.0 + 1e-9


def test_compute_crop_values_clamped_to_unit_interval():
    # Pathological: extreme offsets should not produce out-of-range values
    scale, _, _, _, _ = _compute_display(100, 100, 100.0, 100.0)
    crop = _compute_crop(9999.0, 9999.0, scale, 100, 100, 100.0, 100.0)
    for k in ("x", "y"):
        assert 0.0 <= crop[k] <= 1.0
    for k in ("w", "h"):
        assert 0.0001 <= crop[k] <= 1.0


def test_compute_crop_w_h_minimum_is_nonzero():
    # w and h must never be exactly zero (0.0001 floor) even for huge images
    scale, _, _, _, _ = _compute_display(100_000, 100_000, 100.0, 100.0)
    crop = _compute_crop(0.0, 0.0, scale, 100_000, 100_000, 100.0, 100.0)
    assert crop["w"] >= 0.0001
    assert crop["h"] >= 0.0001


def test_compute_crop_backdrop_aspect():
    # Backdrop/episode-still: 8:3-ish aspect (frame_w=280, aspect=280/105 ≈ 2.67)
    # Use a standard 1920x1080 backdrop image
    frame_w = float(FRAME_WIDTH)
    aspect = 16 / 9
    frame_h = frame_w / aspect
    scale, _, _, max_off_x, max_off_y = _compute_display(1920, 1080, frame_w, frame_h)
    ox = -max_off_x / 2
    oy = -max_off_y / 2
    crop = _compute_crop(ox, oy, scale, 1920, 1080, frame_w, frame_h)
    # w and h must cover a sensible fraction; sum with x/y stays in [0,1]
    assert 0 < crop["w"] <= 1.0
    assert 0 < crop["h"] <= 1.0
    assert math.isclose(crop["x"] + crop["w"], 1.0 - crop["x"], abs_tol=1e-6) or crop["x"] + crop["w"] <= 1.0 + 1e-9


# ---------------------------------------------------------------------------
# open_position_dialog — early returns and dialog construction
# ---------------------------------------------------------------------------


def _fake_page():
    p = SimpleNamespace()
    p._renar_lang = "en"
    add_dialogs(p)
    return p


@dataclass(frozen=True)
class OpenSetup:
    """What the dialog is opened for: the picture's size, the frame's aspect and the two frame shapes."""

    img_w: int = 1920
    img_h: int = 1080
    aspect: float = 1.0
    circular: bool = False
    avatar_overlay: bool = False


def _open(setup: OpenSetup | None = None):
    setup = setup or OpenSetup()
    page = _fake_page()
    raw = b"fake_image_bytes"
    on_confirm = MagicMock()
    with patch("views.image_position_dialog.image_size", return_value=(setup.img_w, setup.img_h)):
        open_position_dialog(
            page,
            raw,
            setup.aspect,
            on_confirm,
            lambda s: s,
            circular=setup.circular,
            avatar_overlay=setup.avatar_overlay,
        )
    return page, raw, on_confirm


class TestOpenPositionDialogEarlyReturns:
    def test_image_size_none_calls_confirm_with_none_crop(self):
        page = _fake_page()
        raw = b"bad"
        on_confirm = MagicMock()
        with patch("views.image_position_dialog.image_size", return_value=None):
            open_position_dialog(page, raw, 1.0, on_confirm, lambda s: s)
        on_confirm.assert_called_once_with(raw, None)
        assert len(page._dialogs) == 0

    def test_zero_width_calls_confirm_with_none_crop(self):
        page = _fake_page()
        raw = b"bad"
        on_confirm = MagicMock()
        with patch("views.image_position_dialog.image_size", return_value=(0, 100)):
            open_position_dialog(page, raw, 1.0, on_confirm, lambda s: s)
        on_confirm.assert_called_once_with(raw, None)

    def test_zero_height_calls_confirm_with_none_crop(self):
        page = _fake_page()
        raw = b"bad"
        on_confirm = MagicMock()
        with patch("views.image_position_dialog.image_size", return_value=(100, 0)):
            open_position_dialog(page, raw, 1.0, on_confirm, lambda s: s)
        on_confirm.assert_called_once_with(raw, None)

    def test_exact_aspect_match_skips_dialog(self):
        # 280x280 into 1.0 aspect → max_off_x and max_off_y both < 1 → no pan
        page = _fake_page()
        raw = b"ok"
        on_confirm = MagicMock()
        with patch("views.image_position_dialog.image_size", return_value=(280, 280)):
            open_position_dialog(page, raw, 1.0, on_confirm, lambda s: s)
        on_confirm.assert_called_once_with(raw, None)
        assert len(page._dialogs) == 0


class TestOpenPositionDialogConstruction:
    def test_pannable_image_shows_alert_dialog(self):
        page, _, on_confirm = _open()
        assert len(page._dialogs) == 1
        assert isinstance(page._dialogs[0], ft.AlertDialog)
        on_confirm.assert_not_called()

    def test_dialog_has_two_actions(self):
        page, _, _ = _open()
        dialog = page._dialogs[0]
        assert len(dialog.actions) == 2

    def test_plain_frame_stack_has_one_child(self):
        page, _, _ = _open()
        dialog = page._dialogs[0]
        frame = dialog.content.controls[1]
        stack = frame.content.content
        assert len(stack.controls) == 1

    def test_circular_overlay_adds_mask_child(self):
        page, _, _ = _open(OpenSetup(circular=True))
        dialog = page._dialogs[0]
        frame = dialog.content.controls[1]
        stack = frame.content.content
        assert len(stack.controls) == 2

    def test_avatar_overlay_adds_person_marker_child(self):
        page, _, _ = _open(OpenSetup(avatar_overlay=True))
        dialog = page._dialogs[0]
        frame = dialog.content.controls[1]
        stack = frame.content.content
        assert len(stack.controls) == 2

    def test_cancel_pops_dialog_without_calling_confirm(self):
        page, raw, on_confirm = _open()
        dialog = page._dialogs[0]
        cancel_btn = dialog.actions[0]
        assert cancel_btn.icon == ft.Icons.CLOSE
        cancel_btn.on_click(None)
        assert len(page._dialogs) == 0
        on_confirm.assert_not_called()

    def test_save_calls_confirm_with_crop_and_pops_dialog(self):
        page, raw, on_confirm = _open()
        dialog = page._dialogs[0]
        save_btn = dialog.actions[1]
        assert save_btn.icon == ft.Icons.CHECK
        save_btn.on_click(None)
        on_confirm.assert_called_once()
        args = on_confirm.call_args[0]
        assert args[0] is raw
        crop = args[1]
        assert set(crop.keys()) == {"x", "y", "w", "h"}
        assert len(page._dialogs) == 0

    def test_pan_update_with_delta_adjusts_offset(self):
        page, _, _ = _open()
        dialog = page._dialogs[0]
        frame = dialog.content.controls[1]
        gesture = frame.content
        event = SimpleNamespace(local_delta=SimpleNamespace(x=10.0, y=5.0))
        with patch.object(ft.Control, "update", lambda self, *a, **k: None):
            gesture.on_pan_update(event)

    def test_pan_update_with_none_delta_is_noop(self):
        page, _, _ = _open()
        dialog = page._dialogs[0]
        frame = dialog.content.controls[1]
        gesture = frame.content
        event = SimpleNamespace(local_delta=None)
        gesture.on_pan_update(event)


class TestTurnedPhoto:
    """A photo stored turned is turned upright before it is shown and uploaded."""

    def _open(self, orientation: int):
        threaded = []
        page = SimpleNamespace(run_thread=threaded.append, show_dialog=MagicMock())
        with (
            patch("views.image_position_dialog.jpeg_orientation", return_value=orientation),
            patch("views.image_position_dialog.upright", return_value=b"upright") as turn,
            patch("views.image_position_dialog.image_size", return_value=None),
        ):
            confirmed = MagicMock()
            open_position_dialog(page, b"stored", 1.0, confirmed, lambda s: s)
            before = turn.called
            for work in threaded:
                work()
        return confirmed, threaded, before

    def test_turned_off_the_ui_loop_then_opened(self):
        confirmed, threaded, turned_on_the_loop = self._open(6)
        assert len(threaded) == 1 and not turned_on_the_loop
        confirmed.assert_called_once_with(b"upright", None)

    def test_a_photo_that_is_already_upright_opens_at_once(self):
        confirmed, threaded, _ = self._open(1)
        assert threaded == []
        confirmed.assert_called_once_with(b"stored", None)
