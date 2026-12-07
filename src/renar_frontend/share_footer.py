#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/12/07 17:22:55.426483

The Renar footer mark of the share cards: the logo with the RENAR wordmark stacked under it, bottom-right on every card.
"""

import base64
import logging
from dataclasses import dataclass
from io import BytesIO

from branding import LOGO_B64
from share_canvas import Shadow, _drop_shadow, _paste, _pil
from share_palette import _FG_DIM
from share_text import TextLook, _draw_tracked_halo, _font, _tracked_width

_log = logging.getLogger(__name__)


_WORDMARK = "RENAR"


@dataclass(frozen=True)
class _Footer:
    """The footer box: its left edge `x`, top edge `y`, width `w`, the logo's side `logo_size`, and the `scale` the
    whole mark is drawn at."""

    x: int
    y: int
    w: int
    logo_size: int
    scale: float


def _branding_box_h(scale: float) -> int:
    """Height of the RENAR footer mark (logo, gap, wordmark) at `scale`: the
    one formula `_branding_mark` draws with and the card layouts reserve room by."""
    return round(round(88 * scale) + round(12 * scale) + round(30 * scale))


def _paste_logo(canvas, footer: _Footer) -> None:
    """The logo centred in the footer box, with its soft drop shadow; skipped when the logo asset is missing."""
    Image, _, _, _ = _pil()
    try:
        if LOGO_B64:
            logo = Image.open(BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
            logo.thumbnail((footer.logo_size, footer.logo_size), Image.LANCZOS)
            shadow_spec = Shadow(blur=round(14 * footer.scale), alpha=130)
            shadow, spad = _drop_shadow(logo.width, logo.height, logo.width // 2, shadow=shadow_spec)
            lx = footer.x + round((footer.w - logo.width) / 2)
            _paste(canvas, shadow, (lx - spad, footer.y - spad + round(6 * footer.scale)))
            _paste(canvas, logo, (lx, footer.y))
    except Exception:
        _log.warning("could not paste logo watermark onto share card", exc_info=True)


def _branding_mark(canvas, right_x: float, bottom_y: float, *, scale: float = 1.0) -> None:
    """Renar logo, bigger, with the "RENAR" wordmark stacked *below* it
    rather than beside it — the mark leads, the name is a caption under it.
    No backing plate: legibility comes from a soft drop shadow under the logo
    and a dark halo stroke under the text, the same "stroke behind the shape"
    trick used for every other piece of overlay text on this card. Bottom-
    right, the same corner home_view.py's hero card gives its "watch next"
    action button. `scale` lets the comment card reuse this exact mark at a
    smaller size — every card ends on the same brand mark."""
    draw = _pil()[1].Draw(canvas)
    logo_size = round(88 * scale)
    text_font = _font("extrabold", max(12, round(24 * scale)))
    text_w = _tracked_width(draw, _WORDMARK, text_font, tracking=3)
    box_w = round(max(logo_size, text_w))
    box_h = _branding_box_h(scale)
    footer = _Footer(round(right_x - box_w), round(bottom_y - box_h), box_w, logo_size, scale)
    _paste_logo(canvas, footer)
    _paint_wordmark(canvas, footer, font=text_font, text_w=text_w)


def _paint_wordmark(canvas, footer: _Footer, *, font, text_w: float) -> None:
    """The "RENAR" caption centred under the logo, over its dark halo."""
    gap, text_h = round(12 * footer.scale), round(30 * footer.scale)
    tx = footer.x + footer.w / 2 - text_w / 2
    ty = footer.y + footer.logo_size + gap + text_h / 2  # anchor="lm": y is the glyph's vertical center, not its top
    _draw_tracked_halo(canvas, (tx, ty), _WORDMARK, look=TextLook(font=font, fill=_FG_DIM, tracking=3))
