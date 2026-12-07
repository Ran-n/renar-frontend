#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 10:00:00.000000
Revised: 2026/12/07 16:22:47.479171

Share cards: translucent marks blend into the card instead of replacing its
pixels (Pillow writes an RGBA fill onto an RGBA canvas as-is), the RENAR footer
mark has one height formula, and a handed-off card stays on disk for the receiving
app to read, until the age-based sweep removes it.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from PIL import Image, ImageDraw

import share
import share_canvas
import share_footer
import share_text


def _white(size=(4, 4)) -> Image.Image:
    return Image.new("RGBA", size, (255, 255, 255, 255))


def test_a_translucent_fill_blends_with_what_is_under_it():
    canvas = _white()
    share_canvas._on_layer(canvas, (0, 0, 4, 4), lambda draw: draw.rectangle([0, 0, 3, 3], fill=(0, 0, 0, 100)))
    # black at 100/255 over white: 255 * (1 - 100/255) = 155
    assert canvas.getpixel((1, 1)) == (155, 155, 155, 255)


def test_a_translucent_fill_drawn_directly_would_not_blend():
    # the behaviour the layer exists to avoid, pinned so a Pillow change shows up
    canvas = _white()
    from PIL import ImageDraw

    ImageDraw.Draw(canvas).rectangle([0, 0, 3, 3], fill=(0, 0, 0, 100))
    assert canvas.getpixel((1, 1)) == (0, 0, 0, 100)


def test_a_halo_drawn_through_the_layer_leaves_opaque_glyph_pixels_opaque():
    canvas = _white((120, 60))
    share_text._draw_tracked_halo(
        canvas, (4, 30), "AB", look=share_text.TextLook(share_text._font("extrabold", 30), (0, 0, 0))
    )
    painted = canvas.getpixel((15, 30))
    assert painted[3] == 255  # the canvas stays opaque
    assert painted[:3] != (255, 255, 255)  # something was drawn over the white


def test_the_branding_mark_height_is_one_formula():
    for scale in (0.5, 0.55, 1.0, 1.7):
        expected = round(round(88 * scale) + round(12 * scale) + round(30 * scale))
        assert share_footer._branding_box_h(scale) == expected
    assert share_footer._branding_box_h(1.0) == 130


def test_a_handed_off_card_stays_for_the_receiving_app(tmp_path):
    card = tmp_path / "card.png"
    card.write_bytes(b"png")
    page = MagicMock(_renar_lang="en")
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    share_sheet = MagicMock()
    share_sheet.return_value.share_files = AsyncMock(return_value=None)
    with patch.object(share.ft, "Share", share_sheet):
        share._do_share(page, card, "Renar")
    assert card.read_bytes() == b"png"


def test_a_card_stays_even_when_nothing_could_take_it(tmp_path):
    card = tmp_path / "card.png"
    card.write_bytes(b"png")
    page = MagicMock(_renar_lang="en")
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    failing_share = MagicMock()
    failing_share.return_value.share_files = AsyncMock(side_effect=RuntimeError("no sheet"))
    failing_clipboard = MagicMock()
    failing_clipboard.return_value.set_image = AsyncMock(side_effect=RuntimeError("no clipboard"))
    with patch.object(share.ft, "Share", failing_share), patch.object(share.ft, "Clipboard", failing_clipboard):
        share._do_share(page, card, "Renar")
    assert card.read_bytes() == b"png"


def _backdrop(size=(240, 130)) -> Image.Image:
    """Uneven content under the marks, so a blend that goes wrong shows in the pixels."""
    canvas = Image.new("RGBA", size, (30, 60, 90, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([size[0] // 2, 0, size[0], size[1] // 2], fill=(200, 120, 40, 255))
    draw.ellipse([10, 60, 90, 120], fill=(20, 200, 160, 255))
    return canvas


def _full_canvas_halo(canvas, xy, text, **style):
    """The reference: the whole canvas as the layer, which is what _on_layer used to do."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, **style)
    canvas.alpha_composite(layer)


# Size reason: over the limits until BACKLOG B63 splits it.
def _full_canvas_tracked(canvas, xy, text, look):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=look.font, fill=look.fill, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, 170))
        x += draw.textlength(ch, font=look.font) + look.tracking
    canvas.alpha_composite(layer)


def test_a_bounded_halo_paints_the_same_pixels_as_a_full_canvas_layer():
    font = share_text._font("extrabold", 40)
    style = {"font": font, "fill": (250, 250, 250, 255), "anchor": "lt", "stroke_width": 3}
    style["stroke_fill"] = (0, 0, 0, 150)
    for xy, text in [((12.5, 20.25), "Halo"), ((-6, 3), "Clipped at the edge"), ((200, 110), "Past the corner")]:
        bounded, reference = _backdrop(), _backdrop()
        share_text._halo_text(bounded, xy, text, look=share_text.TextLook(**style))
        _full_canvas_halo(reference, xy, text, **style)
        assert bounded.tobytes() == reference.tobytes(), (xy, text)


def test_a_bounded_tracked_halo_paints_the_same_pixels_as_a_full_canvas_layer():
    font = share_text._font("extrabold", 34)
    for xy, text in [((8.5, 40.0), "KIND LABEL"), ((-4, 50), "EDGE")]:
        bounded, reference = _backdrop(), _backdrop()
        look = share_text.TextLook(font, (255, 160, 60, 255), tracking=3)
        share_text._draw_tracked_halo(bounded, xy, text, look=look)
        _full_canvas_tracked(reference, xy, text, look)
        assert bounded.tobytes() == reference.tobytes(), (xy, text)


def test_a_bounded_rule_paints_the_same_pixels_as_a_full_canvas_layer():
    bounded, reference = _backdrop(), _backdrop()
    tx, ty, end = 12.5, 60.0, 200.0
    share_canvas._on_layer(
        bounded,
        share_canvas._padded((min(tx, end), ty, max(tx, end), ty)),
        lambda draw: draw.line([(tx, ty), (end, ty)], fill=(255, 255, 255, 25)),
    )
    layer = Image.new("RGBA", reference.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).line([(tx, ty), (end, ty)], fill=(255, 255, 255, 25))
    reference.alpha_composite(layer)
    assert bounded.tobytes() == reference.tobytes()


def test_the_layer_is_only_as_big_as_its_box(monkeypatch):
    sizes: list[tuple[int, int]] = []
    real_new = Image.new

    def recording_new(mode, size, *args, **kwargs):
        sizes.append(size)
        return real_new(mode, size, *args, **kwargs)

    canvas = _backdrop((1080, 1080))
    font = share_text._font("extrabold", 30)
    monkeypatch.setattr(Image, "new", recording_new)
    share_text._halo_text(
        canvas, (100, 100), "Small", look=share_text.TextLook(font=font, fill=(255, 255, 255, 255), anchor="lt")
    )
    layers = [size for size in sizes if size != (1, 1)]
    assert layers and all(width * height < 1080 * 1080 // 50 for width, height in layers)


def test_a_box_off_the_canvas_draws_nothing_and_leaves_the_canvas_alone():
    canvas = _backdrop()
    before = canvas.tobytes()
    share_canvas._on_layer(
        canvas, (-50, -50, -10, -10), lambda draw: draw.rectangle([-50, -50, -10, -10], fill=(0, 0, 0, 255))
    )
    assert canvas.tobytes() == before
