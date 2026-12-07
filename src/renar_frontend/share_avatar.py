#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.239092

The commenter's avatar on a share card: the photo cut to a disc, or the name's initial on an accent disc, with an
optional ring.
"""

from dataclasses import dataclass

from api_client import ApiClient
from branding import needs_halo
from share_canvas import SUPERSAMPLE, _paste, _pil
from share_cover import _fetch_cover
from share_marks import Circle
from share_palette import _ACCENT, _BG, _FG, _hex_to_rgb
from share_text import _font


@dataclass(frozen=True)
class Avatar:
    """A commenter's avatar: the photo `url` (None draws the initial of `name`), and the `ring_color` ringing it."""

    url: str | None
    name: str
    ring_color: str | None


def _avatar_photo(api: ApiClient, avatar: Avatar, size: int):
    """The avatar's photo fitted to `size` px square, or None when there is none (or it cannot be fetched)."""
    if not avatar.url:
        return None
    return _fetch_cover(api, avatar.url, (size, size))


def _paint_disc(disc, api: ApiClient, avatar: Avatar, *, ds: int) -> None:
    """Fill the supersampled `disc`: the photo cut to a circle, or accent circle with the name's initial."""
    Image, ImageDraw, _, _ = _pil()
    photo = _avatar_photo(api, avatar, ds)
    if photo is not None:
        mask = Image.new("L", (ds, ds), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, ds, ds), fill=255)
        circ = photo.convert("RGBA")
        circ.putalpha(mask)
        disc.alpha_composite(circ)
        return
    dd = ImageDraw.Draw(disc)
    dd.ellipse((0, 0, ds, ds), fill=_ACCENT)
    initial = (avatar.name or "?")[0].upper()
    dd.text((ds / 2, ds / 2), initial, font=_font("extrabold", round(ds / 2 * 0.9)), fill=_BG, anchor="mm")


def _paint_ring(disc, ring_color: str, ds: int) -> None:
    """The coloured ring round the avatar; a cream halo under it first when the colour could vanish into the card."""
    _, ImageDraw, _, _ = _pil()
    dd = ImageDraw.Draw(disc)
    if needs_halo(ring_color):  # it could vanish into this card's own dark
        dd.ellipse((0, 0, ds, ds), outline=(*_FG, 255), width=SUPERSAMPLE)
    dd.ellipse(
        (SUPERSAMPLE, SUPERSAMPLE, ds - SUPERSAMPLE, ds - SUPERSAMPLE),
        outline=(*_hex_to_rgb(ring_color), 255),
        width=SUPERSAMPLE * 3,
    )


def _draw_avatar(canvas, api: ApiClient, avatar: Avatar, *, spot: Circle) -> None:
    """Drawn supersampled and downsampled with LANCZOS — like every other
    circular/rounded element on this card. At this card's ~50px avatar radius,
    Pillow's plain `ellipse()` mask and ring outline rasterize with a visibly
    jagged stair-step edge; fetching the source photo at the supersampled box
    too (not just the mask) also gives `_fetch_cover`'s own LANCZOS resize
    more room, so the photo itself reads sharper, not just the edge."""
    Image, _, _, _ = _pil()
    d = 2 * spot.r
    ds = d * SUPERSAMPLE
    disc = Image.new("RGBA", (ds, ds), (0, 0, 0, 0))
    _paint_disc(disc, api, avatar, ds=ds)
    if avatar.ring_color:
        _paint_ring(disc, avatar.ring_color, ds)
    disc = disc.resize((round(d), round(d)), Image.LANCZOS)
    _paste(canvas, disc, (round(spot.cx - spot.r), round(spot.cy - spot.r)))
