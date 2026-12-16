#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:12:41.345551
Revised: 2026/12/11 17:54:11.023056

Paints and saves a comment share card: the quote sheet, the header, the author row, the quote, the
date and the reactions footer.
"""

from pathlib import Path

from api_client import ApiClient
from branding import needs_halo
from branding.name_contrast import readable_name_color
from share_avatar import Avatar, _draw_avatar
from share_badges import MiniGrade, _mini_grade_pill
from share_canvas import Shadow, _drop_shadow, _on_layer, _padded, _paste, _pil, _rounded_panel
from share_comment_layout import _COMMENT_SCALE, CommentCard, _CommentLayout, _cs, _measure_comment
from share_cover import _poster_tile
from share_files import _new_card_path
from share_footer import _branding_mark
from share_icons import Reaction, _reaction_pill
from share_marks import Circle, _draw_badge_glyph, _draw_seen_glyph
from share_palette import _ACCENT, _BG, _BG_RGBA, _FG, _FG_DIM, _hex_to_rgb
from share_text import TextLook, _draw_tracked, _font, _halo_text


def _draw_on(canvas):
    _, ImageDraw, _, _ = _pil()
    return ImageDraw.Draw(canvas)


def _paint_comment_panel(canvas, layout: _CommentLayout) -> None:
    """The panel and its drop shadow. The shadow's excess past the panel is clipped by the canvas bounds."""
    m = layout.metrics
    shadow, spad = _drop_shadow(m.panel_w, layout.panel_h, m.radius, shadow=Shadow(blur=_cs(30), alpha=130))
    _paste(canvas, shadow, (-spad, -spad + _cs(16)))
    _paste(canvas, _rounded_panel(m.panel_w, layout.panel_h, m.radius), (0, 0))


def _paint_comment_header(canvas, api: ApiClient, card: CommentCard, *, layout: _CommentLayout) -> None:
    """The show or film poster with its shadow, then the eyebrow, subtitle and title lines beside it."""
    pad = layout.metrics.pad
    thumb_w = _paint_comment_thumb(canvas, api, card, pad=pad)
    _paint_header_lines(_draw_on(canvas), layout, text_x=pad + thumb_w + _cs(24))


def _paint_comment_thumb(canvas, api: ApiClient, card: CommentCard, *, pad: float) -> int:
    """The poster in the top-left corner over its drop shadow; its width."""
    thumb_w, thumb_h, thumb_r = _cs(96), _cs(144), _cs(14)
    thumb_shadow, thumb_spad = _drop_shadow(thumb_w, thumb_h, thumb_r, shadow=Shadow(blur=_cs(16), alpha=140))
    _paste(canvas, thumb_shadow, (round(pad - thumb_spad), round(pad - thumb_spad + _cs(8))))
    _paste(canvas, _poster_tile(api, card.poster_url, (thumb_w, thumb_h), radius=thumb_r), (round(pad), round(pad)))
    return thumb_w


def _paint_header_lines(draw, layout: _CommentLayout, *, text_x: float) -> None:
    """The eyebrow, subtitle and title lines, centred as one stack beside the poster."""
    header = layout.header
    text_y = layout.metrics.pad + (header.h - header.text_stack_h) / 2
    if header.eyebrow_line:
        eyebrow = TextLook(layout.fonts.eyebrow, _ACCENT, tracking=3)
        _draw_tracked(draw, (text_x, text_y + header.eyebrow_h / 2), header.eyebrow_line, look=eyebrow)
        text_y += header.eyebrow_h + header.eyebrow_gap
    if header.subtitle_line:
        draw.text(
            (text_x, text_y + header.subtitle_h / 2),
            header.subtitle_line,
            font=layout.fonts.subtitle,
            fill=_FG,
            anchor="lm",
        )
        text_y += header.subtitle_h + header.subtitle_gap
    for line in header.title_line:
        draw.text((text_x, text_y), line, font=layout.fonts.title, fill=_FG, anchor="lt")
        text_y += header.title_line_h


def _paint_comment_rule(canvas, layout: _CommentLayout) -> None:
    """The faint rule under the header."""
    pad = layout.metrics.pad
    rule_end, y = layout.metrics.panel_w - pad, layout.flow.rule_y
    rule_box = (min(pad, rule_end), y, max(pad, rule_end), y)
    _on_layer(
        canvas,
        _padded(rule_box),
        lambda layer_draw: layer_draw.line([(pad, y), (rule_end, y)], fill=(*_FG, 25)),
    )


def _paint_author_name(canvas, card: CommentCard, author_font, *, anchor_xy: tuple[float, float]) -> None:
    """The commenter's name: in their own colour, made readable on the card's opaque sheet, with a light halo when that
    colour needs one."""
    name_hex = readable_name_color(card.author_name_color, "#{:02x}{:02x}{:02x}".format(*_BG))
    name_rgb = _hex_to_rgb(name_hex) if name_hex else _FG
    use_halo = bool(card.author_name_color) and needs_halo(card.author_name_color)
    look = TextLook(
        font=author_font,
        fill=name_rgb,
        anchor="lm",
        stroke_width=_cs(3) if use_halo else 0,
        # a *light* halo, matching branding._name_halo: this triggers for
        # dark/neutral name colors sitting on the card's own dark panel, so
        # a dark stroke would be invisible right where it's needed most.
        stroke_fill=(*_FG, 130) if use_halo else None,
    )
    _halo_text(canvas, anchor_xy, card.author_name, look=look)


def _paint_comment_author(canvas, api: ApiClient, card: CommentCard, *, layout: _CommentLayout) -> None:
    """The avatar ring, the name (with its halo when the colour needs one), the badge, then the rating pill and the
    seen glyph right-aligned on the same row."""
    m, author_font = layout.metrics, layout.fonts.author
    pad, avatar_r = m.pad, m.avatar_r
    draw = _draw_on(canvas)
    avatar_cx, avatar_cy = pad + avatar_r, layout.flow.author_top + avatar_r
    avatar = Avatar(card.author_avatar, card.author_name, card.author_ring_color)
    _draw_avatar(canvas, api, avatar, spot=Circle(avatar_cx, avatar_cy, avatar_r))

    name_x = pad + 2 * avatar_r + _cs(16)
    _paint_author_name(canvas, card, author_font, anchor_xy=(name_x, avatar_cy))
    if card.author_badge in ("premium", "verified"):
        # more air after the name than a badge sitting almost flush against
        # the last letter — it used to read as part of the name itself
        badge_x = name_x + draw.textlength(card.author_name, font=author_font) + _cs(26)
        _draw_badge_glyph(canvas, Circle(badge_x, avatar_cy, _cs(11)), card.author_badge)
    _paint_author_marks(canvas, card, right_x=m.panel_w - pad, cy=avatar_cy)


def _paint_author_marks(canvas, card: CommentCard, *, right_x: float, cy: float) -> None:
    """The author's rating pill and seen glyph, right-aligned from `right_x` on the author row."""
    right_cursor = right_x
    if card.author_rating is not None:
        pill_w = _mini_grade_pill(canvas, _draw_on(canvas), MiniGrade(right_cursor, cy, card.author_rating, _cs(27)))
        right_cursor -= pill_w + _cs(14)
    if card.author_seen:
        _draw_seen_glyph(canvas, Circle(right_cursor - _cs(10), cy, _cs(10)))


def _paint_comment_quote(canvas, card: CommentCard, layout: _CommentLayout) -> None:
    """The oversized opening quote mark, the quote lines, and the post date on its own line under them."""
    tx, m, fonts = layout.metrics.pad, layout.metrics, layout.fonts
    quote_mark = TextLook(font=_font("extrabold", _cs(82)), fill=(*_ACCENT, 150), anchor="lt")
    _halo_text(canvas, (tx - _cs(6), layout.flow.quote_top - _cs(16)), "“", look=quote_mark)
    draw = _draw_on(canvas)
    y = layout.flow.quote_top + m.quote_mark_h
    for line in layout.quote_lines:
        draw.text((tx, y), line, font=fonts.quote, fill=_FG, anchor="lt")
        y += m.quote_line_h
    if card.created_at:
        draw.text((tx, layout.flow.date_y), card.created_at, font=fonts.meta, fill=_FG_DIM, anchor="lt")


def _paint_comment_reactions(canvas, card: CommentCard, layout: _CommentLayout) -> None:
    """The like and dislike pills on the left, the branding mark on the right, in the bottom band."""
    m, tx = layout.metrics, layout.metrics.pad
    draw = _draw_on(canvas)
    reactions_cy = layout.flow.bottom_y + m.bottom_band_h / 2
    like_w = _reaction_pill(canvas, draw, Reaction(tx, reactions_cy, "up", card.likes, _COMMENT_SCALE))
    dislike_x = tx + like_w + _cs(24)
    _reaction_pill(canvas, draw, Reaction(dislike_x, reactions_cy, "down", card.dislikes, _COMMENT_SCALE))
    _branding_mark(canvas, m.panel_w - tx, layout.flow.bottom_y + m.bottom_band_h, scale=m.brand_scale)


def build_comment_card(api: ApiClient, card: CommentCard) -> Path:
    """Just the comment card itself, full quality, no surrounding backdrop: the canvas is sized to the card exactly
    (plus room for its drop shadow), so the export is the card itself.

    The header leads with the show or film poster (never an episode still: a still is 16:9 art forced into this
    card's 2:3 tile and reads soft). Beside it, the text is styled like `_hero_card`'s own header: a tracked
    accent `kind` eyebrow, then, only for an episode comment, `show_title` as the subtitle, then the title line
    (`"{episode_label} · {title}"` for an episode, `title` otherwise).

    The author row has the avatar ring, the name, the premium or verified badge, and right-aligned the commenter's
    own watch stats: a "seen" glyph and their personal rating pill. The date sits on its own line under the quote.
    The footer is the reactions on the left and the branding mark on the right.
    """
    Image, _, _, _ = _pil()
    layout = _measure_comment(card)
    canvas = Image.new("RGBA", (layout.metrics.panel_w, layout.panel_h), _BG_RGBA)
    _paint_comment_panel(canvas, layout)
    _paint_comment_header(canvas, api, card, layout=layout)
    _paint_comment_rule(canvas, layout)
    _paint_comment_author(canvas, api, card, layout=layout)
    _paint_comment_quote(canvas, card, layout)
    _paint_comment_reactions(canvas, card, layout)
    out = _new_card_path("comment")
    canvas.convert("RGB").save(out, "PNG")
    return out
