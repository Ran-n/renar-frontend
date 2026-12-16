#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/03 00:00:00.000000
Revised: 2026/12/14 01:35:02.380820

Shared rating gauge controls: draggable semicircle gauge (input) and compact
read-only arc badges (display).

Arc geometry (shared by input and display widgets)
--------------------------------------------------
Semicircle spans 180°, left endpoint = value 0, right endpoint = value 100,
sweeping over the top.  All coordinate math is in canvas space (y increases
downward).

Given centre (cx, cy) and radius r:

  theta(v) = pi * (1 - v / 100)         # "math" angle from +x-axis, y-up
  point(v) = (cx + r*cos(theta), cy - r*sin(theta))

Flutter/Flet canvas Arc convention (angles measured clockwise from +x, y-down):
  background arc : start = pi, sweep = +pi  → left over top to right ✓
  progress arc   : start = pi, sweep = pi*v/100
"""
# File-size reason: over 500 lines until the split planned in BACKLOG.md B36 lands.

import math
from collections.abc import Callable

import flet as ft
import flet.canvas as cv

from book_labels import is_plain_digits
from branding.text_colors import text_primary
from branding.themes import is_light_theme

# TMDB brand colours (from themoviedb.org/about/logos-attribution)
_TMDB_NAVY = "#0d253f"
_TMDB_BLUE = "#01b4e4"
_TMDB_GREEN = "#90cea1"


# ---------------------------------------------------------------------------
# Internal geometry helpers
# ---------------------------------------------------------------------------


def clamp_rating(value: int | float | None) -> int | None:
    """Defensive clamp for any rating value before display. Ratings are
    validated 1-100 on every API write path, but data can still reach the UI
    out of range via an imported/corrupted record — callers displaying a raw
    number (tooltips, button labels) rather than going through
    mini_arc_badge/compact_rating_chip (which already clamp) must run it
    through here first."""
    if value is None:
        return None
    return max(1, min(100, round(float(value))))


# Size reason: over the limits until BACKLOG B36 splits it.
def _arc_point(cx: float, cy: float, r: float, value: int) -> tuple[float, float]:
    """Canvas (x, y) for *value* (0–100) on the semicircle arc."""
    theta = math.pi * (1 - value / 100)
    return cx + r * math.cos(theta), cy - r * math.sin(theta)


# Size reason: over the limits until BACKLOG B36 splits it.
def _value_from_pointer(cx: float, cy: float, px: float, py: float) -> int:
    """Integer value 1–100 from a pointer position relative to the arc centre."""
    dx = px - cx
    math_dy = cy - py  # y-up math coordinates
    if math_dy < 0:
        # Below the flat baseline — clamp to the nearer endpoint.
        return 100 if dx >= 0 else 1
    theta = math.atan2(math_dy, dx)
    theta = max(0.0, min(math.pi, theta))
    raw = round((1 - theta / math.pi) * 100)
    return max(1, min(100, raw))


# Size reason: over the limits until BACKLOG B36 splits it.
def _arc_shapes(
    cx: float,
    cy: float,
    r: float,
    track_w: float,
    value: int | None,
    *,
    accent: str = ft.Colors.PRIMARY,
    track: str = ft.Colors.OUTLINE_VARIANT,
    with_handle: bool = False,
    handle_r: float = 9.0,
) -> list:
    """
    Return a list of cv.* shapes for a semicircle arc.

    value=None → only the background track (empty state).
    with_handle → adds a dot at the current-value position.
    accent / track may be any colour string accepted by ft.Paint.
    """
    track_paint = ft.Paint(
        color=track,
        stroke_width=track_w,
        style=ft.PaintingStyle.STROKE,
        stroke_cap=ft.StrokeCap.ROUND,
    )
    progress_paint = ft.Paint(
        color=accent,
        stroke_width=track_w,
        style=ft.PaintingStyle.STROKE,
        stroke_cap=ft.StrokeCap.ROUND,
    )
    shapes: list = [
        cv.Arc(cx - r, cy - r, 2 * r, 2 * r, math.pi, math.pi, paint=track_paint),
    ]
    if value is not None and value > 0:
        sweep = math.pi * value / 100
        shapes.append(cv.Arc(cx - r, cy - r, 2 * r, 2 * r, math.pi, sweep, paint=progress_paint))
    if with_handle and value is not None:
        hx, hy = _arc_point(cx, cy, r, value)
        # Surface ring first for contrast, then the filled dot on top.
        shapes += [
            cv.Circle(
                hx,
                hy,
                handle_r + 2,
                paint=ft.Paint(color=ft.Colors.SURFACE, style=ft.PaintingStyle.FILL),
            ),
            cv.Circle(hx, hy, handle_r, paint=ft.Paint(color=accent, style=ft.PaintingStyle.FILL)),
        ]
    return shapes


# ---------------------------------------------------------------------------
# 1. Interactive input gauge (replaces the old ft.Slider in rating_dialog.py)
# ---------------------------------------------------------------------------


def rating_from_text(text: str | None) -> int | None:
    """The rating a typed number stands for: clamped into the gauge's 1-100, or None when the text is not a number
    (blank included). The Save of a gauge reads its field through this, so what is saved is what the field shows."""
    raw = (text or "").strip()
    if not (raw.isascii() and raw.isdecimal()):
        return None
    return max(1, min(100, int(raw)))


# Size reason: over the limits until BACKLOG B36 splits it.
def build_rating_gauge(  # noqa: C901, PLR0914, PLR0915 until BACKLOG B36 splits it
    page: ft.Page, initial_value: int | None, on_change, *, field_sink: Callable[[ft.TextField], None] | None = None
) -> ft.Control:
    """
    Draggable semicircle gauge for 1-100 rating input.

    The big number in the bowl doubles as a direct text input — no separate
    boxed field alongside the gauge — so drag, tap, and typing all funnel
    through the same _update() path and stay in sync with each other.

    on_change(v: int) is called on every value change (including during drag
    and on a typed edit). field_sink(field) receives the number's text field,
    so a Save can read what is typed (see rating_from_text). Returns a Flet
    control ready to embed in an AlertDialog content column.
    """
    from i18n import tr

    _ = tr(page)

    W: float = 300.0
    R: float = 110.0
    PAD_TOP: float = 18.0
    TRACK_W: float = 12.0
    HANDLE_R: float = 10.0
    CX: float = W / 2
    CY: float = PAD_TOP + R
    CANVAS_H: float = CY + 52.0  # extra space below baseline for caption

    state = {"value": initial_value or 70}

    def apply_typed(e: ft.ControlEvent) -> None:
        raw = (e.control.value or "").strip()
        if is_plain_digits(raw):
            _update(max(1, min(100, int(raw))))
        # Whether the edit was accepted or rejected (non-digit input), the
        # field must reflect the authoritative value — either the newly
        # clamped one, or state["value"] unchanged if _update() no-opped
        # because the typed value equalled the current one exactly.
        value_field.value = str(state["value"])
        value_field.update()

    def track_typing(e: ft.ControlEvent) -> None:
        """Follow the number as it is typed: where the keyboard never takes
        the focus away, Save is tapped with neither a blur nor a submit, and
        the typed rating was lost. The text stays as typed until then."""
        raw = (e.control.value or "").strip()
        if not is_plain_digits(raw):
            return
        typed = max(1, min(100, int(raw)))
        if typed == state["value"]:
            return
        state["value"] = typed
        on_change(typed)
        arc_canvas.shapes = _arc_shapes(CX, CY, R, TRACK_W, typed, with_handle=True, handle_r=HANDLE_R)
        arc_canvas.update()

    value_field = ft.TextField(
        value=str(state["value"]),
        text_align=ft.TextAlign.CENTER,
        keyboard_type=ft.KeyboardType.NUMBER,
        max_length=3,
        border=ft.NoInputBorder(),
        filled=False,
        content_padding=ft.Padding.all(0),
        text_style=ft.TextStyle(size=42, weight=ft.FontWeight.BOLD, color=text_primary()),
        cursor_color=ft.Colors.PRIMARY,
        width=110,
        on_change=track_typing,
        on_submit=apply_typed,
        on_blur=apply_typed,
    )
    if field_sink is not None:
        field_sink(value_field)
    caption_text = ft.Text(
        _("Your rating"),
        size=11,
        color=ft.Colors.ON_SURFACE_VARIANT,
        text_align=ft.TextAlign.CENTER,
    )

    arc_canvas = cv.Canvas(
        shapes=_arc_shapes(CX, CY, R, TRACK_W, state["value"], with_handle=True, handle_r=HANDLE_R),
        width=W,
        height=CANVAS_H,
    )

    def _refresh(v: int) -> None:
        arc_canvas.shapes = _arc_shapes(CX, CY, R, TRACK_W, v, with_handle=True, handle_r=HANDLE_R)
        value_field.value = str(v)

    def _update(v: int) -> None:
        if v == state["value"]:
            return
        state["value"] = v
        _refresh(v)
        on_change(v)
        # Update only this control's own subtree, not page.update() — a
        # full-page diff on every ~16ms drag tick was the source of visible
        # drag lag on content-heavy pages (cast row, comments, episodes...).
        stack.update()

    def on_pan(e: ft.DragUpdateEvent) -> None:
        _update(_value_from_pointer(CX, CY, e.local_position.x, e.local_position.y))

    def on_tap(e: ft.TapEvent) -> None:
        _update(_value_from_pointer(CX, CY, e.local_position.x, e.local_position.y))

    gesture = ft.GestureDetector(
        content=arc_canvas,
        on_pan_update=on_pan,
        on_tap=on_tap,
        drag_interval=16,
        mouse_cursor=ft.MouseCursor.CLICK,
    )

    # Text overlay: positioned low in the bowl.
    # Arc top is at y=PAD_TOP, flat baseline at y=CY.
    # We put the caption baseline near CY and the value field just above.
    text_overlay = ft.Container(
        content=ft.Column(
            [value_field, caption_text],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
        ),
        # top positions the column so its visual centre sits ~65 % down the bowl
        top=CY - 44,
        left=0,
        right=0,
        alignment=ft.Alignment.TOP_CENTER,
    )

    stack = ft.Stack([gesture, text_overlay], width=W, height=CANVAS_H)
    return stack


# ---------------------------------------------------------------------------
# 2. Read-only mini arc badge (for source display in title/episode views)
# ---------------------------------------------------------------------------


# Size reason: over the limits until BACKLOG B36 splits it.
def _source_icon(page: ft.Page, source: str, icon_size: float) -> ft.Control:
    """Small glyph identifying a rating source."""
    sz = icon_size
    if source == "overall":
        # x-bar (x&#772;) — the actual statistical symbol for a (weighted)
        # mean: a dash over an X. Drawn with strokes thick relative to the
        # icon's own size (not a fixed px width) so the mark stays a solid,
        # legible shape at this badge's real ~14-18px render size instead of
        # thinning out to near-invisible hairlines.
        x_paint = ft.Paint(
            color=ft.Colors.ON_SURFACE_VARIANT,
            stroke_width=sz * 0.13,
            style=ft.PaintingStyle.STROKE,
            stroke_cap=ft.StrokeCap.ROUND,
        )
        return cv.Canvas(
            width=sz,
            height=sz,
            shapes=[
                # Overline sits well clear of the X below it — same stroke
                # weight as the X so it reads as part of the same glyph,
                # not a thinner accent tacked on top.
                cv.Line(sz * 0.30, sz * 0.20, sz * 0.70, sz * 0.20, paint=x_paint),
                cv.Line(sz * 0.30, sz * 0.38, sz * 0.70, sz * 0.80, paint=x_paint),
                cv.Line(sz * 0.70, sz * 0.38, sz * 0.30, sz * 0.80, paint=x_paint),
            ],
        )
    if source == "renar":
        # The actual app mark (branding.logo), not a hand-drawn approximation
        # — guarantees this badge always matches the real Renar icon.
        from branding import logo

        return logo(int(sz), page=page)
    if source == "tmdb":
        # Modeled on TMDB's actual favicon (themoviedb.org/favicon-32x32.png):
        # a dark-navy rounded square with a small green-to-blue pill centered
        # on it. Colors are their real brand values, not a guess.
        pill_w = sz * 0.62
        pill_h = sz * 0.24
        return ft.Container(
            width=sz,
            height=sz,
            bgcolor=_TMDB_NAVY,
            border_radius=sz * 0.22,
            alignment=ft.Alignment.CENTER,
            content=ft.Container(
                width=pill_w,
                height=pill_h,
                border_radius=pill_h / 2,
                gradient=ft.LinearGradient(
                    begin=ft.Alignment.CENTER_LEFT,
                    end=ft.Alignment.CENTER_RIGHT,
                    colors=[_TMDB_GREEN, _TMDB_BLUE],
                ),
            ),
        )
    return ft.Container(width=sz, height=sz)


# Size reason: over the limits until BACKLOG B36 splits it.
def mini_arc_badge(  # noqa: PLR0914 until BACKLOG B36 splits it
    page: ft.Page,
    value: int | float | None,
    source: str | None = None,
    tooltip: str | None = None,
) -> ft.Control:
    """
    Read-only compact semicircle arc badge.

    source: "overall" | "renar" | "tmdb" | None (personal rating, no icon).
    tooltip: optional context shown on hover/long-press (e.g. a Renar
    ratings-count) instead of floating loose text next to the row, which had
    no visual link to which badge it was about.
    Returns an empty Container when value is None.
    """
    if value is None:
        return ft.Container()

    W: float = 60.0
    R: float = 23.0
    PAD_TOP: float = 6.0
    TRACK_W: float = 5.0
    CX: float = W / 2
    CY: float = PAD_TOP + R
    CANVAS_H: float = CY + 11.0

    v = max(0, min(100, round(float(value))))

    arc_canvas = cv.Canvas(
        shapes=_arc_shapes(CX, CY, R, TRACK_W, v),
        width=W,
        height=CANVAS_H,
    )
    # Score number centred inside the bowl, low.
    num_overlay = ft.Container(
        content=ft.Text(
            str(v),
            size=13,
            weight=ft.FontWeight.W_700,
            color=text_primary(),
            text_align=ft.TextAlign.CENTER,
        ),
        top=CY - 10,
        left=0,
        right=0,
        alignment=ft.Alignment.TOP_CENTER,
    )
    arc_widget = ft.Stack([arc_canvas, num_overlay], width=W, height=CANVAS_H)

    if source is None:
        result = arc_widget
    else:
        # The x-bar mark (source="overall") is inscribed well inside its own
        # box with padding on every side, so at equal box size it reads
        # smaller than the full-bleed Renar/TMDB marks — bump those to match
        # how big the x-bar *looks*, not just its literal box size. Renar's
        # own mark reads slightly smaller than TMDB's chip at equal sizes
        # too, so it gets a touch more still.
        icon_sz = {"overall": 18.0, "renar": 23.0}.get(source, 21.0)
        result = ft.Column(
            [arc_widget, _source_icon(page, source, icon_sz)],
            spacing=1,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
        )
    return ft.Container(content=result, tooltip=tooltip) if tooltip else result


# Deep garnet, not Material red — the truly-bad end of the red band reads
# as more severe than the rest of it.
_GARNET = "#6E0B14"

# Tyrian purple, not Material purple — reserved for 99 alone, one notch
# below the rainbow 100, so there's a visible step up right before it.
_TYRIAN_PURPLE = "#66023C"

# Score bands for compact_rating_chip: how good the item is, not which
# source it came from. The bottom half of the scale is split into two
# sub-bands (garnet, then red) instead of one flat red — "not worth it" at
# a glance either way, but the truly bottom-of-the-barrel scores stand out
# further still. The remaining 50 points split into even 10-point bands,
# except the last: 99 alone gets its own Tyrian-purple tier.
_SCORE_BANDS: list[tuple[int, str]] = [
    (24, _GARNET),
    (49, ft.Colors.RED),
    (59, ft.Colors.ORANGE),
    # plain YELLOW is too light for white chip text to stay readable against
    # (see _score_color usage below) — 700 keeps the hue but is dark enough
    (69, ft.Colors.YELLOW_700),
    (79, ft.Colors.GREEN),
    (89, ft.Colors.BLUE),
    (98, ft.Colors.PURPLE),
    (99, _TYRIAN_PURPLE),
]

# A perfect 100 gets its own full-spectrum treatment instead of just "more
# purple" — it's meant to stand out as categorically different, not the top
# of the same gradient.
_RAINBOW_COLORS = [
    ft.Colors.RED,
    ft.Colors.ORANGE,
    ft.Colors.YELLOW,
    ft.Colors.GREEN,
    ft.Colors.BLUE,
    ft.Colors.INDIGO,
    ft.Colors.PURPLE,
]

# A fully solid fill sits as a flat, out-of-place block on top of whatever
# the card/theme's own surface color is; letting some of that surface show
# through reads as part of the page instead of a sticker glued onto it. Also
# the lower the opacity, the less the raw band color (esp. the brighter
# ones — yellow, green) fights the white number sitting on top of it.
_CHIP_OPACITY = 0.55

# 99's Tyrian purple is a subtle shift off plain purple to begin with — at
# the standard translucency both wash toward the page background and become
# hard to tell apart. Rendered far more opaque so its actual dark tone reads
# as a distinct step, not a slightly-different translucent smear.
_TYRIAN_OPACITY = 0.95

# Wide enough to fit "100" (the widest value this ever renders) with a
# little breathing room either side.
_CHIP_W = 32.0
_CHIP_H = 20.0


def _translucent(color: str) -> str:
    return ft.Colors.with_opacity(_CHIP_OPACITY, color)


def _score_color(v: int) -> str:
    for ceiling, color in _SCORE_BANDS:
        if v <= ceiling:
            return color
    return _SCORE_BANDS[-1][1]


def compact_rating_chip(
    page: ft.Page,
    value: int | float,
    tooltip: str | None = None,
) -> ft.Control:
    """
    Tiny colour-coded pill: just the number, no arc/icon stack. For dense
    contexts (Explore's poster grid) where mini_arc_badge's full arc + source
    icon column is too tall to sit next to an add-to-library button on every
    card in a grid. Colour bands the score itself (garnet=0-24, red=25-49 …
    purple=90-99)
    so "how good is this" reads at a glance without decoding a source icon;
    which source it came from (Renar vs TMDB) is conveyed via `tooltip`
    instead. A perfect 100 renders the whole pill — fill and rounded edges
    alike — as a rainbow gradient rather than plain purple; no separate
    solid-color border is drawn, so the gradient itself reaches every edge.

    The fill is translucent (see _CHIP_OPACITY) so it blends with whatever
    surface sits behind it instead of reading as a flat sticker — on the
    light theme that backdrop is pale, so white number text loses contrast;
    text switches to black on a light theme (the system's light mode counts when the theme follows it), white otherwise.
    """
    text_color = ft.Colors.BLACK if is_light_theme(page) else ft.Colors.WHITE
    v = max(0, min(100, round(float(value))))
    # A fixed size (not padding-driven auto-sizing) so the pill can never be
    # stretched wide by a parent that hands it bounded/loose constraints —
    # a Container with `alignment` set otherwise expands to fill whatever
    # space its parent offers, which left the number looking off-center
    # inside a much-wider-than-intended bar. Wide enough for 3 digits.
    if v == 100:
        chip = ft.Container(
            content=ft.Text(str(v), size=11, weight=ft.FontWeight.W_700, color=text_color),
            width=_CHIP_W,
            height=_CHIP_H,
            gradient=ft.LinearGradient(
                begin=ft.Alignment.CENTER_LEFT,
                end=ft.Alignment.CENTER_RIGHT,
                colors=[_translucent(c) for c in _RAINBOW_COLORS],
            ),
            border_radius=10,
            alignment=ft.Alignment.CENTER,
        )
        return ft.Container(content=chip, tooltip=tooltip) if tooltip else chip
    accent = _score_color(v)
    is_tyrian = accent == _TYRIAN_PURPLE
    fill = ft.Colors.with_opacity(_TYRIAN_OPACITY, accent) if is_tyrian else _translucent(accent)
    # Tyrian's near-opaque dark fill (unlike every other band's translucent
    # one) doesn't reliably contrast with theme-based black text on light —
    # it's dark regardless of theme, so its own text always stays white.
    fg = ft.Colors.WHITE if is_tyrian else text_color
    chip = ft.Container(
        content=ft.Text(str(v), size=11, weight=ft.FontWeight.W_700, color=fg),
        width=_CHIP_W,
        height=_CHIP_H,
        bgcolor=fill,
        border_radius=10,
        alignment=ft.Alignment.CENTER,
    )
    return ft.Container(content=chip, tooltip=tooltip) if tooltip else chip


def rating_badges_row(
    page: ft.Page,
    badges: list[tuple[str | None, int | float | None, str | None]],
) -> ft.Row:
    """
    Row of source-badge pairs.

    badges: ordered list of (source_key, value, tooltip). source_key:
    "overall" | "renar" | "tmdb" | None. tooltip may be None. Pairs where
    value is None are silently omitted. A new source is just another
    (key, value, tooltip) appended — no hardcoded slots.

    Scrolls horizontally instead of wrapping once there are enough sources
    to overflow the available width.
    """
    controls = [mini_arc_badge(page, value, src, tip) for src, value, tip in badges if value is not None]
    return ft.Row(controls, spacing=16, vertical_alignment=ft.CrossAxisAlignment.START, scroll=ft.ScrollMode.AUTO)


# ---------------------------------------------------------------------------
# 3. Personal rating arc button icon
#    Tiny arc canvas used as the content of an ft.IconButton (or similar).
#    Empty/outline when unrated, filled-to-score when rated.
# ---------------------------------------------------------------------------

_BTN_W: float = 38.0
_BTN_H: float = 38.0
_BTN_R: float = 13.0
_BTN_TRACK_W: float = 4.5
_BTN_CX: float = _BTN_W / 2
# Centre the arc's own bounding shape (height = R, from CY-R to CY) inside
# the square canvas, rather than pinning its baseline near the top and
# leaving dead space below — CY-R/2 == _BTN_H/2.
_BTN_CY: float = _BTN_H / 2 + _BTN_R / 2


def make_rating_arc_shapes(user_rating: int | None) -> list:
    """
    Canvas shapes for the personal rating arc icon at _BTN_* dimensions.

    Call this to build the initial shapes and to refresh after a rating change
    (replace canvas.shapes and let page.update() repaint).
    """
    if user_rating is not None:
        v = max(1, min(100, user_rating))
        return _arc_shapes(
            _BTN_CX,
            _BTN_CY,
            _BTN_R,
            _BTN_TRACK_W,
            v,
            accent=ft.Colors.PRIMARY,
            track=ft.Colors.with_opacity(0.30, ft.Colors.PRIMARY),
        )
    return _arc_shapes(
        _BTN_CX,
        _BTN_CY,
        _BTN_R,
        _BTN_TRACK_W,
        None,
        track=ft.Colors.ON_SURFACE_VARIANT,
    )


def rating_arc_icon(user_rating: int | None) -> cv.Canvas:
    """
    A small Canvas that visually encodes a personal rating as a filled arc.

    The returned canvas can be refreshed in-place by setting canvas.shapes =
    make_rating_arc_shapes(new_rating) before the next page.update().
    """
    return cv.Canvas(
        shapes=make_rating_arc_shapes(user_rating),
        width=_BTN_W,
        height=_BTN_H,
    )


_NO_LABEL_BOX: float = 46.0
_NO_LABEL_RADIUS: float = 23.0
_LABEL_BOX: float = 58.0
_LABEL_RADIUS: float = 18.0


# Size reason: over the limits until BACKLOG B36 splits it.
def toolbar_icon_button(
    icon: ft.Control,
    icon_w: float,
    icon_h: float,
    label: str | None,
    on_click=None,
    on_long_press=None,
    tooltip: str | None = None,
    visible: bool = True,
) -> ft.Container:
    """
    Shared box/layout for the tracking toolbar's icon buttons (rating,
    rewatch, and any future one): same outer box for every button regardless
    of label, [icon, caption] centred as one block via the Container's own
    alignment — so the group sits with even top/bottom margins in the box
    instead of being pinned to one edge. This only stays readable across
    icons of different heights because the icons this is used for (the 38px
    rating arc, the 36px tally mark) are kept close in height by design; a
    much shorter icon would need its own accommodation.

    Built as a Container rather than passed via IconButton.icon: Flet forces
    any Control given to IconButton.icon into a square icon_size box (24px by
    default), which would squash a wider-than-tall icon like the rating arc.
    A plain Container with ink=True gives the same tap ripple without that.
    """
    if label is None:
        content, width, height, radius = icon, _NO_LABEL_BOX, _NO_LABEL_BOX, _NO_LABEL_RADIUS
    else:
        content = ft.Column(
            [icon, ft.Text(label, size=10, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER)],
            spacing=1,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
        )
        width, height, radius = _LABEL_BOX, _LABEL_BOX, _LABEL_RADIUS
    return ft.Container(
        content=content,
        width=width,
        height=height,
        border_radius=radius,
        bgcolor=ft.Colors.SURFACE if label is not None else None,
        alignment=ft.Alignment.CENTER,
        # A Container doesn't clip overflowing content to its rounded
        # corners by default — if a caption ever ran a hair taller than its
        # reserved zone (long locale strings, larger system font), it would
        # spill outside the surface instead of just getting clipped to it.
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        ink=True,
        on_click=on_click,
        on_long_press=on_long_press,
        tooltip=tooltip,
        visible=visible,
    )


# Size reason: over the limits until BACKLOG B36 splits it.
def rating_icon_button(
    user_rating: int | None,
    on_click=None,
    on_long_press=None,
    tooltip: str | None = None,
    visible: bool = True,
    label: str | None = None,
) -> ft.Container:
    """
    Clickable personal-rating arc icon button.

    label: optional caption shown under the icon (e.g. "75") — used on the
    main tracking toolbar, left off in tighter contexts like an episode row.
    When None, the inner arc canvas is reachable as `container.content` for
    in-place refresh (`container.content.shapes = make_rating_arc_shapes(v)`);
    when a label is given, the button is rebuilt fresh instead of refreshed
    in place, so no such reference is kept.

    on_long_press: optional handler wired to the underlying toolbar_icon_button
    — used by the title page to open the per-rewatch rating history dialog on
    a long-press of the same arc button that rates on a short tap.
    """
    canvas = rating_arc_icon(user_rating)
    return toolbar_icon_button(
        canvas, _BTN_W, _BTN_H, label, on_click=on_click, on_long_press=on_long_press, tooltip=tooltip, visible=visible
    )
