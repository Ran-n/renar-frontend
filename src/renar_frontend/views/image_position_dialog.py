#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 00:00:00.000000
Revised: 2026/12/08 12:58:00.947412

Position picker: lets the user drag an oversized image within a fixed-aspect
frame before it's uploaded, so they choose what part survives the server's
center-crop-and-thumbnail step (avatar is square, background is an 8:3
banner — see AVATAR_SIZE/BACKGROUND_MAX in the backend's auth router).

The frontend doesn't crop pixels itself, nor decode them unless the photo is
stored turned (see image_meta.py) — it only works out, from the source image's pixel dimensions and how
far the user panned it around inside the frame, which fractional (0..1)
region of the original image is visible. That fraction is uploaded alongside
the bytes and the backend crops it with Pillow, which it
already depends on for thumbnailing.
"""

import base64
from collections.abc import Callable
from functools import partial

import flet as ft

from image_meta import image_size, jpeg_orientation, upright
from views.ui import close_dialog

FRAME_WIDTH = 280


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


# Size reason: over the limits until BACKLOG B62 splits it.
def _compute_display(
    img_w: int,
    img_h: int,
    frame_w: float,
    frame_h: float,
) -> tuple[float, float, float, float, float]:
    """Return ``(scale, disp_w, disp_h, max_off_x, max_off_y)``.

    ``scale`` is the minimum zoom needed to cover the frame on both axes.
    ``max_off_x / max_off_y`` are how far the panned image can travel before
    one edge would leave the frame empty — used both for the initial centered
    offset and the pan-clamp limits.
    """
    scale = max(frame_w / img_w, frame_h / img_h)
    disp_w = img_w * scale
    disp_h = img_h * scale
    max_off_x = max(disp_w - frame_w, 0.0)
    max_off_y = max(disp_h - frame_h, 0.0)
    return scale, disp_w, disp_h, max_off_x, max_off_y


# Size reason: over the limits until BACKLOG B62 splits it.
def _compute_crop(
    ox: float,
    oy: float,
    scale: float,
    img_w: int,
    img_h: int,
    frame_w: float,
    frame_h: float,
) -> dict:
    """Return fractional crop rect ``{"x", "y", "w", "h"}`` from the current pan offset.

    All values are in the [0, 1] range relative to the original image
    dimensions; the backend passes them directly to Pillow's crop call after
    multiplying by pixel dimensions.
    """
    return {
        "x": _clamp(-ox / scale / img_w, 0.0, 1.0),
        "y": _clamp(-oy / scale / img_h, 0.0, 1.0),
        "w": _clamp((frame_w / scale) / img_w, 0.0001, 1.0),
        "h": _clamp((frame_h / scale) / img_h, 0.0001, 1.0),
    }


# Size reason: over the limits until BACKLOG B62 splits it.
def open_position_dialog(
    page: ft.Page,
    raw: bytes,
    aspect: float,
    on_confirm: Callable[[bytes, dict], None],
    _,
    circular: bool = False,
    avatar_overlay: bool = False,
) -> None:
    """Show the pan dialog for `raw` image bytes, framed at `aspect` (w/h).

    Calls `on_confirm(raw, crop)` with the raw bytes (a photo stored turned is
    turned upright first, see image_meta.py) and a {"x", "y", "w", "h"}
    fractional crop box once the user saves. Skips the
    dialog entirely (calling on_confirm with crop=None) when the image's
    dimensions can't be read, or when it already fills the frame with
    nothing to pan.

    Pass `circular=True` for the avatar, whose final render clips to a
    circle (see branding.avatar): the pannable frame stays square (so the
    corners you're dragging through remain visible), but a dimmed mask with
    a bright circular cutout is drawn over it — the standard profile-photo
    cropper look — so it's clear only what's inside the circle survives.

    Pass `avatar_overlay=True` for the profile background: it's shown behind
    a centered avatar (see branding.profile_header_stack), so a translucent
    circle marker is drawn at the frame's center to show where the avatar
    will sit, letting the user pan busy detail out from behind it.
    """
    show = partial(
        _open_dialog,
        page,
        aspect=aspect,
        on_confirm=on_confirm,
        _=_,
        circular=circular,
        avatar_overlay=avatar_overlay,
    )
    if jpeg_orientation(raw) == 1:
        show(raw=raw)
    else:
        # turning it decodes the whole photo: not on the UI loop
        page.run_thread(lambda: show(raw=upright(raw)))


# Size reason: over the limits until BACKLOG B62 splits it.
def _open_dialog(  # noqa: PLR0914, PLR0915 until BACKLOG B62 splits it
    page: ft.Page,
    *,
    raw: bytes,
    aspect: float,
    on_confirm: Callable[[bytes, dict], None],
    _,
    circular: bool,
    avatar_overlay: bool,
) -> None:
    size = image_size(raw)
    if size is None:
        on_confirm(raw, None)
        return
    img_w, img_h = size
    if img_w <= 0 or img_h <= 0:
        on_confirm(raw, None)
        return

    frame_w = float(FRAME_WIDTH)
    frame_h = frame_w / aspect

    scale, disp_w, disp_h, max_off_x, max_off_y = _compute_display(img_w, img_h, frame_w, frame_h)

    if max_off_x < 1 and max_off_y < 1:
        # Aspect already matches the frame almost exactly — nothing to pan.
        on_confirm(raw, None)
        return

    state = {"ox": -max_off_x / 2, "oy": -max_off_y / 2}
    b64 = base64.b64encode(raw).decode()

    photo = ft.Image(src=b64, width=disp_w, height=disp_h, fit=ft.BoxFit.FILL, gapless_playback=True)
    photo_box = ft.Container(content=photo, left=state["ox"], top=state["oy"])

    def on_pan_update(e: ft.DragUpdateEvent):
        delta = e.local_delta
        if delta is None:
            return
        state["ox"] = _clamp(state["ox"] + delta.x, -max_off_x, 0.0)
        state["oy"] = _clamp(state["oy"] + delta.y, -max_off_y, 0.0)
        photo_box.left = state["ox"]
        photo_box.top = state["oy"]
        photo_box.update()

    stack_children = [photo_box]
    if circular:
        diameter = min(frame_w, frame_h)
        stack_children.append(
            ft.Container(
                width=diameter,
                height=diameter,
                left=(frame_w - diameter) / 2,
                top=(frame_h - diameter) / 2,
                border_radius=diameter / 2,
                border=ft.Border.all(2, ft.Colors.WHITE),
                # A huge spread with no blur paints solid color everywhere
                # outside this (circular) shape, clipped to the frame by its
                # ANTI_ALIAS parent below — the standard "spotlight" cutout
                # look, without needing a canvas/path with a hole punched in it.
                shadow=[ft.BoxShadow(spread_radius=9999, color=ft.Colors.with_opacity(0.55, ft.Colors.BLACK))],
            )
        )
    elif avatar_overlay:
        diameter = min(frame_w, frame_h) * 0.4
        stack_children.append(
            ft.Container(
                width=diameter,
                height=diameter,
                left=(frame_w - diameter) / 2,
                top=(frame_h - diameter) / 2,
                border_radius=diameter / 2,
                bgcolor=ft.Colors.with_opacity(0.35, ft.Colors.BLACK),
                border=ft.Border.all(2, ft.Colors.WHITE_70),
                content=ft.Icon(ft.Icons.PERSON, color=ft.Colors.WHITE_70, size=diameter * 0.55),
                alignment=ft.Alignment.CENTER,
            )
        )

    frame = ft.Container(
        content=ft.GestureDetector(
            content=ft.Stack(stack_children, width=frame_w, height=frame_h),
            on_pan_update=on_pan_update,
            drag_interval=16,
        ),
        width=frame_w,
        height=frame_h,
        border_radius=8,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
    )

    def save(e):
        crop = _compute_crop(state["ox"], state["oy"], scale, img_w, img_h, frame_w, frame_h)
        close_dialog(page, dialog)
        on_confirm(raw, crop)

    def cancel(e):
        close_dialog(page, dialog)

    dialog = ft.AlertDialog(
        title=ft.Text(_("Position your photo")),
        content=ft.Column(
            [
                ft.Text(
                    _("Your profile photo sits in the circle — drag to choose what shows behind it")
                    if avatar_overlay
                    else _("Drag to choose what part is visible"),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                frame,
            ],
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        actions=[
            ft.IconButton(ft.Icons.CLOSE, tooltip=_("Cancel"), on_click=cancel),
            ft.IconButton(ft.Icons.CHECK, tooltip=_("Save"), on_click=save),
        ],
    )
    page.show_dialog(dialog)
