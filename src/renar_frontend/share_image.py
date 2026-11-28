#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/13 15:47:09.659633
Revised: 2026/11/25 09:21:18.331546

Composes branded PNG "share cards" for titles, episodes, seasons and
comments, drawn with Pillow since Flet has no canvas/screenshot API. Cards
render at a fixed Gruvbox-dark palette regardless of the viewer's own theme,
so a shared image looks the same to whoever receives it.

Design system: title/episode/season cards are a full-bleed backdrop (or
episode still) with a bottom scrim, an elevated poster tile sitting on top
next to the title — the same "art behind, chrome on top" idea as ui.py's
backdrop_banner, not poster-stretched-as-background and not text boxed into
a separate opaque panel. Comment cards are just the floating quote sheet
itself, canvas sized to fit it — no backdrop behind it, since no per-comment
art exists to draw one from and a dimmed poster back there never carried any
information of its own.
Typography is Poppins (bundled under assets/fonts/, OFL-licensed), not
Pillow's single-weight default font.
"""

import base64
import logging
import tempfile
import time
import uuid
from functools import cache, lru_cache
from io import BytesIO
from pathlib import Path

import httpx

from api_client import ApiClient
from branding import LOGO_B64, needs_halo

_log = logging.getLogger(__name__)

_client = httpx.Client(timeout=15, follow_redirects=True)

# Long enough for whatever app a card was shared to to have read it.
_CARD_MAX_AGE_S = 3600.0

_FONTS_DIR = Path(__file__).parent / "assets" / "fonts"
_FONT_FILES = {
    "regular": "Poppins-Regular.ttf",
    "medium": "Poppins-Medium.ttf",
    "semibold": "Poppins-SemiBold.ttf",
    "extrabold": "Poppins-ExtraBold.ttf",
}

# Fixed Gruvbox-dark palette, independent of the viewer's own theme — a
# shared image is seen by people who never opened the app, so it should
# always look the same rather than reflecting whatever theme happened to
# be active when it was generated. Matches DEFAULT_THEME in branding/themes.py.
_BG = (40, 40, 40)
_BG_RGBA = (*_BG, 255)
_PANEL_FILL = (40, 40, 40, 235)  # near-solid: the sheet reads as a real surface, not a tint
_TRACK = (235, 219, 178, 40)  # dim ring track, _FG at low opacity
_FG = (235, 219, 178)
_FG_DIM = (168, 153, 132)
_ACCENT = (254, 128, 25)
# Gruvbox's own green/red ACCENT_KEYS (branding/themes.py's GRUVBOX
# palette) — used for the ongoing/ended show-status fact line, the same
# semantic color pairing status dots elsewhere in the app draw from.
_GREEN = (184, 187, 38)
_RED = (251, 73, 52)
# Gruvbox's own "blue" ACCENT_KEY — the aired/airing/unaired season and
# episode facts' own scheduled-but-not-here-yet color: neither the show's
# red (bad news) nor its green (already reused here for "there's content
# out now"), a calmer "on the calendar" note instead.
_BLUE = (131, 165, 152)
# Gruvbox's own "aqua" ACCENT_KEY — the season card's own "fully aired,
# nothing left coming" color: distinct from "airing"'s green (still has
# more coming — the actual anticipation highlight) so the three states read
# apart by color alone, not dim gray the way an episode's own "aired" fact
# (which has no competing "airing" state to stay distinct from) still does.
_AQUA = (142, 192, 124)

# Mirrors branding.__init__'s _PREMIUM_BADGE_COLOR / _VERIFIED_BADGE_COLOR —
# those badges are SVGs (no cairosvg dependency here), so the comment card
# draws a small equivalent glyph in Pillow instead of pasting the real asset.
_PREMIUM_COLOR = (255, 178, 36)
_VERIFIED_COLOR = (0, 144, 255)

# Mirrors rating_widget.py's _TMDB_NAVY/_TMDB_GREEN/_TMDB_BLUE — the grade
# badge's source mark draws the same TMDB favicon replica the app itself
# uses (mini_arc_badge's _source_icon), not a hand-picked lookalike.
_TMDB_NAVY = (13, 37, 63)
_TMDB_GREEN = (144, 206, 161)
_TMDB_BLUE = (1, 180, 228)

# Score bands mirroring rating_widget.py's compact_rating_chip _SCORE_BANDS
# (same cutoffs, RGB since Pillow has no Flet color names to resolve) — the
# grade badge's progress arc is colored by how good the score actually is,
# not a single flat accent, so "is this any good" reads at a glance the same
# way it does on compact_rating_chip elsewhere in the app.
_GARNET = (110, 11, 20)
_TYRIAN_PURPLE = (102, 2, 60)
_SCORE_BANDS: list[tuple[int, tuple[int, int, int]]] = [
    (24, _GARNET),
    (49, (244, 67, 54)),  # Material RED
    (59, (255, 152, 0)),  # Material ORANGE
    (69, (251, 192, 45)),  # Material YELLOW_700
    (79, (76, 175, 80)),  # Material GREEN
    (89, (33, 150, 243)),  # Material BLUE
    (98, (156, 39, 176)),  # Material PURPLE
    (99, _TYRIAN_PURPLE),
]
# A perfect 100 sweeps the whole spectrum instead of "more purple" — same
# idea as compact_rating_chip's rainbow-gradient 100 special-case.
_RAINBOW = [(244, 67, 54), (255, 152, 0), (255, 235, 59), (76, 175, 80), (33, 150, 243), (63, 81, 181), (156, 39, 176)]


def _score_color(v: int) -> tuple[int, int, int]:
    for ceiling, color in _SCORE_BANDS:
        if v <= ceiling:
            return color
    return _SCORE_BANDS[-1][1]


_CARD_W = 2160
_CARD_H = 1200  # title/episode/season cards: a short wide banner (9:5),
# matching the proportions of home_view.py's hero card rather than a tall
# portrait poster shape — the whole point is to read as the same component.
# 2x a plain 1080x600 export: shared images get downscaled/compressed by
# whatever platform they land on (Telegram, WhatsApp, ...), so the source
# render carries more resolution than the canvas strictly needs to draw.

# Poster tile: sized adaptively per card off the actual (measured) text
# stack height — see _hero_card — bounded so it never goes degenerately
# small on a text-heavy card or implausibly huge on a sparse one. Ratio is
# 2:3 throughout.
_POSTER_H_MIN = 500
_POSTER_H_MAX = 820
_POSTER_W_MAX = 547
_POSTER_GAP = 24  # breathing room between the poster's bottom edge and the text stack above it

# Grade badge radius — bigger than the poster's own growth headroom allows
# it to look proportionate: the badge sits in the opposite (top-right)
# corner, clear of the text stack, so it isn't bounded by the same math.
_BADGE_R = 130

_cache_dir: Path | None = None


@lru_cache(maxsize=1)
def _pil():
    """Pillow costs ~130-150ms to import — real weight for something most
    sessions never touch. Deferred to first actual card build (never at
    module import, so `import share_image`/`init()` from main.py's cold-boot
    path and every view that merely offers a Share button stay cheap) and
    memoized so a second share in the same run doesn't pay it again."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    return Image, ImageDraw, ImageFilter, ImageFont


@cache
def _font(weight: str, size: int):
    """Bundled Poppins weight at `size`, memoized (a card draws the same
    handful of (weight, size) pairs many times over)."""
    _, _, _, ImageFont = _pil()
    return ImageFont.truetype(str(_FONTS_DIR / _FONT_FILES[weight]), size)


def init(path: str | None) -> None:
    """Call once at startup with the same application-cache directory
    `image_disk_cache.init()` gets — share cards render into their own
    subfolder there. Left unset (web, or when the platform call fails) means
    `_output_dir()` falls back to the system temp dir instead. Cheap: does
    not touch Pillow."""
    global _cache_dir
    if not path:
        return
    directory = Path(path) / "share"
    directory.mkdir(parents=True, exist_ok=True)
    _cache_dir = directory


def _output_dir() -> Path:
    if _cache_dir is not None:
        return _cache_dir
    directory = Path(tempfile.gettempdir()) / "renar-share"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _new_card_path(prefix: str) -> Path:
    """A file of its own for a new card: two made in the same millisecond must
    not overwrite each other. Cards left behind by earlier shares go."""
    directory = _output_dir()
    _delete_old_cards(directory)
    return directory / f"{prefix}-{uuid.uuid4().hex}.png"


def _delete_old_cards(directory: Path) -> None:
    for card in directory.glob("*.png"):
        try:
            if time.time() - card.stat().st_mtime > _CARD_MAX_AGE_S:
                card.unlink(missing_ok=True)
        except OSError:
            _log.warning("could not delete the old share card %s", card, exc_info=True)


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _wrap(draw, text: str, font, max_width: int, max_lines: int) -> list[str]:
    # Greedy word-wrap measured against the real font's glyph widths, not
    # textwrap's char-count approximation — that used an "M"-repeated
    # average (the widest common glyph) to guess chars-per-line, which
    # badly undercounted for ordinary mixed-case text and wrapped lines
    # far short of the actual available width.
    words = text.split()
    if not words:
        return [text]
    lines: list[str] = []
    current = ""
    i = 0
    while i < len(words) and len(lines) < max_lines:
        candidate = f"{current} {words[i]}".strip()
        if not current or draw.textlength(candidate, font=font) <= max_width:
            current = candidate
            i += 1
        else:
            lines.append(current)
            current = ""
    if current:
        lines.append(current)

    fitted: list[str] = []
    for line in lines[:max_lines]:
        while draw.textlength(line, font=font) > max_width and len(line) > 1:
            line = line[:-1]
        fitted.append(line)
    if i < len(words) and fitted:
        last = fitted[-1]
        while draw.textlength(last + "…", font=font) > max_width and len(last) > 1:
            last = last[:-1]
        fitted[-1] = last + "…"
    return fitted


def _tracked_width(draw, text: str, font, tracking: int) -> float:
    if not text:
        return 0.0
    return sum(draw.textlength(ch, font=font) + tracking for ch in text) - tracking


def _draw_tracked(draw, xy: tuple[float, float], text: str, font, fill, tracking: int = 3) -> None:
    """Manual letter-spacing: Pillow has no native tracking, and a tight
    uppercase eyebrow label reads noticeably better with a little air
    between the letters than jammed at the font's own default advance."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="lm")
        x += draw.textlength(ch, font=font) + tracking


def _draw_tracked_halo(draw, xy: tuple[float, float], text: str, font, fill, tracking: int = 3) -> None:
    """`_draw_tracked` with a dark stroke halo under each glyph — for
    tracked labels sitting directly on backdrop art with no panel behind
    them to guarantee contrast."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, 170))
        x += draw.textlength(ch, font=font) + tracking


def _fetch_cover(api: ApiClient, url: str | None, box: tuple[int, int], size: str | None = None):
    """Poster/backdrop/still/avatar bytes, cropped to fill `box` (cover-fit,
    like ui.py's poster_image with BoxFit.COVER) — or None if there's nothing
    to fetch or the fetch fails, letting the caller fall back to a flat panel.

    `size` overrides the TMDB size bucket already baked into `url` by the
    backend (`/tmdb/details`'s `backdrop_url`/`poster_url` are fixed at
    w780/w500 — plenty for a small in-app thumbnail, but a poor source for
    this card's full-bleed 2160-wide backdrop, which was stretching that
    w780 source ~2.8x and reading visibly soft). Left unset (the poster
    tile's own call, and avatars), `api.poster_src`'s default keeps
    whatever bucket the URL already carries — TMDB's size buckets differ
    per image kind (posters have w92/w154/w342/w780; profile photos only
    w45/w185; stills w300 — see api_client.py's `_tmdb_resize` docstring),
    so blindly requesting a poster-only bucket like `w780` here would 404 a
    still or profile photo. "original" (what `_backdrop_layer` below
    requests) is the one bucket every TMDB image kind supports, so it's
    safe regardless of which of the three this call is actually fetching.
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
        resp = _client.get(src)
        resp.raise_for_status()
        img = Image.open(BytesIO(resp.content)).convert("RGB")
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
    except Exception:
        _log.warning("could not fetch/crop %s for a share card", src, exc_info=True)
        return None


def _rounded_panel(w: int, h: int, radius: int, top_accent: int = 3):
    """A floating sheet: near-solid fill, rounded on every corner, with a
    thin accent strip along the top edge — the small structural detail that
    reads as "a designed card" rather than a plain tinted box. Used by the
    comment card's quote sheet. Drawn at 2x (not the usual 4x — this panel
    spans the whole card, so a full 4x canvas would burn memory for a corner
    radius that's already large enough in absolute pixels to look reasonably
    smooth on its own) and downsampled with LANCZOS so the corners don't
    stair-step."""
    Image, ImageDraw, _, _ = _pil()
    SS = 2
    panel = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle((0, 0, w * SS, h * SS), radius=radius * SS, fill=(*_ACCENT, 255))
    draw.rounded_rectangle((0, top_accent * SS, w * SS, h * SS), radius=radius * SS, fill=_PANEL_FILL)
    return panel.resize((w, h), Image.LANCZOS)


def _drop_shadow(w: int, h: int, radius: int, blur: int = 28, alpha: int = 130):
    """Soft blurred rounded-rect shadow, sized with `blur`-worth of padding
    so the blur itself doesn't clip at the edges. Paste centered under
    where the panel/poster will sit, offset a little further down for a
    natural "resting on the photo" look rather than a flat outline glow."""
    Image, ImageDraw, ImageFilter, _ = _pil()
    pad = blur * 2
    shadow = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((pad, pad, pad + w, pad + h), radius=radius, fill=(0, 0, 0, alpha))
    return shadow.filter(ImageFilter.GaussianBlur(blur)), pad


def _paste(base, overlay, xy: tuple[int, int]) -> None:
    base.alpha_composite(overlay, xy)


def _empty_backdrop(w: int, h: int):
    """No backdrop art exists (a real case: unreleased titles have posters
    but no backdrop yet). A first pass centered a large low-opacity Renar
    logo in the empty space and it read as weak — small and insubstantial
    against a huge flat dark field. This leans the other way: a warm
    off-center glow for depth, and the brand mark bleeding off the top-right
    corner at low opacity as a background *texture* rather than a stamped
    watermark sitting alone in the middle."""
    Image, ImageDraw, ImageFilter, _ = _pil()
    top, bottom = (46, 43, 40), (21, 19, 17)
    grad = Image.new("RGB", (1, h))
    grad.putdata([
        tuple(round(top[i] + (bottom[i] - top[i]) * (y / max(1, h - 1))) for i in range(3)) for y in range(h)
    ])
    canvas = grad.resize((w, h)).convert("RGBA")

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((w * 0.35, -h * 0.4, w * 1.2, h * 0.55), fill=(*_ACCENT, 40))
    canvas = Image.alpha_composite(canvas, glow.filter(ImageFilter.GaussianBlur(110)))

    try:
        if LOGO_B64:
            logo = Image.open(BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
            sz = round(w * 0.62)
            logo.thumbnail((sz, sz), Image.LANCZOS)
            r, g, b, a = logo.split()
            logo.putalpha(a.point(lambda v: int(v * 0.10)))
            canvas.alpha_composite(logo, (w - round(logo.width * 0.55), -round(logo.height * 0.35)))
    except Exception:
        _log.warning("could not paste empty-state logo texture onto share card", exc_info=True)
    return canvas


def _backdrop_layer(api: ApiClient, backdrop_url: str | None, w: int, h: int):
    Image, _, _, _ = _pil()
    # "original" — the full-bleed backdrop is the single biggest element on
    # the card (the whole 2160x1200 canvas); the w780 bucket baked into a
    # plain backdrop_url, or worse the w300 baked into an episode still_url,
    # would upscale several times over to fill it and read visibly blurry.
    photo = _fetch_cover(api, backdrop_url, (w, h), size="original")
    if photo is None:
        return _empty_backdrop(w, h)
    return photo.convert("RGBA")


def _bottom_scrim(canvas, w: int, h: int, top_frac: float = 0.3, max_alpha: int = 229):
    """Transparent through the top `top_frac` of the frame, ramping to
    `max_alpha` black at the very bottom — the poster tile and text sit
    directly on this instead of a separate opaque panel. Same stops/alpha
    as home_view.py's hero card gradient (`begin=TOP_CENTER`,
    `stops=[0.3, 1.0]`, `opacity=0.9`), so a share card reads as the same
    "art behind, chrome on top" shape as the app's own hero card."""
    Image, ImageDraw, _, _ = _pil()
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(scrim)
    fade_top = round(h * top_frac)
    span = max(1, h - fade_top)
    for y in range(fade_top, h):
        alpha = round(max_alpha * ((y - fade_top) / span) ** 1.4)
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    return Image.alpha_composite(canvas, scrim)


def _poster_tile(api: ApiClient, poster_url: str | None, w: int, h: int, radius: int):
    """Corner mask and hairline outline are built at 4x and downsampled with
    LANCZOS (`tile`'s own photo pixels are left alone — they're already at
    native/upscaled-via-LANCZOS resolution from `_fetch_cover`, so only the
    rounding needs the extra work) so the corner radius doesn't stair-step,
    most visible on the comment card's small header thumbnail."""
    Image, ImageDraw, _, _ = _pil()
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


def _dashed_arc(draw, bbox, start: float, end: float, fill, width: int, dash: float = 9, gap: float = 7) -> None:
    a = start
    while a < end:
        b = min(a + dash, end)
        draw.arc(bbox, a, b, fill=fill, width=width)
        a += dash + gap


def _source_glyph(source: str, size: int):
    """Small source-identifying mark — the Renar app icon or a TMDB favicon
    replica, the same two glyphs rating_widget.py's `mini_arc_badge` shows
    under its own arc (`_source_icon`) — instead of spelling the source out
    as text. Returns None for an unrecognized source."""
    Image, ImageDraw, _, _ = _pil()
    if source == "renar":
        try:
            if LOGO_B64:
                logo = Image.open(BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
                logo.thumbnail((size, size), Image.LANCZOS)
                return logo
        except Exception:
            _log.warning("could not paste Renar source glyph onto share card", exc_info=True)
        return None
    if source == "tmdb":
        # Drawn at 4x and downsampled with LANCZOS — this glyph is tiny
        # (badge-scale, ~15-70px), so the navy rounded-rect and the pill
        # mask's own rounding both stair-step visibly at native resolution.
        SS = 4
        ss = size * SS
        img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, ss, ss), radius=round(ss * 0.22), fill=(*_TMDB_NAVY, 255))
        pill_w, pill_h = round(ss * 0.62), round(ss * 0.24)
        grad = Image.new("RGB", (pill_w, 1))
        grad.putdata([
            tuple(round(_TMDB_GREEN[c] + (_TMDB_BLUE[c] - _TMDB_GREEN[c]) * (x / max(1, pill_w - 1))) for c in range(3))
            for x in range(pill_w)
        ])
        grad = grad.resize((pill_w, pill_h)).convert("RGBA")
        mask = Image.new("L", (pill_w, pill_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, pill_w, pill_h), radius=pill_h / 2, fill=255)
        grad.putalpha(mask)
        img.alpha_composite(grad, (round((ss - pill_w) / 2), round((ss - pill_h) / 2)))
        return img.resize((size, size), Image.LANCZOS)
    return None


def _text_on(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """Near-black on a light fill, cream `_FG` everywhere else — a solid
    score-colored pill spans light bands (the yellow one) as well as dark
    ones, and cream-on-yellow reads far weaker than cream-on-red/blue/etc."""
    luma = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    return (28, 24, 20) if luma > 150 else _FG


def _grade_badge(canvas, right_x: int, top_y: int, value: int | float | None, source: str | None, r: int = 36) -> None:
    """Grade badge: a flat, translucent score-colored capsule around the
    number — matching compact_rating_chip's own look (rating_widget.py:
    translucent score-banded fill, rainbow gradient at 100, no border, no
    shadow) instead of inventing a new glassy/shadowed style that stood out
    from every other chip in this app. An earlier version wrapped this in a
    semicircle progress arc (mini_arc_badge's own look); that added visual
    clutter without carrying information the color+number don't already
    carry on their own, so it's gone. `(right_x, top_y)` is the badge's own
    top-right anchor — the pill hugs that corner regardless of how wide the
    number makes it, rather than being centred somewhere in the middle of
    the corner's real estate the old, much bigger arc used to fill. The
    background capsule is drawn at `SS`x and downsampled with LANCZOS for
    smooth (anti-aliased) corners; the text is drawn at normal resolution
    on top (Pillow's own text rendering is already anti-aliased, so only
    the flat-color shape needed supersampling). The source mark sits close
    underneath, its own separate glyph — mini_arc_badge's own layout puts
    its source icon below the arc too, not merged into it."""
    Image, ImageDraw, _, _ = _pil()
    SS = 4
    has_value = value is not None
    v = max(0, min(100, round(float(value)))) if has_value else None
    text = str(v) if has_value else "—"

    # No stroke/halo on the digits: the pill is a solid-enough background
    # for the text to sit directly on, so it already gives full contrast —
    # a stroke here only fattened adjacent glyphs (a bold "6" and "5" in
    # particular) until they visually fused together.
    font = _font("extrabold", max(18, round(r * 0.6)))
    measure = Image.new("RGBA", (1, 1))
    tb = ImageDraw.Draw(measure).textbbox((0, 0), text, font=font)
    text_w, text_h = tb[2] - tb[0], tb[3] - tb[1]

    pad_x, pad_y = r * 0.4, r * 0.34
    pill_w = text_w + 2 * pad_x
    pill_h = text_h + 2 * pad_y
    cx, ccy = right_x - pill_w / 2, top_y + pill_h / 2

    # Same translucency compact_rating_chip itself uses (_CHIP_OPACITY 0.55
    # → 140/255) so the fill reads the same "tinted glass" way — except
    # tyrian purple (99), which is already dark and needs the same near-
    # opaque bump compact_rating_chip's own _TYRIAN_OPACITY gives it or the
    # dark text/photo behind it would fight for contrast.
    chip_alpha = 140
    box = (0, 0, round(pill_w * SS), round(pill_h * SS))
    layer = Image.new("RGBA", box[2:], (0, 0, 0, 0))
    if has_value and v == 100:
        # rainbow sweep across the whole capsule — mirrors
        # compact_rating_chip's own rainbow-gradient 100 special-case
        n = len(_RAINBOW) - 1
        pixels = []
        for x in range(box[2]):
            t = (x / max(1, box[2] - 1)) * n
            i = min(int(t), n - 1)
            c0, c1 = _RAINBOW[i], _RAINBOW[i + 1]
            pixels.append(tuple(round(c0[k] + (c1[k] - c0[k]) * (t - i)) for k in range(3)))
        grad = Image.new("RGB", (box[2], 1))
        grad.putdata(pixels)
        grad = grad.resize((box[2], box[3])).convert("RGBA")
        mask = Image.new("L", box[2:], 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=box[3] / 2, fill=chip_alpha)
        grad.putalpha(mask)
        layer.alpha_composite(grad)
        pill_color = _RAINBOW[3]  # for text contrast only — green-ish, cream reads fine
    else:
        pill_color = _score_color(v) if has_value else _FG_DIM
        alpha = 242 if pill_color == _TYRIAN_PURPLE else chip_alpha
        ImageDraw.Draw(layer).rounded_rectangle(box, radius=box[3] / 2, fill=(*pill_color, alpha))

    layer = layer.resize((round(pill_w), round(pill_h)), Image.LANCZOS)
    _paste(canvas, layer, (round(cx - pill_w / 2), round(ccy - pill_h / 2)))

    draw = ImageDraw.Draw(canvas)
    draw.text((cx, round(ccy)), text, font=font, fill=_text_on(pill_color), anchor="mm")

    if has_value and source:
        glyph = _source_glyph(source, round(r * 0.5))
        if glyph is not None:
            gy = round(ccy + pill_h / 2 + r * 0.12)
            _paste(canvas, glyph, (round(cx - glyph.width / 2), gy))


def _branding_mark(canvas, right_x: float, bottom_y: float, scale: float = 1.0) -> None:
    """Renar logo, bigger, with the "RENAR" wordmark stacked *below* it
    rather than beside it — the mark leads, the name is a caption under it.
    No backing plate (an earlier version boxed it in a rounded panel and it
    read as a heavy, out-of-place UI chip sitting on top of the photo):
    legibility instead comes from a soft drop shadow under the logo and a
    dark halo stroke under the text, the same "stroke behind the shape"
    trick used for every other piece of overlay text on this card. Bottom-
    right, the same corner home_view.py's hero card gives its "watch next"
    action button. `scale` lets the comment card reuse this exact mark at a
    smaller size instead of keeping a second, inline-logo-plus-text footer
    style of its own — every card ends on the same brand mark now."""
    Image, ImageDraw, _, _ = _pil()
    draw = ImageDraw.Draw(canvas)
    logo_size = round(88 * scale)
    text = "RENAR"
    text_font = _font("extrabold", max(12, round(24 * scale)))
    text_w = _tracked_width(draw, text, text_font, 3)
    gap, text_h = round(12 * scale), round(30 * scale)
    box_w = round(max(logo_size, text_w))
    box_h = round(logo_size + gap + text_h)
    box_x = round(right_x - box_w)
    box_y = round(bottom_y - box_h)
    try:
        if LOGO_B64:
            logo = Image.open(BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
            logo.thumbnail((logo_size, logo_size), Image.LANCZOS)
            shadow, spad = _drop_shadow(logo.width, logo.height, logo.width // 2, blur=round(14 * scale), alpha=130)
            lx = box_x + round((box_w - logo.width) / 2)
            _paste(canvas, shadow, (lx - spad, box_y - spad + round(6 * scale)))
            _paste(canvas, logo, (lx, box_y))
    except Exception:
        _log.warning("could not paste logo watermark onto share card", exc_info=True)
    tx = box_x + box_w / 2 - text_w / 2
    ty = box_y + logo_size + gap + text_h / 2  # anchor="lm": y is the glyph's vertical center, not its top
    _draw_tracked_halo(draw, (tx, ty), text, text_font, _FG_DIM, tracking=3)


def _draw_status_suffixed(draw, xy, main_text: str, status: tuple[str, bool] | None, font, main_color) -> None:
    """The subtitle row's own draw call: `main_text` (normal case, the
    title lines' own dark-stroke halo) in `main_color`, then — if `status`
    is set — a dim " · " separator followed by `status[0]` colored
    green/red (ended = red). Used by the season card's show-name subtitle,
    which appends the show's own airing/ended status this way."""
    x, y = xy

    def draw_seg(seg_x, text, color):
        draw.text((seg_x, y), text, font=font, fill=color, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0, 150))
        return seg_x + draw.textlength(text, font=font)

    x = draw_seg(x, main_text, main_color)
    if status:
        x = draw_seg(x, " · ", _FG_DIM)
        draw_seg(x, status[0], _RED if status[1] else _GREEN)


def _hero_card(
    api: ApiClient,
    *,
    backdrop_url: str | None,
    poster_url: str | None,
    eyebrow: str | None,
    subtitle: str | None = None,
    subtitle_status: tuple[str, bool] | None = None,
    title: str,
    meta_lines: list[tuple[str, tuple[int, int, int]]],
    show_badge: bool,
    rating: int | float | None,
    rating_source: str | None,
    out_prefix: str,
    title_max_lines: int = 2,
) -> Path:
    """Shared shape for title/episode/season cards: full-bleed backdrop (or
    episode still) behind a bottom scrim, a top-left poster tile, the grade
    badge top-right, and eyebrow/subtitle/title/meta bottom-left — the same
    layout as home_view.py's `render_hero_card` (backdrop art, corner
    poster, status pill, title/meta over the gradient), so a shared card
    reads as the same component the app already shows on its own home
    screen rather than a lookalike design. Titles always wrap to fit rather
    than truncating early — see `title_max_lines`.

    `eyebrow` is always a short, fixed category word ("TV SHOW", "EPISODE",
    "SEASON") — small, tracked, uppercase, accent-colored, the same on
    every card of a given kind. It used to also carry a proper name (an
    episode card's own show, a season's show) at the same small tracked
    size; that read wrong once looked at side by side — a real title
    deserves to be legible at a glance, not squeezed into a caption-sized
    all-caps label built for a two-word category tag. `subtitle` is that
    proper name instead: its own row, bigger, normal case, no tracking,
    sitting between the eyebrow and the title. `subtitle_status` optionally
    colors a status fact ("Airing"/"Ended") appended after it, green/red,
    the same way `meta_lines` colors its own status fact — for the season
    card's show-level status riding next to the show name. Both eyebrow and
    subtitle are optional and independent; a card with neither skips
    straight to the title.

    `meta_lines` is `(text, color)` pairs, one fact per line (release date,
    season+episode count, ongoing/ended status) rather than joined into one
    "·"-separated paragraph — each fact stays independently scannable
    instead of running together once there are
    three or four of them, and the caller picks the color per fact (e.g.
    the app's own green/red accents for ongoing vs. ended).
    """
    Image, ImageDraw, _, _ = _pil()
    canvas = _backdrop_layer(api, backdrop_url, _CARD_W, _CARD_H)
    canvas = _bottom_scrim(canvas, _CARD_W, _CARD_H)

    margin = 80
    draw = ImageDraw.Draw(canvas)
    tx = margin
    bottom = _CARD_H - margin
    # leaves room for the branding mark sitting in the same bottom-right
    # corner, so a long eyebrow/subtitle/meta line (always the bottom-most
    # text) can't run underneath it
    content_w = _CARD_W - 2 * margin - 260
    # the title itself sits above the eyebrow/subtitle/meta lines whenever
    # there's at least one (true for every hero-card caller today), well
    # clear of the branding mark's row — so it can claim back most of that
    # reserve
    title_content_w = _CARD_W - 2 * margin - 150

    eyebrow_size = 34
    eyebrow_font = _font("extrabold", eyebrow_size)
    eyebrow_line = _wrap(draw, eyebrow.upper(), eyebrow_font, content_w, max_lines=1)[0] if eyebrow else None
    eyebrow_h = round(eyebrow_size * 1.53) if eyebrow_line else 0

    subtitle_size = 46
    subtitle_font = _font("semibold", subtitle_size)
    subtitle_status_suffix = f" · {subtitle_status[0]}" if subtitle and subtitle_status else None
    subtitle_full = f"{subtitle}{subtitle_status_suffix}" if subtitle_status_suffix else subtitle
    subtitle_line = _wrap(draw, subtitle_full, subtitle_font, content_w, max_lines=1)[0] if subtitle_full else None
    subtitle_h = round(subtitle_size * 1.45) if subtitle_line else 0

    title_font = _font("extrabold", 76)
    lines = _wrap(draw, title, title_font, title_content_w, max_lines=title_max_lines)
    meta_font = _font("regular", 38)
    # one fact per line: each already-complete fact (`"5 seasons · 62
    # episodes"`, `"Ended (2013)"`, ...) only gets wrapped if it alone is
    # too wide for the card, never merged onto a shared line with another.
    fact_lines = [
        (_wrap(draw, text, meta_font, content_w, max_lines=1)[0], color) for text, color in meta_lines if text
    ]

    ty = bottom - len(fact_lines) * 48 - len(lines) * 92 - subtitle_h - eyebrow_h

    # The poster is sized off the text stack actually measured above (not a
    # fixed worst-case guess) — an episode card, which carries far fewer
    # meta lines than a show/film card, gets to use most of that freed-up
    # height instead of sitting at the same size regardless of how much room
    # is really spare. `_POSTER_GAP` keeps a little breathing room above the
    # text; `_POSTER_H_MIN/MAX` keep the poster from ever going degenerately
    # small (a maxed-out worst case) or implausibly huge (an almost-empty
    # text stack).
    poster_r = 28
    poster_h = max(_POSTER_H_MIN, min(_POSTER_H_MAX, ty - margin - _POSTER_GAP))
    poster_w = min(_POSTER_W_MAX, round(poster_h * 2 / 3))
    poster_h = round(poster_w * 3 / 2)
    poster_x = margin
    poster_y = margin

    shadow, spad = _drop_shadow(poster_w, poster_h, poster_r, blur=38, alpha=150)
    _paste(canvas, shadow, (poster_x - spad, poster_y - spad + 14))
    _paste(canvas, _poster_tile(api, poster_url, poster_w, poster_h, poster_r), (poster_x, poster_y))

    if show_badge:
        # badge is always drawn (filled or empty state) — an unrated title
        # still gets it in its usual spot rather than the row losing an
        # element. Anchored to the actual top-right corner (margin, margin)
        # now that it's a right-sized pill rather than a big circle that
        # needed centring in the middle of that corner's real estate. Not
        # constrained by the text stack (opposite corner, well clear of it
        # vertically), so it gets the same bump regardless of card type.
        _grade_badge(canvas, _CARD_W - margin, margin, rating, rating_source, r=_BADGE_R)

    if eyebrow_line:
        _draw_tracked_halo(draw, (tx, ty + eyebrow_h / 2), eyebrow_line, eyebrow_font, _ACCENT, tracking=3)
        ty += eyebrow_h
    if subtitle_line:
        sy = ty + subtitle_h / 2
        main_line, status = subtitle_line, None
        if subtitle_status_suffix and subtitle_line.endswith(subtitle_status_suffix):
            main_line = subtitle_line[: -len(subtitle_status_suffix)]
            status = subtitle_status
        _draw_status_suffixed(draw, (tx, sy), main_line, status, subtitle_font, _FG)
        ty += subtitle_h
    for line in lines:
        draw.text((tx, ty), line, font=title_font, fill=_FG, anchor="lt", stroke_width=3, stroke_fill=(0, 0, 0, 150))
        ty += 92
    for text, color in fact_lines:
        draw.text((tx, ty), text, font=meta_font, fill=color, anchor="lt", stroke_width=2, stroke_fill=(0, 0, 0, 130))
        ty += 48

    _branding_mark(canvas, _CARD_W - margin, _CARD_H - margin)

    out = _new_card_path(out_prefix)
    canvas.convert("RGB").save(out, "PNG")
    return out


def _status_colored_meta(
    lead_lines: list[str], extra: list[str], status_color: tuple[int, int, int] | None
) -> list[tuple[str, tuple[int, int, int]]]:
    """One dim `(fact, color)` pair per `lead_lines` entry, each its own
    line, followed by one per `extra` fact — dim, except the last one when
    `status_color` is given. The status fact (`show_facts()`/
    `show_status_fact()`'s ongoing/ended fact for build_title_card,
    `season_run_fact()`'s aired/airing/unaired fact for build_season_card)
    is always appended last when there is one, so callers resolve it to a
    color themselves (red/green for the show's binary ended/ongoing;
    green-only-when-"airing" for a season's three-way aired/airing/unaired,
    since neither "aired" nor "unaired" is bad news the way a cancelled show
    is) rather than this shared helper guessing at a boolean. Shared by
    build_title_card and build_season_card so the two never drift apart on
    the "one fact per line, status fact last" layout rule."""
    meta_lines: list[tuple[str, tuple[int, int, int]]] = [(line, _FG_DIM) for line in lead_lines if line]
    for i, fact in enumerate(extra):
        is_status_fact = status_color is not None and i == len(extra) - 1
        meta_lines.append((fact, status_color if is_status_fact else _FG_DIM))
    return meta_lines


def build_title_card(
    api: ApiClient,
    *,
    title: str,
    poster_url: str | None,
    backdrop_url: str | None = None,
    year: int | str | None = None,
    air_date: str | None = None,
    rating: int | float | None = None,
    rating_source: str | None = None,
    kind: str | None = None,
    show_name: str | None = None,
    show_status: tuple[str, bool] | None = None,
    episode_label: str | None = None,
    extra_meta: list[str] | None = None,
    status_ended: bool | None = None,
    episode_status_kind: str | None = None,
) -> Path:
    """Title/episode share card — see `_hero_card`. Grade badge is Renar's
    community average, falling back to TMDB, never the viewer's own
    personal rating. Shared by the title page, the episode page (passing
    `episode_label`, `air_date`, `show_name`, `show_status` and
    `extra_meta`/`episode_status_kind`), and library cards.

    `rating`/`rating_source` and `extra_meta` (season/episode count,
    ongoing/ended status + end year for the title page — see
    `media_labels.show_facts`; just the episode's own aired/unaired fact for
    an episode card — see `media_labels.episode_air_status_fact`) are
    pre-resolved by the caller: this module has no access to the
    ratings-aggregation or show-facts logic that live in title_view.py.
    `extra_meta`'s last line is colored by whichever one of `status_ended`/
    `episode_status_kind` the caller passes (never both — a title/library
    card passes `status_ended`, an episode card passes
    `episode_status_kind`): `status_ended` (None for a film, or when the
    show status is unknown) is green when still going, red once
    ended/canceled — the same semantic pairing status dots use elsewhere in
    the app. `episode_status_kind` (`"aired"`/`"unaired"`/None) is never
    red — an unaired episode isn't bad news either, just not here yet — so
    `"aired"` gets green (there's something to watch) and `"unaired"` gets
    `_BLUE` (on the calendar, not red/bad, but not "watch it now" either),
    same reasoning as `build_season_card`'s own `season_status_kind`.
    `kind` ("Film"/"TV Show"/"Episode") is the card's small eyebrow label —
    see `_hero_card`.
    `show_name` is only set for an episode card: the show it belongs to, as
    `_hero_card`'s bigger `subtitle` row rather than squeezed into the
    eyebrow's small tracked caption style a proper name never fit well in.
    `show_status` (only set for an episode card — `(status_text, ended)`,
    see `media_labels.show_status_fact`) appends the show's own
    airing/ended status after `show_name`, colored green/red, the same way
    the season card's own `show_status` does next to its show-name
    subtitle — so a viewer who only ever sees the shared image, never the
    app, can tell at a glance whether the series is still going.
    """
    lead_lines = [str(bit) for bit in (air_date or year,) if bit]
    extra = [str(bit) for bit in (extra_meta or []) if bit]
    # The episode tag ("3×01") leads the title itself, same line, rather
    # than sitting as its own fact line below — it identifies which episode
    # this is before the reader even gets to its name.
    display_title = f"{episode_label} · {title}" if episode_label else title
    if status_ended is not None:
        status_color = _RED if status_ended else _GREEN
    elif episode_status_kind is not None:
        status_color = _GREEN if episode_status_kind == "aired" else _BLUE
    else:
        status_color = None
    return _hero_card(
        api,
        backdrop_url=backdrop_url,
        poster_url=poster_url,
        eyebrow=kind,
        subtitle=show_name,
        subtitle_status=show_status,
        title=display_title,
        meta_lines=_status_colored_meta(lead_lines, extra, status_color),
        show_badge=True,
        rating=rating,
        rating_source=rating_source,
        out_prefix="title",
        title_max_lines=2,
    )


def build_season_card(
    api: ApiClient,
    *,
    season_label: str,
    show_title: str,
    season_title: str,
    meta: str | None = None,
    backdrop_url: str | None = None,
    poster_url: str | None = None,
    extra_meta: list[str] | None = None,
    season_status_kind: str | None = None,
    show_status: tuple[str, bool] | None = None,
    rating: int | None = None,
) -> Path:
    """Season share card — see `_hero_card`. Backdrop is the show's own
    (seasons have no backdrop of their own), poster is the season poster
    falling back to the show poster (the caller resolves that fallback —
    TMDB doesn't expose a season poster to this app today, see
    TODO.md). `season_label` (the caller's already-translated
    "Season") is the card's small eyebrow category label; `show_title` is
    the bigger `subtitle` row right below it, with `show_status`
    (`(status_text, ended)` — see `media_labels.show_status_fact`)
    appended after it, colored green/red — so a season card identifies
    both which show it belongs to and whether that show is still airing,
    the show's own name legible at the same weight a proper name gets on
    every other card instead of squeezed into a small tracked caption.

    `extra_meta`/`season_status_kind` (this *season's* own first–last
    air-date span and its own `"unaired"`/`"airing"`/`"aired"` status,
    judged off its own episodes — see `media_labels.season_run_fact`,
    deliberately not the show-wide `show_years_fact`/`show_status_fact`
    build_title_card uses, since a season can be long over while the show
    itself is still listed as ongoing between seasons) are appended after
    `meta` (the season's own episode count). Unlike the show's own binary
    ended/ongoing fact, a season is never colored red here — neither
    "aired" nor "unaired" is bad news the way a cancelled show is. All three
    states get their own distinct color so they read apart at a glance, not
    just by the text: `"airing"` (still mid-run, something's still coming)
    gets green, matching `episode_status_kind`'s own "aired" highlight;
    `"unaired"` (hasn't started yet) gets `_BLUE`, matching
    `episode_status_kind`'s own "unaired"; `"aired"` (fully out, nothing
    left coming) gets `_AQUA` rather than green or the plain dim color —
    green stays reserved for "airing" alone (the actual anticipation
    state), so a fully-aired season can't be mistaken for a still-airing
    one by color.

    `rating` is the viewer's own grade for the season (season_ratings in
    the backend), the only season-level grade there is: Renar keeps no
    community average per season and TMDB none this app reads. The badge
    carries no source mark for it (the Renar and TMDB marks mean those
    sources' averages) and is left out entirely while the season is
    ungraded, rather than faked from the episodes' grades.
    """
    extra = [str(bit) for bit in (extra_meta or []) if bit]
    status_color = {"unaired": _BLUE, "airing": _GREEN, "aired": _AQUA}.get(season_status_kind)
    return _hero_card(
        api,
        backdrop_url=backdrop_url,
        poster_url=poster_url,
        eyebrow=season_label,
        subtitle=show_title,
        subtitle_status=show_status,
        title=season_title,
        meta_lines=_status_colored_meta([meta] if meta else [], extra, status_color),
        show_badge=rating is not None,
        rating=rating,
        rating_source=None,
        out_prefix="season",
    )


# ---------- episode-grade grid card ----------

# An ungraded (or unwatched) episode: a filled cell the same size and shape
# as a graded one, just colorless — never omitted and never an outline, so
# the grid keeps its shape and a gap reads as "no grade", not "no episode".
_GRID_EMPTY = (88, 82, 76)
_GRID_CELL_MAX = 96  # a short show doesn't blow its few cells up to poster size
_GRID_NUMBER_MIN_CELL = 30  # below this a two-digit grade is no longer legible


def grid_cell_size(columns: int, rows: int, area_w: int, area_h: int) -> tuple[int, int]:
    """(cell, gap) in pixels for a `columns` x `rows` grid of square cells
    that fits `area_w` x `area_h`: as big as fits, never over
    _GRID_CELL_MAX, with a gap of about an eighth of a cell (at least 2px)."""
    if columns <= 0 or rows <= 0:
        return 0, 0
    # cell + gap = pitch; gap = pitch / 9 keeps the 1:8 gap:cell ratio
    pitch = min((area_w + area_w / (9 * columns)) / columns, (area_h + area_h / (9 * rows)) / rows)
    cell = min(_GRID_CELL_MAX, int(pitch * 8 / 9))
    gap = max(2, round(cell / 8))
    # the rounding above can overshoot by a pixel or two on a tight grid
    while cell > 1 and (columns * cell + (columns - 1) * gap > area_w or rows * cell + (rows - 1) * gap > area_h):
        cell -= 1
        gap = max(2, round(cell / 8))
    return cell, gap


def _grid_cell(size: int, value: int | float | None):
    """One square cell: score-colored (rainbow at 100, grey when ungraded),
    with the grade on it when the cell is big enough to read. Drawn at 4x
    and downsampled so the rounded corners don't stair-step."""
    Image, ImageDraw, _, _ = _pil()
    SS = 4
    big = size * SS
    v = None if value is None else max(0, min(100, round(float(value))))
    if v == 100:
        fill = Image.new("RGB", (len(_RAINBOW), 1))
        fill.putdata(_RAINBOW)
        fill = fill.resize((big, big), Image.BILINEAR).convert("RGBA")
        text_base = (255, 235, 59)  # the gradient's light middle: dark digits read on all of it
    else:
        color = _GRID_EMPTY if v is None else _score_color(v)
        fill = Image.new("RGBA", (big, big), (*color, 255))
        text_base = color
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big, big), radius=round(big * 0.2), fill=255)
    fill.putalpha(mask)
    cell = fill.resize((size, size), Image.LANCZOS)
    if v is not None and size >= _GRID_NUMBER_MIN_CELL:
        font = _font("extrabold", max(12, round(size * (0.36 if v == 100 else 0.44))))
        ImageDraw.Draw(cell).text((size / 2, size / 2), str(v), font=font, fill=_text_on(text_base), anchor="mm")
    return cell


def build_episode_grid_card(
    api: ApiClient,
    *,
    show_title: str,
    seasons: list[tuple[int, list[int | float | None]]],
    kind: str | None = None,
    source_label: str | None = None,
    poster_url: str | None = None,
    backdrop_url: str | None = None,
) -> Path:
    """Whole-show episode-grade card: one column per season, one cell per
    episode going down the column, each cell colored by its grade's tier
    (the same bands as every rating chip in the app, Tyrian purple at 99,
    a rainbow at 100) with the grade number on it.

    `seasons` is `(season number, grades in episode order)` per season, a
    grade being None for an episode with no grade from the chosen source
    (unwatched, unrated, or not rated by anyone yet): those are grey cells.
    Which grades these are (the viewer's own, Renar's average or TMDB's) is
    the caller's choice; `source_label` names it on the card, since unlike
    the single-badge cards there is no room for a source mark per cell.

    The show's poster and name sit in a left column; the grid takes the
    rest, scaled to fit whatever the show's shape is. On a very long show
    the cells get small: under _GRID_NUMBER_MIN_CELL pixels the numbers are
    dropped and the colors alone carry the card, rather than printing
    digits nobody can read.
    """
    Image, ImageDraw, _, _ = _pil()
    canvas = _backdrop_layer(api, backdrop_url, _CARD_W, _CARD_H)
    # a flat dark veil, not the hero card's bottom gradient: the grid covers
    # the whole frame, so every part of it needs the same contrast
    canvas = Image.alpha_composite(canvas, Image.new("RGBA", canvas.size, (20, 20, 20, 205)))
    draw = ImageDraw.Draw(canvas)
    margin = 80
    side_w = 520  # poster + titles column

    ty = margin
    if kind:
        eyebrow_font = _font("extrabold", 34)
        line = _wrap(draw, kind.upper(), eyebrow_font, side_w, max_lines=2)
        for text in line:
            _draw_tracked_halo(draw, (margin, ty + 26), text, eyebrow_font, _ACCENT, tracking=3)
            ty += 52
        ty += 14  # clear of the title's ascenders
    title_font = _font("extrabold", 64)
    for text in _wrap(draw, show_title, title_font, side_w, max_lines=3):
        draw.text(
            (margin, ty), text, font=title_font, fill=_FG, anchor="lt", stroke_width=3, stroke_fill=(0, 0, 0, 150)
        )
        ty += 78
    if source_label:
        source_font = _font("regular", 38)
        for text in _wrap(draw, source_label, source_font, side_w, max_lines=2):
            draw.text(
                (margin, ty + 8),
                text,
                font=source_font,
                fill=_FG_DIM,
                anchor="lt",
                stroke_width=2,
                stroke_fill=(0, 0, 0, 130),
            )
            ty += 50

    poster_h = min(_CARD_H - margin - (ty + 40), 600)
    if poster_h >= 240:
        poster_w = round(poster_h * 2 / 3)
        shadow, pad = _drop_shadow(poster_w, poster_h, 28)
        _paste(canvas, shadow, (margin - pad, _CARD_H - margin - poster_h - pad + 10))
        _paste(canvas, _poster_tile(api, poster_url, poster_w, poster_h, 28), (margin, _CARD_H - margin - poster_h))

    # grid area: right of the side column, above the branding mark's row
    header_h = 54  # the season numbers above the columns
    area_x = margin + side_w + 60
    area_y = margin + header_h
    area_w = _CARD_W - margin - area_x
    area_h = _CARD_H - margin - 150 - area_y
    columns = len(seasons)
    rows = max((len(grades) for _number, grades in seasons), default=0)
    cell, gap = grid_cell_size(columns, rows, area_w, area_h)
    if cell > 0:
        grid_w = columns * cell + (columns - 1) * gap
        x0 = area_x + (area_w - grid_w) // 2
        label_font = _font("semibold", max(14, min(34, round(cell * 0.5))))
        # season numbers thin out when the columns are too narrow for them
        label_every = 1 if cell >= _GRID_NUMBER_MIN_CELL else max(1, round(_GRID_NUMBER_MIN_CELL * 1.6 / (cell + gap)))
        cells: dict[int | None, object] = {}
        for column, (number, grades) in enumerate(seasons):
            x = x0 + column * (cell + gap)
            if column % label_every == 0:
                draw.text(
                    (x + cell / 2, area_y - 14),
                    str(number),
                    font=label_font,
                    fill=_FG_DIM,
                    anchor="mb",
                    stroke_width=2,
                    stroke_fill=(0, 0, 0, 130),
                )
            for row, grade in enumerate(grades):
                key = None if grade is None else max(0, min(100, round(float(grade))))
                if key not in cells:
                    cells[key] = _grid_cell(cell, key)
                _paste(canvas, cells[key], (x, area_y + row * (cell + gap)))

    _branding_mark(canvas, _CARD_W - margin, _CARD_H - margin)
    out = _new_card_path("grid")
    canvas.convert("RGB").save(out, "PNG")
    return out


def _draw_avatar(
    canvas, api: ApiClient, avatar_url: str | None, author_name: str, cx: int, cy: int, r: int, ring_color: str | None
) -> None:
    """Drawn supersampled and downsampled with LANCZOS — like every other
    circular/rounded element on this card (`_grade_badge`, `_mini_grade_pill`,
    `_poster_tile`'s own corners). At this card's ~50px avatar radius,
    Pillow's plain `ellipse()` mask and ring outline rasterize with a visibly
    jagged stair-step edge; fetching the source photo at the supersampled box
    too (not just the mask) also gives `_fetch_cover`'s own LANCZOS resize
    more room, so the photo itself reads sharper, not just the edge."""
    Image, ImageDraw, _, _ = _pil()
    SS = 4
    d = 2 * r
    ds, rs = d * SS, r * SS
    disc = Image.new("RGBA", (ds, ds), (0, 0, 0, 0))
    dd = ImageDraw.Draw(disc)
    photo = _fetch_cover(api, avatar_url, (ds, ds)) if avatar_url else None
    if photo is not None:
        mask = Image.new("L", (ds, ds), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, ds, ds), fill=255)
        circ = photo.convert("RGBA")
        circ.putalpha(mask)
        disc.alpha_composite(circ)
    else:
        dd.ellipse((0, 0, ds, ds), fill=_ACCENT)
        dd.text(
            (rs, rs), (author_name or "?")[0].upper(), font=_font("extrabold", round(rs * 0.9)), fill=_BG, anchor="mm"
        )
    if ring_color:
        if needs_halo(ring_color):  # it could vanish into this card's own dark
            dd.ellipse((0, 0, ds, ds), outline=(*_FG, 255), width=SS)
        dd.ellipse((SS, SS, ds - SS, ds - SS), outline=(*_hex_to_rgb(ring_color), 255), width=SS * 3)
    disc = disc.resize((d, d), Image.LANCZOS)
    _paste(canvas, disc, (round(cx - r), round(cy - r)))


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


def _draw_badge_glyph(canvas, cx: float, cy: float, r: float, kind: str) -> None:
    """Redraw of the real premium/verified badge artwork (branding's
    badge_premium.svg / badge_verified.svg — see branding.badge_icon), since
    this module only has Pillow and no SVG rasterizer to paste the assets
    themselves. `r` is the glyph's target radius; source coordinates are
    scaled and recentered to fit it. Drawn onto its own 4x-supersampled tile
    (not straight onto `canvas`'s own draw, the way this used to work) and
    downsampled with LANCZOS before compositing — at this badge's real ~11px
    radius the crown's studs/gem and the seal's 12-point scallop are made of
    small enough shapes that native-resolution rendering stair-stepped
    visibly."""
    Image, ImageDraw, _, _ = _pil()
    SS = 4
    pad = round(r * SS * 0.3)
    d = round(2 * r * SS) + 2 * pad
    layer = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    lcx = lcy = d / 2
    scale = (2 * r * SS) / _BADGE_SVG_SPAN
    if kind == "premium":
        ox, oy = _PREMIUM_CENTER

        def pt(x, y):
            return (lcx + (x - ox) * scale, lcy + (y - oy) * scale)

        for (sx, sy), rad in _PREMIUM_STUDS:
            px, py = pt(sx, sy)
            rr = rad * scale
            draw.ellipse((px - rr, py - rr, px + rr, py + rr), fill=_PREMIUM_COLOR)
        draw.polygon([pt(x, y) for x, y in _PREMIUM_CROWN], fill=_PREMIUM_COLOR)
        x0, y0, x1, y1 = _PREMIUM_BASE
        p0, p1 = pt(x0, y0), pt(x1, y1)
        draw.rounded_rectangle((p0[0], p0[1], p1[0], p1[1]), radius=max(1.0, (p1[1] - p0[1]) / 2), fill=_PREMIUM_COLOR)
        draw.polygon([pt(x, y) for x, y in _PREMIUM_GEM], fill=_PREMIUM_GEM_COLOR)
    else:
        ox, oy = _VERIFIED_CENTER

        def pt(x, y):
            return (lcx + (x - ox) * scale, lcy + (y - oy) * scale)

        draw.polygon([pt(x, y) for x, y in _VERIFIED_SEAL], fill=_VERIFIED_COLOR)
        check = [pt(x, y) for x, y in _VERIFIED_CHECK]
        width = max(2, round(r * SS * 0.26))
        draw.line(check, fill=(255, 255, 255), width=width, joint="curve")
        for p in check:
            rr = width / 2
            draw.ellipse((p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr), fill=(255, 255, 255))
    down = layer.resize((round(d / SS), round(d / SS)), Image.LANCZOS)
    _paste(canvas, down, (round(cx - down.width / 2), round(cy - down.height / 2)))


def _mini_grade_pill(canvas, draw, right_x: float, cy: float, value: int, r: float = 36) -> float:
    """Small score-banded capsule for a commenter's own personal grade (not
    TMDB's, not Renar's community average — the same 1-100 rating the app's
    own rating widgets show as "your rating") — the comment card's inline
    equivalent of `_grade_badge`'s big per-card pill. Not just the same
    colors but the actual same shape: identical pad_x/pad_y/font-size
    formulas driven off `r` (a smaller one here), so this reads as a
    smaller instance of the very same badge rather than a differently-
    proportioned lookalike — an earlier version used fixed, unrelated
    padding constants that came out visibly flatter/more elongated than
    every other card's own grade pill. `right_x` is the pill's own right
    edge (it grows leftward, like `_grade_badge`'s), anchored to a
    vertical center (`cy`) instead of `_grade_badge`'s top edge since this
    sits inline in the author row rather than pinned to a card corner.
    Returns the pill's width so callers can lay out further elements to
    its left."""
    Image, ImageDraw, _, _ = _pil()
    SS = 4
    v = max(0, min(100, round(value)))
    text = str(v)
    font = _font("extrabold", max(18, round(r * 0.6)))
    tb = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = r * 0.4, r * 0.34
    pill_w = text_w + 2 * pad_x
    pill_h = text_h + 2 * pad_y

    chip_alpha = 140
    box = (0, 0, round(pill_w * SS), round(pill_h * SS))
    layer = Image.new("RGBA", box[2:], (0, 0, 0, 0))
    if v == 100:
        n = len(_RAINBOW) - 1
        pixels = []
        for x in range(box[2]):
            t = (x / max(1, box[2] - 1)) * n
            i = min(int(t), n - 1)
            c0, c1 = _RAINBOW[i], _RAINBOW[i + 1]
            pixels.append(tuple(round(c0[k] + (c1[k] - c0[k]) * (t - i)) for k in range(3)))
        grad = Image.new("RGB", (box[2], 1))
        grad.putdata(pixels)
        grad = grad.resize((box[2], box[3])).convert("RGBA")
        mask = Image.new("L", box[2:], 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=box[3] / 2, fill=chip_alpha)
        grad.putalpha(mask)
        layer.alpha_composite(grad)
        color = _RAINBOW[3]  # for text contrast only — green-ish, cream reads fine
    else:
        color = _score_color(v)
        alpha = 242 if color == _TYRIAN_PURPLE else chip_alpha
        ImageDraw.Draw(layer).rounded_rectangle(box, radius=box[3] / 2, fill=(*color, alpha))
    layer = layer.resize((round(pill_w), round(pill_h)), Image.LANCZOS)
    _paste(canvas, layer, (round(right_x - pill_w), round(cy - pill_h / 2)))
    draw.text((right_x - pill_w / 2, round(cy)), text, font=font, fill=_text_on(color), anchor="mm")
    return pill_w


def _draw_seen_glyph(canvas, cx: float, cy: float, r: float = 10) -> None:
    """A plain filled circle + checkmark marking "the commenter has seen
    this" — deliberately not `_draw_badge_glyph`'s scalloped verified-seal
    shape (that's the account's own verified badge; reusing it here would
    read as the comment itself being verified) and colored `_GREEN` rather
    than `_VERIFIED_COLOR`'s blue for the same reason. Drawn supersampled
    like `_draw_badge_glyph`, for the same reason: at this ~10-16px radius
    the plain `ellipse()` circle and checkmark stroke stair-step visibly at
    native resolution."""
    Image, ImageDraw, _, _ = _pil()
    SS = 4
    pad = round(r * SS * 0.3)
    d = round(2 * r * SS) + 2 * pad
    layer = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    lcx = lcy = d / 2
    rs = r * SS
    draw.ellipse((lcx - rs, lcy - rs, lcx + rs, lcy + rs), fill=_GREEN)
    scale = rs / 11
    ox, oy = _VERIFIED_CENTER
    check = [(lcx + (x - ox) * scale, lcy + (y - oy) * scale) for x, y in _VERIFIED_CHECK]
    width = max(2, round(rs * 0.3))
    draw.line(check, fill=(255, 255, 255), width=width, joint="curve")
    for p in check:
        rr = width / 2
        draw.ellipse((p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr), fill=(255, 255, 255))
    down = layer.resize((round(d / SS), round(d / SS)), Image.LANCZOS)
    _paste(canvas, down, (round(cx - down.width / 2), round(cy - down.height / 2)))


def _reaction_pill(canvas, draw, x: float, cy: float, direction: str, count: int, scale: float = 1.0) -> float:
    """Like/dislike as a triangle + count, drawn straight onto the card —
    no separate tinted chip floating over the background behind it (an
    earlier version composited the triangle into its own translucent
    rounded-rect layer, pasted under a count drawn independently on the
    canvas; the two never quite read as one mark). `cy` is the shared
    vertical center both the triangle and the count text are drawn against,
    so the arrow tip/base and the digits align on the same line instead of
    each being centered in its own separate box."""
    Image, ImageDraw, _, _ = _pil()
    font = _font("medium", round(16 * scale))
    tri_w, tri_half = 15 * scale, 7 * scale
    # Triangle drawn on its own 4x-supersampled tile and downsampled with
    # LANCZOS — at this ~15-24px size a plain `polygon()` triangle's angled
    # edges stair-step visibly (the count text next to it is already
    # anti-aliased by Pillow's own text rendering, so only the shape needs
    # this treatment).
    SS = 4
    tw, th = round(tri_w * SS), round(2 * tri_half * SS)
    tri_layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    tri_draw = ImageDraw.Draw(tri_layer)
    if direction == "up":
        tri_draw.polygon([(0, th), (tw, th), (tw / 2, 0)], fill=_FG)
    else:
        tri_draw.polygon([(0, 0), (tw, 0), (tw / 2, th)], fill=_FG)
    tri_layer = tri_layer.resize((round(tri_w), round(2 * tri_half)), Image.LANCZOS)
    _paste(canvas, tri_layer, (round(x), round(cy - tri_half)))
    text = str(count or 0)
    text_x = x + tri_w + 10 * scale
    draw.text((text_x, cy), text, font=font, fill=_FG, anchor="lm")
    return text_x - x + draw.textlength(text, font=font)


def build_comment_card(
    api: ApiClient,
    *,
    title: str,
    poster_url: str | None,
    comment_text: str,
    author_name: str,
    author_avatar: str | None = None,
    author_ring_color: str | None = None,
    author_name_color: str | None = None,
    author_badge: str | None = None,
    author_seen: bool = False,
    author_rating: int | None = None,
    created_at: str | None = None,
    likes: int = 0,
    dislikes: int = 0,
    kind: str | None = None,
    show_title: str | None = None,
    episode_label: str | None = None,
) -> Path:
    """Just the comment card itself, full quality, no surrounding backdrop —
    an earlier version sat the sheet over a blurred/dimmed poster on a fixed
    1080x1080 canvas; that background never carried any information of its
    own, so the canvas is now sized to the card exactly (plus room for its
    drop shadow) instead of wasting most of the image on empty dimmed space.

    Header leads with the show/film poster (never an episode still — a
    still is 16:9 art forced into this card's 2:3 tile and read soft and
    smeared; the show's own poster is what the poster tile everywhere else
    in the app, including `_hero_card`, already uses) next to text styled
    exactly like `_hero_card`'s own eyebrow/subtitle/title stack: a small
    tracked accent-colored `kind` eyebrow ("Film"/"TV Show"/"TV Show ·
    Episode"), then — only for an episode comment — `show_title` as the
    subtitle, then the big title line (`"{episode_label} · {title}"` for an
    episode, just `title` otherwise). `show_title`/`episode_label` are only
    set for an episode comment (see comments_widget.build_comments) —
    `title` alone is the episode's own name there, not the show.

    Author row: avatar ring, name, the real premium/verified badge artwork
    (see `_draw_badge_glyph`), then — right-aligned — a "seen" glyph if
    `author_seen` (the commenter has actually watched this title/episode,
    not just rated it sight-unseen), and `author_rating` as a small score-
    banded pill if the commenter graded it — their own personal rating,
    never TMDB's or Renar's community average. `created_at` (when *this
    comment* was posted) sits apart from those watch stats — its own line
    under the quote, not crowded onto the already-busy author row.

    Quote and reactions follow with more breathing room than the original
    cramped version. Footer is `_branding_mark` at a reduced scale — the
    same bottom-right logo-over-wordmark mark the title/episode/season cards
    end on, not a separate inline footer style of this card's own.

    Every dimension below is `_S`-scaled: the original 900px-wide layout
    read visibly softer than the 2160-wide title/episode/season cards once
    actually viewed full-size (poster tile, avatar, and type all short on
    pixels) — scaling the whole card up closes that gap without changing
    its proportions, since every helper this draws with (`_mini_grade_pill`,
    `_reaction_pill`, `_draw_badge_glyph`, `_draw_seen_glyph`,
    `_branding_mark`) takes its own size/radius/scale from here too."""
    Image, ImageDraw, _, _ = _pil()

    _S = 1.6

    def s(px: float) -> int:
        return round(px * _S)

    # No margin at all: the canvas is exactly the card's own size, so the
    # export is the card itself — one flat background, no empty border
    # field around it. The drop shadow's soft outer edge gets clipped at
    # the canvas bounds as a result; that reads as part of the card's own
    # edge rather than a visible cutoff, since the shadow and the canvas
    # fill (_BG_RGBA) are the same near-black tone.
    radius = s(32)
    panel_w = s(900)
    pad = s(48)

    eyebrow_font = _font("extrabold", s(15))
    subtitle_font = _font("semibold", s(20))
    title_font = _font("extrabold", s(30))
    meta_font = _font("medium", s(18))
    author_font = _font("semibold", s(24))
    quote_font = _font("semibold", s(38))

    measure = Image.new("RGBA", (1, 1))
    measure_draw = ImageDraw.Draw(measure)
    quote_lines = _wrap(measure_draw, comment_text, quote_font, panel_w - 2 * pad, max_lines=7)

    # Bigger than a plain list-row thumbnail and given its own drop shadow
    # (the same treatment _hero_card gives its poster tile) so this reads as
    # a mini hero, not a plain list row.
    thumb_w, thumb_h = s(96), s(144)
    thumb_r = s(14)
    header_text_w = panel_w - 2 * pad - thumb_w - s(24)
    eyebrow_line = (
        _wrap(measure_draw, (kind or "").upper(), eyebrow_font, header_text_w, max_lines=1)[0] if kind else None
    )
    subtitle_line = (
        _wrap(measure_draw, show_title, subtitle_font, header_text_w, max_lines=1)[0]
        if episode_label and show_title
        else None
    )
    display_title = f"{episode_label} · {title}" if episode_label else title
    title_line = _wrap(measure_draw, display_title, title_font, header_text_w, max_lines=2)

    avatar_r = s(32)
    eyebrow_h = s(22) if eyebrow_line else 0
    eyebrow_gap = s(10) if eyebrow_line else 0
    subtitle_h = s(28) if subtitle_line else 0
    subtitle_gap = s(6) if subtitle_line else 0
    title_line_h = s(38)
    title_h = len(title_line) * title_line_h
    text_stack_h = eyebrow_h + eyebrow_gap + subtitle_h + subtitle_gap + title_h
    header_h = max(thumb_h, text_stack_h)
    divider_gap = s(28)
    author_row_h = 2 * avatar_r
    quote_gap = s(36)  # more separated from the author row, so the quote breathes
    quote_mark_h = s(40)  # more air between the opening-quote glyph and the text under it
    quote_line_h = s(48)
    quote_h = quote_mark_h + len(quote_lines) * quote_line_h
    # date's own line under the quote, only reserved when there is one
    date_gap = s(16)
    date_line_h = s(30)
    date_block_h = (date_gap + date_line_h) if created_at else 0
    reactions_gap = s(32)
    reactions_h = s(34)
    brand_scale = 0.55 * _S
    branding_h = round((88 + 12 + 30) * brand_scale)  # _branding_mark's own box_h formula, at brand_scale
    bottom_band_h = max(reactions_h, branding_h)
    panel_h = round(
        pad
        + header_h
        + divider_gap
        + author_row_h
        + quote_gap
        + quote_h
        + date_block_h
        + reactions_gap
        + bottom_band_h
        + pad
    )

    canvas_w, canvas_h = panel_w, panel_h
    canvas = Image.new("RGBA", (canvas_w, canvas_h), _BG_RGBA)

    panel_x = panel_y = 0
    shadow, spad = _drop_shadow(panel_w, panel_h, radius, blur=s(30), alpha=130)
    # pastes at a negative offset (shadow extends past the panel on every
    # side) — Pillow's alpha_composite clips to canvas bounds on its own,
    # so the excess simply doesn't show rather than erroring.
    _paste(canvas, shadow, (panel_x - spad, panel_y - spad + s(16)))
    _paste(canvas, _rounded_panel(panel_w, panel_h, radius), (panel_x, panel_y))

    draw = ImageDraw.Draw(canvas)
    tx = panel_x + pad
    ty = panel_y + pad

    # ---- header: show/film poster + eyebrow/subtitle/title, the same
    # visual language as _hero_card's own header ----
    thumb_shadow, thumb_spad = _drop_shadow(thumb_w, thumb_h, thumb_r, blur=s(16), alpha=140)
    _paste(canvas, thumb_shadow, (round(tx - thumb_spad), round(ty - thumb_spad + s(8))))
    _paste(canvas, _poster_tile(api, poster_url, thumb_w, thumb_h, thumb_r), (round(tx), round(ty)))

    header_text_x = tx + thumb_w + s(24)
    text_y = ty + (header_h - text_stack_h) / 2
    if eyebrow_line:
        _draw_tracked(draw, (header_text_x, text_y + eyebrow_h / 2), eyebrow_line, eyebrow_font, _ACCENT, tracking=3)
        text_y += eyebrow_h + eyebrow_gap
    if subtitle_line:
        draw.text((header_text_x, text_y + subtitle_h / 2), subtitle_line, font=subtitle_font, fill=_FG, anchor="lm")
        text_y += subtitle_h + subtitle_gap
    for line in title_line:
        draw.text((header_text_x, text_y), line, font=title_font, fill=_FG, anchor="lt")
        text_y += title_line_h
    ty += header_h + divider_gap

    draw.line([(tx, ty), (panel_x + panel_w - pad, ty)], fill=(*_FG, 25))
    ty += round(divider_gap * 0.6)

    # ---- author: avatar ring + name + the real badge artwork, plus
    # seen/rating (the commenter's own watch stats) right-aligned on the
    # same row — created_at moved to its own line below the quote instead
    # of crowding in here too ----
    avatar_cx, avatar_cy = tx + avatar_r, ty + avatar_r
    _draw_avatar(canvas, api, author_avatar, author_name, avatar_cx, avatar_cy, avatar_r, author_ring_color)

    name_x = tx + 2 * avatar_r + s(16)
    name_rgb = _hex_to_rgb(author_name_color) if author_name_color else _FG
    use_halo = bool(author_name_color) and needs_halo(author_name_color)
    draw.text(
        (name_x, avatar_cy),
        author_name,
        font=author_font,
        fill=name_rgb,
        anchor="lm",
        stroke_width=s(3) if use_halo else 0,
        # a *light* halo, matching branding._name_halo: this triggers for
        # dark/neutral name colors sitting on the card's own dark panel, so
        # a dark stroke would be invisible right where it's needed most.
        stroke_fill=(*_FG, 130) if use_halo else None,
    )
    if author_badge in ("premium", "verified"):
        # more air after the name than a badge sitting almost flush against
        # the last letter — it used to read as part of the name itself
        badge_x = name_x + draw.textlength(author_name, font=author_font) + s(26)
        _draw_badge_glyph(canvas, badge_x, avatar_cy, s(11), author_badge)

    right_cursor = panel_x + panel_w - pad
    if author_rating is not None:
        pill_w = _mini_grade_pill(canvas, draw, right_cursor, avatar_cy, author_rating, r=s(27))
        right_cursor -= pill_w + s(14)
    if author_seen:
        _draw_seen_glyph(canvas, right_cursor - s(10), avatar_cy, r=s(10))
        right_cursor -= s(20)
    ty += author_row_h + quote_gap

    # ---- oversized decorative opening quote mark, then the quote ----
    draw.text((tx - s(6), ty - s(16)), "“", font=_font("extrabold", s(82)), fill=(*_ACCENT, 150), anchor="lt")
    ty += quote_mark_h
    for line in quote_lines:
        draw.text((tx, ty), line, font=quote_font, fill=_FG, anchor="lt")
        ty += quote_line_h

    # ---- this comment's own post date, its own line right under the
    # quote — separated from the author row's watch stats above (those are
    # about the commenter's history with the title, not about this post) ----
    if created_at:
        ty += date_gap
        draw.text((tx, ty), created_at, font=meta_font, fill=_FG_DIM, anchor="lt")
        ty += date_line_h
    ty += reactions_gap

    # ---- reactions (left) + brand mark (right), same bottom band ----
    reactions_cy = ty + bottom_band_h / 2
    like_w = _reaction_pill(canvas, draw, tx, reactions_cy, "up", likes, scale=_S)
    _reaction_pill(canvas, draw, tx + like_w + s(24), reactions_cy, "down", dislikes, scale=_S)
    _branding_mark(canvas, panel_x + panel_w - pad, ty + bottom_band_h, scale=brand_scale)

    out = _new_card_path("comment")
    canvas.convert("RGB").save(out, "PNG")
    return out
