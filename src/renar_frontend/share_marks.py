#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.584150

The drawn badge marks of the share cards: the premium crown, the verified seal and the seen tick. Each is redrawn in
Pillow from its source artwork, supersampled and downsampled so its edges read smooth at card size.
"""

from dataclasses import dataclass

from share_canvas import SUPERSAMPLE, _paste, _pil
from share_palette import _GREEN, _PREMIUM_COLOR, _VERIFIED_COLOR


@dataclass(frozen=True)
class Circle:
    """A disc: its centre `cx`, `cy` and its radius `r`, in canvas pixels."""

    cx: float
    cy: float
    r: float


# Traced from assets/badge_premium.svg's own path/circle coordinates (24-wide
# viewBox) so the Pillow redraw is the actual crown artwork, not a lookalike
# glyph — flat-filled at the SVG gradient's midpoint stop (_PREMIUM_COLOR ==
# #FFB224 == the gradient's 0.55 stop) since Pillow has no SVG rasterizer to
# reuse the real linear-gradient fill.
_PREMIUM_STUDS = [((2.7, 6.0), 1.7), ((12.0, 3.2), 1.9), ((21.3, 6.0), 1.7)]
_PREMIUM_CROWN = [(2.7, 8.1), (7.7, 11.5), (12.0, 5.6), (16.3, 11.5), (21.3, 8.1), (19.8, 16.3), (4.2, 16.3)]
_PREMIUM_BASE = (4.2, 17.5, 19.8, 20.2)
_PREMIUM_GEM = [(12.0, 9.4), (14.1, 12.0), (12.0, 14.6), (9.9, 12.0)]
_PREMIUM_GEM_COLOR = (255, 246, 220)
_PREMIUM_CENTER = (12.0, 10.75)

# Traced from assets/badge_verified.svg — the 12-point scalloped seal (its
# path is a run of straight relative linetos, so it converts exactly to a
# polygon) plus the checkmark as a rounded-joint stroke.
_VERIFIED_SEAL = [
    (23.0, 12.0), (20.56, 9.21), (20.90, 5.52), (17.29, 4.70), (15.40, 1.50), (12.0, 2.96),
    (8.6, 1.5), (6.71, 4.69), (3.10, 5.50), (3.44, 9.20), (1.0, 12.0), (3.44, 14.79),
    (3.10, 18.49), (6.71, 19.31), (8.60, 22.51), (12.00, 21.04), (15.40, 22.50), (17.29, 19.31),
    (20.90, 18.49), (20.56, 14.80),
]  # fmt: skip
_VERIFIED_CHECK = [(6.29, 12.91), (10.09, 16.72), (17.42, 9.37)]
_VERIFIED_CENTER = (12.0, 12.0)
_BADGE_SVG_SPAN = 22.0  # both source SVGs are ~22 units across their artwork
_WHITE = (255, 255, 255)


def _to_layer(
    xy: tuple[float, float], centre: float, origin: tuple[float, float], *, scale: float
) -> tuple[float, float]:
    """A point of a source SVG (about `origin`) placed on a layer whose middle is `centre`, at `scale`."""
    return (centre + (xy[0] - origin[0]) * scale, centre + (xy[1] - origin[1]) * scale)


def _paint_premium(draw, centre: float, scale: float) -> None:
    """The premium crown: its studs, its crown, its base bar and its gem."""

    def pt(x, y):
        return _to_layer((x, y), centre, _PREMIUM_CENTER, scale=scale)

    for (sx, sy), rad in _PREMIUM_STUDS:
        px, py = pt(sx, sy)
        rr = rad * scale
        draw.ellipse((px - rr, py - rr, px + rr, py + rr), fill=_PREMIUM_COLOR)
    draw.polygon([pt(x, y) for x, y in _PREMIUM_CROWN], fill=_PREMIUM_COLOR)
    x0, y0, x1, y1 = _PREMIUM_BASE
    p0, p1 = pt(x0, y0), pt(x1, y1)
    draw.rounded_rectangle((p0[0], p0[1], p1[0], p1[1]), radius=max(1.0, (p1[1] - p0[1]) / 2), fill=_PREMIUM_COLOR)
    draw.polygon([pt(x, y) for x, y in _PREMIUM_GEM], fill=_PREMIUM_GEM_COLOR)


def _paint_verified(draw, centre: float, scale: float, *, width_px: int) -> None:
    """The verified seal: a scalloped polygon with a white checkmark stroked over it."""

    def pt(x, y):
        return _to_layer((x, y), centre, _VERIFIED_CENTER, scale=scale)

    draw.polygon([pt(x, y) for x, y in _VERIFIED_SEAL], fill=_VERIFIED_COLOR)
    check = [pt(x, y) for x, y in _VERIFIED_CHECK]
    draw.line(check, fill=_WHITE, width=width_px, joint="curve")
    for p in check:
        rr = width_px / 2
        draw.ellipse((p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr), fill=_WHITE)


def _draw_badge_glyph(canvas, spot: Circle, kind: str) -> None:
    """Redraw of the real premium/verified badge artwork (branding's
    badge_premium.svg / badge_verified.svg — see branding.badge_icon), since
    this module only has Pillow and no SVG rasterizer to paste the assets
    themselves. `spot.r` is the glyph's target radius; source coordinates are
    scaled and recentered to fit it. Drawn onto its own supersampled tile
    and downsampled with LANCZOS before compositing."""
    Image, ImageDraw, _, _ = _pil()
    pad = round(spot.r * SUPERSAMPLE * 0.3)
    d = round(2 * spot.r * SUPERSAMPLE) + 2 * pad
    layer = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    scale = (2 * spot.r * SUPERSAMPLE) / _BADGE_SVG_SPAN
    if kind == "premium":
        _paint_premium(draw, d / 2, scale)
    else:
        _paint_verified(draw, d / 2, scale, width_px=max(2, round(spot.r * SUPERSAMPLE * 0.26)))
    down = layer.resize((round(d / SUPERSAMPLE), round(d / SUPERSAMPLE)), Image.LANCZOS)
    _paste(canvas, down, (round(spot.cx - down.width / 2), round(spot.cy - down.height / 2)))


def _draw_check(draw, center: float, *, rs: float) -> None:
    """The white checkmark, with round caps, inside a circle of radius `rs` centred at (`center`, `center`)."""
    check = [_to_layer((x, y), center, _VERIFIED_CENTER, scale=rs / 11) for x, y in _VERIFIED_CHECK]
    width = max(2, round(rs * 0.3))
    draw.line(check, fill=_WHITE, width=width, joint="curve")
    for p in check:
        rr = width / 2
        draw.ellipse((p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr), fill=_WHITE)


def _draw_seen_glyph(canvas, spot: Circle) -> None:
    """A plain filled circle + checkmark marking "the commenter has seen
    this" — deliberately not `_draw_badge_glyph`'s scalloped verified-seal
    shape (that's the account's own verified badge; reusing it here would
    read as the comment itself being verified) and colored `_GREEN` rather
    than `_VERIFIED_COLOR`'s blue for the same reason. Drawn supersampled
    like `_draw_badge_glyph`, for the same reason."""
    Image, ImageDraw, _, _ = _pil()
    pad = round(spot.r * SUPERSAMPLE * 0.3)
    d = round(2 * spot.r * SUPERSAMPLE) + 2 * pad
    layer = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    mid = d / 2  # the circle's centre on the layer, both x and y
    rs = spot.r * SUPERSAMPLE
    draw.ellipse((mid - rs, mid - rs, mid + rs, mid + rs), fill=_GREEN)
    _draw_check(draw, mid, rs=rs)
    down = layer.resize((round(d / SUPERSAMPLE), round(d / SUPERSAMPLE)), Image.LANCZOS)
    _paste(canvas, down, (round(spot.cx - down.width / 2), round(spot.cy - down.height / 2)))
