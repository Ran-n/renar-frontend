#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.335172
Revised: 2026/12/14 01:17:04.581955

Cover art for the share cards: fetching the poster or backdrop image, the empty-backdrop fallback,
the bottom scrim and the poster tile.
"""

import base64
import logging
import threading
from io import BytesIO

import httpx

from api_client import ApiClient, _tls_context, new_http_client
from branding import LOGO_B64
from share_canvas import _pil
from share_palette import _ACCENT, _FG, _PANEL_FILL

_log = logging.getLogger(__name__)

_client: httpx.Client | None = None  # built by _http() on the first fetch
_client_lock = threading.Lock()


def _http() -> httpx.Client:
    """The shared client, built on first use with the process's TLS context (api_client._tls_context), as every
    other client is. Built here rather than at import, so the certificates load when a card is made."""
    global _client
    with _client_lock:
        if _client is None:
            _client = new_http_client(timeout=15, follow_redirects=True, verify=_tls_context())
        return _client


def _cover_fit(img, box: tuple[int, int]):
    """`img` scaled to cover `box` and centre-cropped to it (BoxFit.COVER)."""
    Image = _pil()[0]
    box_w, box_h = box
    src_ratio = img.width / img.height
    box_ratio = box_w / box_h
    if src_ratio > box_ratio:
        new_h = box_h
        new_w = round(new_h * src_ratio)
    else:
        new_w = box_w
        new_h = round(new_w / src_ratio)
    img = img.resize((new_w, new_h), Image.LANCZOS)
    left = (new_w - box_w) // 2
    top = (new_h - box_h) // 2
    return img.crop((left, top, left + box_w, top + box_h))


def _fetch_cover(api: ApiClient, url: str | None, box: tuple[int, int], *, size: str | None = None):
    """Poster/backdrop/still/avatar bytes, cropped to fill `box` (cover-fit,
    like ui.py's poster_image with BoxFit.COVER) — or None if there's nothing
    to fetch or the fetch fails, letting the caller fall back to a flat panel.

    `size` overrides the picture size already baked into `url` by the
    backend (its `backdrop_url`/`poster_url` are fixed at
    w780/w500 — plenty for a small in-app thumbnail, but a poor source for
    this card's full-bleed 2160-wide backdrop, which was stretching that
    w780 source ~2.8x and reading visibly soft). Left unset (the poster
    tile's own call, and avatars), `api.poster_src`'s default keeps
    whatever size the URL already carries — the sizes differ per image kind
    (posters have w92/w154/w342/w780; profile photos only w185; stills
    w300), so blindly requesting a poster-only size like `w780` here would
    404 a still or profile photo. "original" (what `_backdrop_layer` below
    requests) is the one size every picture kind supports, so it's safe
    regardless of which of the three this call is actually fetching.
    `api.poster_src` also happily resolves plain backend-served paths (e.g.
    a user avatar's `/images/<hash>`), so this same helper covers avatars."""
    src = api.poster_src(url, size=size) if url else None
    if not src:
        return None
    Image, _, _, _ = _pil()
    # The crop math below used to sit outside this try/except — harmless
    # for posters/backdrops (fetched this same way thousands of times
    # elsewhere already), but episode stills went through this path for the
    # first time once share cards started passing a real `backdrop_url` for
    # episodes, and a single degenerate/corrupt image (zero-height, a
    # truncated decode that only fails on later access, ...) would raise
    # uncaught here and take down the whole share with a bare "Could not
    # create share image" instead of falling back to the empty-state panel
    # like every other fetch failure already does.
    try:
        resp = _http().get(src)
        resp.raise_for_status()
        return _cover_fit(Image.open(BytesIO(resp.content)).convert("RGB"), box)
    except Exception:
        _log.warning("could not fetch/crop %s for a share card", src, exc_info=True)
        return None


def _empty_backdrop(w: int, h: int):
    """No backdrop art exists (a real case: unreleased titles have posters
    but no backdrop yet). A first pass centered a large low-opacity Renar
    logo in the empty space and it read as weak — small and insubstantial
    against a huge flat dark field. This leans the other way: a warm
    off-center glow for depth, and the brand mark bleeding off the top-right
    corner at low opacity as a background *texture* rather than a stamped
    watermark sitting alone in the middle."""
    Image, ImageDraw, ImageFilter, _ = _pil()
    canvas = _warm_gradient(w, h)

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((w * 0.35, -h * 0.4, w * 1.2, h * 0.55), fill=(*_ACCENT, 40))
    canvas = Image.alpha_composite(canvas, glow.filter(ImageFilter.GaussianBlur(110)))

    try:
        if LOGO_B64:
            _paste_logo_texture(canvas, w)
    except Exception:
        _log.warning("could not paste empty-state logo texture onto share card", exc_info=True)
    return canvas


def _warm_gradient(w: int, h: int):
    """A warm dark vertical gradient filling `w` x `h`."""
    Image = _pil()[0]
    top, bottom = (46, 43, 40), (21, 19, 17)
    grad = Image.new("RGB", (1, h))
    grad.putdata([
        tuple(round(top[i] + (bottom[i] - top[i]) * (y / max(1, h - 1))) for i in range(3)) for y in range(h)
    ])
    return grad.resize((w, h)).convert("RGBA")


def _paste_logo_texture(canvas, w: int) -> None:
    """The brand mark at 10% opacity, bleeding off the top-right corner."""
    Image = _pil()[0]
    logo = Image.open(BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
    sz = round(w * 0.62)
    logo.thumbnail((sz, sz), Image.LANCZOS)
    alpha = logo.split()[3]
    logo.putalpha(alpha.point(lambda v: int(v * 0.10)))
    canvas.alpha_composite(logo, (w - round(logo.width * 0.55), -round(logo.height * 0.35)))


def _backdrop_layer(api: ApiClient, backdrop_url: str | None, w: int, *, h: int):
    Image, _, _, _ = _pil()
    # "original" — the full-bleed backdrop is the single biggest element on
    # the card (the whole 2160x1200 canvas); the w780 bucket baked into a
    # plain backdrop_url, or worse the w300 baked into an episode still_url,
    # would upscale several times over to fill it and read visibly blurry.
    photo = _fetch_cover(api, backdrop_url, (w, h), size="original")
    if photo is None:
        return _empty_backdrop(w, h)
    return photo.convert("RGBA")


# The scrim is transparent through the top 30% of the frame and reaches 229/255 black at the very bottom.
_SCRIM_TOP_FRAC = 0.3
_SCRIM_MAX_ALPHA = 229


def _bottom_scrim(canvas, size: tuple[int, int]):
    """Transparent through the top `top_frac` of the frame, ramping to
    `max_alpha` black at the very bottom — the poster tile and text sit
    directly on this instead of a separate opaque panel. Same stops/alpha
    as home_view.py's hero card gradient (`begin=TOP_CENTER`,
    `stops=[0.3, 1.0]`, `opacity=0.9`), so a share card reads as the same
    "art behind, chrome on top" shape as the app's own hero card."""
    Image, ImageDraw, _, _ = _pil()
    w, h = size
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(scrim)
    fade_top = round(h * _SCRIM_TOP_FRAC)
    span = max(1, h - fade_top)
    for y in range(fade_top, h):
        alpha = round(_SCRIM_MAX_ALPHA * ((y - fade_top) / span) ** 1.4)
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    return Image.alpha_composite(canvas, scrim)


def _poster_tile(api: ApiClient, poster_url: str | None, size: tuple[int, int], *, radius: int):
    """Corner mask and hairline outline are built at 4x and downsampled with
    LANCZOS (`tile`'s own photo pixels are left alone — they're already at
    native/upscaled-via-LANCZOS resolution from `_fetch_cover`, so only the
    rounding needs the extra work) so the corner radius doesn't stair-step,
    most visible on the comment card's small header thumbnail."""
    Image, ImageDraw, _, _ = _pil()
    w, h = size
    photo = _fetch_cover(api, poster_url, (w, h))
    tile = photo.convert("RGBA") if photo is not None else Image.new("RGBA", (w, h), _PANEL_FILL)
    SS = 4
    mask = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * SS, h * SS), radius=radius * SS, fill=255)
    tile.putalpha(mask.resize((w, h), Image.LANCZOS))
    # a hairline edge — without it, a missing-poster placeholder (flat
    # _PANEL_FILL) nearly disappears against an equally dark backdrop/scrim
    outline = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    ImageDraw.Draw(outline).rounded_rectangle(
        (0, 0, w * SS - SS, h * SS - SS), radius=radius * SS, outline=(*_FG, 40), width=SS
    )
    tile.alpha_composite(outline.resize((w, h), Image.LANCZOS))
    return tile
