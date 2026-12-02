#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 00:30:00.000000
Revised: 2026/11/30 08:43:33.095955

The fixed palette and card sizes of the share cards: every colour and dimension a card is drawn with, in one place.
Cards render at a fixed Gruvbox-dark palette regardless of the viewer's own theme, so a shared image looks the same to
whoever receives it.
"""

# Fixed Gruvbox-dark palette, independent of the viewer's own theme — a
# shared image is seen by people who never opened the app, so it should
# always look the same rather than reflecting whatever theme happened to
# be active when it was generated. Matches DEFAULT_THEME in branding/themes.py.
_BG = (40, 40, 40)


_BG_RGBA = (*_BG, 255)


_PANEL_FILL = (40, 40, 40, 235)  # near-solid: the sheet reads as a real surface, not a tint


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

# Title/episode/season cards: a short wide banner (9:5), matching the proportions of home_view.py's hero card rather
# than a tall portrait poster shape — the whole point is to read as the same component. 2x a plain 1080x600 export:
# shared images get downscaled/compressed by whatever platform they land on (Telegram, WhatsApp, ...), so the source
# render carries more resolution than the canvas strictly needs to draw.
_CARD_H = 1200

# Poster tile: sized adaptively per card off the actual (measured) text stack height — see _hero_card — bounded so it
# never goes degenerately small on a text-heavy card or implausibly huge on a sparse one. Ratio is 2:3 throughout.
_POSTER_H_MIN = 500
_POSTER_H_MAX = 820
_POSTER_W_MAX = 547

_POSTER_GAP = 24  # breathing room between the poster's bottom edge and the text stack above it

# Grade badge radius — bigger than the poster's own growth headroom allows it to look proportionate: the badge sits in
# the opposite (top-right) corner, clear of the text stack, so it isn't bounded by the same math.
_BADGE_R = 130


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))
