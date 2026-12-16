#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/17 23:13:48.975998
Revised: 2026/12/14 18:43:18.637317

Home view: a featured "continue watching" card for the most recent
in-progress title, plus a short list of everything else in progress.

Browsing/filtering the whole catalog is Library's job, not this screen's —
Home has no search, type tabs, or status chips on purpose.
"""
# File-size reason: over 500 lines until its split, planned in BACKLOG.md B38, lands.

import logging
import threading

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure, log_unread_failures, submit_all
from api_params import MediaQuery
from branding import needs_halo
from branding.text_colors import text_error, text_user_colour
from branding.themes import (
    DEFAULT_EPISODE_LABEL_STYLE,
    DEFAULT_PROGRESS_STYLE,
    accents,
    contrast_on,
    format_episode_label,
    themed_view,
)
from i18n import get_lang, tr
from media_labels import TYPE_ICONS
from views.home.book_home_card import BookCard
from views.library.library_view import shown_title
from views.nav import build_home_bottom_bar
from views.next_episode import is_caught_up, mark_next_episode_watched
from views.ui import (
    api_error_message,
    halo_style,
    handle_401,
    home_button,
    loading_row,
    make_notifier,
    poster_image,
    run_action,
)

_log = logging.getLogger(__name__)

# Rough pixel budget for how many "also in progress"/plain rows fit above the
# fold, so a tall screen shows more than a short one instead of a fixed count
# for everyone — the priority is landing "See full library" on screen with no
# scroll needed. These are estimates (Flet gives no pre-layout measurement),
# so `body`'s own scroll stays as the safety net for a screen shorter or a
# row taller than assumed.
_APPBAR_HEIGHT = 56
_BOTTOM_BAR_HEIGHT = 80
_BODY_VERTICAL_MARGIN = 6 + 12  # Container top padding + bottom safety cushion
_HERO_HEIGHT = 216
_LABEL_HEIGHT = 24  # "ALSO IN PROGRESS" container
_ROW_HEIGHT = 76  # continuing_row: 60 poster + 8+8 padding
_FOOTER_HEIGHT = 40  # "See full library" button
_ROW_SPACING = 10  # matches body Column's own spacing
_MAX_FETCH = 20  # ceiling so even a very tall screen never needs a refetch


def _visible_row_count(page: ft.Page, hero_enabled: bool) -> int:
    """How many "also in progress"/plain rows fit without scrolling, given
    the current window height. Clamped so short screens still get at least
    one row (hero can be cropped by the view's own scroll if truly tiny) and
    tall ones never ask for more than `_MAX_FETCH` fetched items."""
    available = (page.height or 850) - _APPBAR_HEIGHT - _BOTTOM_BAR_HEIGHT - _BODY_VERTICAL_MARGIN
    if hero_enabled:
        budget = available - _HERO_HEIGHT - _LABEL_HEIGHT - _FOOTER_HEIGHT - 2 * _ROW_SPACING
        n = budget // (_ROW_HEIGHT + _ROW_SPACING)
        return max(0, min(int(n), _MAX_FETCH - 1))
    budget = available - _FOOTER_HEIGHT
    n = budget // (_ROW_HEIGHT + _ROW_SPACING)
    return max(1, min(int(n), _MAX_FETCH))


def next_episode_label(item: dict, style: str, page: ft.Page) -> str | None:
    """Season/episode label of the *next* episode to watch, in the given
    (already premium-gated) format — None once the show has no next episode
    (fully watched) or no position yet."""
    season, episode = item.get("next_season"), item.get("next_episode")
    if season is None or episode is None:
        return None
    return format_episode_label(style, season, episode, page)


# Size reason: over the limits until BACKLOG B38 splits it.
def _ring_badge(season_progress, show_progress, season_color, series_color, size: int, track_color: str, backed: bool):
    """Two concentric ProgressRings: outer = series (whole-show) progress,
    inner = season progress.

    `track_color` is the ring's own "trough" color, and it has to come from
    the caller rather than be a fixed white: the row context sits on a flat,
    theme-controlled surface (which is light in light themes), so a hardcoded
    white trough would nearly vanish there — it needs to track the theme's
    own foreground instead.

    `backed` gives the hero badge a blurred, semi-opaque dark backing circle
    plus a thin light rim. The hero ring sits over arbitrary backdrop art —
    any color, any brightness, any amount of visual noise — so opacity alone
    isn't reliable contrast: a bright or busy patch of the image can still
    show through a merely-tinted backing. The blur washes out whatever's
    behind it regardless of how bright/busy it is, and the rim keeps the
    badge's silhouette crisp even if the backing tint ends up close to the
    image's own color. List rows have no backing at all — needless clutter
    on an already flat, controlled-contrast surface.

    Neither opacity trick holds up against a *neutral* arc color though
    (white/black/grey, picked from premium.PALETTE): a white arc on a light
    row surface, or a black arc in a backed dark circle, both have close to
    zero contrast regardless of trough/backing treatment. When either ring's
    color is near-neutral, give the whole badge a thin rim tied to the
    theme's own foreground — same fix as the username halo — so the ring's
    silhouette stays legible no matter which color was chosen."""
    inner_size = round(size * 0.62)
    stroke_width = max(4, round(size * 0.12))
    # Row badges are small enough that the outer (series) ring reads as
    # thin/washed-out next to the inner (season) one; the hero badge is
    # already large enough that the two read as a matched pair.
    outer_stroke_width = stroke_width if backed else stroke_width + 1
    neutral = (series_color and needs_halo(series_color)) or (season_color and needs_halo(season_color))
    rings: list[ft.Control] = []
    if show_progress is not None:
        rings.append(
            ft.Container(
                content=ft.ProgressRing(
                    value=show_progress,
                    width=size,
                    height=size,
                    stroke_width=outer_stroke_width,
                    color=series_color,
                    bgcolor=track_color,
                ),
                width=size,
                height=size,
                alignment=ft.Alignment.CENTER,
            )
        )
    if season_progress is not None:
        rings.append(
            ft.Container(
                content=ft.ProgressRing(
                    value=season_progress,
                    width=inner_size,
                    height=inner_size,
                    stroke_width=stroke_width,
                    color=season_color,
                    bgcolor=track_color,
                ),
                width=size,
                height=size,
                alignment=ft.Alignment.CENTER,
            )
        )
    if not rings:
        return None
    return ft.Container(
        content=ft.Stack(rings, width=size, height=size),
        width=size,
        height=size,
        border_radius=size / 2,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        bgcolor=ft.Colors.with_opacity(0.55, ft.Colors.BLACK) if backed else None,
        blur=6 if backed else None,
        border=(
            ft.Border.all(1, ft.Colors.with_opacity(0.3, ft.Colors.WHITE))
            if backed
            else ft.Border.all(1, ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE))
            if neutral
            else None
        ),
    )


# Size reason: over the limits until BACKLOG B38 splits it.
def _capsule_bar(season_progress, show_progress, season_color, series_color, height: int, track_color: str):
    """One rounded pill made of two half-height bands stacked with no gap —
    not one bar overlaid on another.

    Season and series progress are fractions of different wholes: a season
    resets every arc, the series total never does. Season is very often
    numerically ahead of series (partway into the current season vs. a
    smaller slice of the whole show watched), so any design that overlays
    them on one shared bar length has whichever value is bigger visually
    swallow the smaller one — not an edge case, the common case. Splitting
    the pill top/bottom instead keeps both fills exact and independent while
    still reading as one object rather than two disconnected thin lines.

    A neutral (white/black/grey) fill can end up nearly the same tone as its
    own track, same as the ring badge — so neutral picks get a thin rim
    around the whole pill for a guaranteed edge, matching the ring's fix."""
    have_both = season_progress is not None and show_progress is not None
    band_height = height / 2 if have_both else height
    neutral = (series_color and needs_halo(series_color)) or (season_color and needs_halo(season_color))
    bands: list[ft.Control] = []
    if season_progress is not None:
        bands.append(ft.ProgressBar(value=season_progress, color=season_color, bgcolor=track_color, height=band_height))
    if show_progress is not None:
        bands.append(ft.ProgressBar(value=show_progress, color=series_color, bgcolor=track_color, height=band_height))
    if not bands:
        return None
    return ft.Container(
        content=ft.Column(bands, spacing=0, tight=True),
        border_radius=height / 2,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        border=ft.Border.all(1, ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE)) if neutral else None,
    )


def _chip(text: str, color: str) -> ft.Container:
    # A neutral (white/black/grey) color's own 16%-opacity fill is barely
    # distinguishable from the color itself, so dot + text can vanish into
    # their own chip background — same fix as the ring/pill: a thin rim tied
    # to the theme's own foreground guarantees the chip's edge stays visible.
    neutral = color and needs_halo(color)
    # the dot and the fill keep the user's colour; the figure is drawn in a shade readable on the surface
    text_colour = text_user_colour(color)
    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    width=6,
                    height=6,
                    border_radius=3,
                    bgcolor=color,
                    border=ft.Border.all(1, ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE)) if neutral else None,
                ),
                ft.Text(text, size=10, weight=ft.FontWeight.W_800, color=text_colour, style=halo_style(text_colour)),
            ],
            spacing=5,
            tight=True,
        ),
        bgcolor=ft.Colors.with_opacity(0.16, color),
        border_radius=999,
        padding=ft.Padding(left=9, right=9, top=4, bottom=4),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE)) if neutral else None,
    )


# Size reason: over the limits until BACKLOG B38 splits it.
def _percent_chips(season_progress, show_progress, season_color, series_color):
    chips = []
    if season_progress is not None:
        chips.append(_chip(f"{round(season_progress * 100)}%", season_color))
    if show_progress is not None:
        chips.append(_chip(f"{round(show_progress * 100)}%", series_color))
    return ft.Row(chips, spacing=6) if chips else None


# Size reason: over the limits until BACKLOG B38 splits it.
def progress_control(style: str, season_progress, show_progress, season_color: str, series_color: str, *, context: str):
    """Dispatches to the style the user picked (Profile → Home → Progress
    style). `context` is "hero" or "row" — controls sizing/backing so the
    same style reads right in both spots."""
    if season_progress is None and show_progress is None:
        return None
    if style == "capsule":
        height = 8 if context == "hero" else 6
        track = ft.Colors.WHITE_24 if context == "hero" else ft.Colors.OUTLINE_VARIANT
        return _capsule_bar(season_progress, show_progress, season_color, series_color, height, track)
    if style == "chips":
        return _percent_chips(season_progress, show_progress, season_color, series_color)
    size = 64 if context == "hero" else 34
    # hero: white trough against the dark backing circle. row: a trough tied
    # to the theme's own foreground, since the row's flat surface can be
    # light or dark depending on theme.
    track = ft.Colors.WHITE_24 if context == "hero" else ft.Colors.with_opacity(0.24, ft.Colors.ON_SURFACE)
    return _ring_badge(
        season_progress, show_progress, season_color, series_color, size, track, backed=context == "hero"
    )


# Size reason: over the limits until BACKLOG B38 splits it.
def render_hero_card(
    api: ApiClient,
    _,
    *,
    title: str,
    meta_bits: list[str],
    backdrop_url: str | None,
    poster_url: str | None,
    media_type: str,
    is_favorite: bool,
    style: str,
    season_progress: float | None,
    show_progress: float | None,
    season_color: str,
    series_color: str,
    status_color: str,
    watch_label: str,
    on_click=None,
    on_poster_click=None,
    on_watch_click=None,
) -> ft.Container:
    """The featured "continue watching" card: backdrop art, corner poster,
    CONTINUE badge, title/meta, progress indicator, watch-next button.

    Module-level (not a `home_view()` closure) so `home_progress_style_view`
    can render its own style-picker preview with this exact function instead
    of a separate lookalike mockup — the two can't visually drift apart if
    there's only one implementation. Callbacks default to None for that
    preview use: a `None` handler still renders identically to a wired one
    (Flet controls don't dim/grey out for a missing `on_click`), just
    without the click/ink response, which is correct for a non-interactive
    preview card."""
    art = poster_image(
        api,
        backdrop_url or poster_url,
        TYPE_ICONS.get(media_type, ft.Icons.APPS),
        width=None,
        height=None,
        border_radius=0,
        size="w780",
        icon_size=40,
        expand=True,
    )
    corner_poster = poster_image(api, poster_url, TYPE_ICONS.get(media_type, ft.Icons.APPS), width=64, height=96)
    progress_ctrl = progress_control(style, season_progress, show_progress, season_color, series_color, context="hero")
    # "rings" is a compact badge that sits over the empty backdrop space
    # beside the corner poster; capsule/chips are full-width strips that
    # belong in the bottom text column instead (see below). Both slots are
    # always-present `ft.Container`s (not a ternary swapping the whole
    # container in/out) so `set_progress_colors` below has a stable object
    # to reassign `.content` on regardless of style — recoloring never has
    # to touch (and thereby flash/rebuild) the rest of this card, which is
    # otherwise identical between two colors.
    ring_slot = ft.Container(content=progress_ctrl if style == "rings" else None, top=30, left=88)
    strip_slot = (
        ft.Container(content=progress_ctrl, padding=ft.Padding(top=4, bottom=8))
        if style != "rings"
        else ft.Container(height=6)
    )

    def set_progress_colors(new_season_color: str, new_series_color: str) -> None:
        new_ctrl = progress_control(
            style, season_progress, show_progress, new_season_color, new_series_color, context="hero"
        )
        if style == "rings":
            ring_slot.content = new_ctrl
        else:
            strip_slot.content = new_ctrl

    card = ft.Container(
        height=_HERO_HEIGHT,
        border_radius=16,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        on_click=on_click,
        ink=on_click is not None,
        content=ft.Stack(
            [
                ft.Container(content=art, top=0, left=0, right=0, bottom=0),
                ft.Container(
                    gradient=ft.LinearGradient(
                        begin=ft.Alignment.TOP_CENTER,
                        end=ft.Alignment.BOTTOM_CENTER,
                        colors=[
                            ft.Colors.with_opacity(0, ft.Colors.BLACK),
                            ft.Colors.with_opacity(0.9, ft.Colors.BLACK),
                        ],
                        stops=[0.3, 1.0],
                    ),
                    top=0,
                    left=0,
                    right=0,
                    bottom=0,
                ),
                ft.Container(
                    content=corner_poster,
                    top=12,
                    left=12,
                    border_radius=10,
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    on_click=on_poster_click,
                    ink=on_poster_click is not None,
                ),
                ring_slot,
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.FAVORITE, size=16, color=ft.Colors.ERROR)
                            if is_favorite
                            else ft.Container(),
                            ft.Container(
                                content=ft.Text(
                                    _("CONTINUE"),
                                    size=10,
                                    weight=ft.FontWeight.W_800,
                                    color=contrast_on(status_color),
                                ),
                                bgcolor=status_color,
                                border_radius=999,
                                padding=ft.Padding(left=9, right=9, top=4, bottom=4),
                            ),
                        ],
                        spacing=6,
                    ),
                    top=12,
                    right=12,
                ),
                ft.Container(
                    left=14,
                    right=14,
                    bottom=14,
                    content=ft.Column(
                        [
                            ft.Text(
                                title,
                                size=17,
                                weight=ft.FontWeight.W_800,
                                color=ft.Colors.WHITE,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(
                                " · ".join(meta_bits),
                                size=12,
                                color=ft.Colors.WHITE_70,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            )
                            if meta_bits
                            else ft.Container(),
                            strip_slot,
                            ft.Row(
                                [
                                    ft.Container(
                                        content=ft.Row(
                                            [
                                                ft.Icon(ft.Icons.CHECK, size=14, color=contrast_on(status_color)),
                                                ft.Text(
                                                    watch_label,
                                                    size=12,
                                                    weight=ft.FontWeight.W_800,
                                                    color=contrast_on(status_color),
                                                ),
                                            ],
                                            spacing=6,
                                            tight=True,
                                        ),
                                        bgcolor=status_color,
                                        border_radius=999,
                                        padding=ft.Padding(left=14, right=14, top=8, bottom=8),
                                        on_click=on_watch_click,
                                        ink=on_watch_click is not None,
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.END,
                            ),
                        ],
                        spacing=2,
                        tight=True,
                        # Without this the Column shrink-wraps the title/meta
                        # Text children to their own intrinsic width instead of
                        # the width this Container's left=14/right=14 actually
                        # bounds it to (same gotcha documented in explore_view.
                        # py's result_card) — max_lines=1/overflow=ELLIPSIS on
                        # those Texts never had a real width to truncate
                        # against, so long titles ran past the card edge and
                        # got hard-clipped by the card's own ANTI_ALIAS clip
                        # instead of ellipsizing.
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    ),
                ),
            ],
            expand=True,
        ),
    )
    card.data = {"set_progress_colors": set_progress_colors}
    return card


# Size reason: over the limits until BACKLOG B38 splits it.
def render_continuing_row(
    api: ApiClient,
    *,
    title: str,
    meta: str,
    poster_url: str | None,
    media_type: str,
    is_favorite: bool,
    style: str,
    season_progress: float | None,
    show_progress: float | None,
    season_color: str,
    series_color: str,
    watch_tooltip: str,
    on_click=None,
    on_poster_click=None,
    on_watch_click=None,
) -> ft.Container:
    """The compact "also in progress" row. See `render_hero_card` for why
    this is module-level and how the `on_*` defaults double as the
    non-interactive preview mode."""
    art = ft.Container(
        content=poster_image(api, poster_url, TYPE_ICONS.get(media_type, ft.Icons.APPS), width=40, height=60),
        border_radius=6,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        on_click=on_poster_click,
        ink=on_poster_click is not None,
    )
    progress_ctrl = progress_control(style, season_progress, show_progress, season_color, series_color, context="row")
    # Stable slots (see `render_hero_card`'s matching comment) so
    # `set_progress_colors` below can recolor without touching the poster,
    # title, or meta text — only relevant when `progress_ctrl` is even
    # present; a plain, no-progress item never gets a slot at all, same as
    # before this wrapped the raw control.
    ring_slot = ft.Container(content=progress_ctrl)
    strip_slot = ft.Container(content=progress_ctrl, padding=ft.Padding(top=5))

    def set_progress_colors(new_season_color: str, new_series_color: str) -> None:
        new_ctrl = progress_control(
            style, season_progress, show_progress, new_season_color, new_series_color, context="row"
        )
        if style == "rings":
            ring_slot.content = new_ctrl
        else:
            strip_slot.content = new_ctrl

    title_row: list[ft.Control] = [
        ft.Text(
            title,
            size=13,
            weight=ft.FontWeight.W_600,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
        ),
    ]
    if is_favorite:
        title_row.append(ft.Icon(ft.Icons.FAVORITE, size=13, color=ft.Colors.ERROR))
    content_column: list[ft.Control] = [
        ft.Row(title_row, spacing=4),
        ft.Text(
            meta,
            size=11,
            color=ft.Colors.ON_SURFACE_VARIANT,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        ),
    ]
    row_children = [art]
    if style == "rings":
        # rings render as a badge next to the poster, not inside the text column
        if progress_ctrl is not None:
            row_children.append(ring_slot)
    elif progress_ctrl is not None:
        content_column.append(strip_slot)
    row_children.append(
        ft.Column(
            content_column,
            spacing=2,
            expand=True,
            # Same shrink-wrap gotcha as render_hero_card's text column:
            # expand=True gives this Column a definite width from its parent
            # Row, but without STRETCH its own children (the title/meta Text)
            # still size to their own intrinsic width and hard-clip past the
            # row's edge instead of ellipsizing.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
    )
    row_children.append(
        ft.IconButton(
            ft.Icons.CHECK_CIRCLE_OUTLINE,
            icon_color=ft.Colors.PRIMARY,
            tooltip=watch_tooltip,
            on_click=on_watch_click,
        )
    )
    row = ft.Container(
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=10,
        padding=8,
        on_click=on_click,
        ink=on_click is not None,
        content=ft.Row(row_children, spacing=10),
    )
    row.data = {"set_progress_colors": set_progress_colors}
    return row


def season_fraction(item: dict) -> float | None:
    """How much of the next episode's season is watched, 0 to 1. next_episode is the episode to watch next, so the
    ones before it are watched. None when the season's size is unknown."""
    total = item.get("next_season_total_episodes")
    if not total:
        return None
    watched = max(0, (item.get("next_episode") or 1) - 1)
    return min(1.0, watched / total)


def _fetch_home(api: ApiClient, lang: str) -> tuple[bool, dict, list]:
    """The fresh (hero_enabled, progress prefs, items) of the home screen, the account and the list fetched at once."""
    # home_progress_prefs is gated on is_premium, and premium can lapse
    # or get revoked with no client-side action to invalidate a cached
    # entry — trusting a stale cache here would let a lapsed user keep
    # a premium style/colors indefinitely for the life of the app
    # process. So unlike a plain preference, this (and hero_enabled,
    # same call) is always re-derived from a fresh /auth/me here,
    # every visit, same as the item list below. Profile/Premium's
    # cache_invalidate("home") calls still give an instant
    # same-session update instead of waiting for the next visit.
    # independent calls: one round trip, not two
    me_future, items_future = submit_all(
        api.me,
        lambda: api.list_media(
            MediaQuery(status_filter="watching", order_by="last_watched", limit=_MAX_FETCH, lang=lang)
        ),
    )
    try:
        user = me_future.result()
    except Exception:
        log_unread_failures(_log, items_future)  # the caller shows this failure; the list's own failure is logged here
        raise
    fresh_hero = bool(user.get("home_hero_enabled", True))
    premium = bool(user.get("is_premium"))
    fresh_prefs = {
        "style": user.get("home_progress_style", DEFAULT_PROGRESS_STYLE) if premium else DEFAULT_PROGRESS_STYLE,
        "season_color": user.get("home_season_color") if premium else None,
        "series_color": user.get("home_series_color") if premium else None,
        "episode_style": (
            user.get("episode_label_style", DEFAULT_EPISODE_LABEL_STYLE) if premium else DEFAULT_EPISODE_LABEL_STYLE
        ),
    }
    # _MAX_FETCH is the most this view could ever render (a very tall
    # screen, hero off) — how many of these actually show is decided
    # per-render by _visible_row_count, not by what's fetched here.
    return fresh_hero, fresh_prefs, items_future.result()


# Size reason: over the limits until BACKLOG B38 splits it.
def home_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    notify = make_notifier(page)
    body = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)

    def open_detail(item_id: int, media_type: str | None = None):
        page.session.store.set("title_ctx", {"item_id": item_id, "back": "/home", "media_type": media_type})
        page.navigate("/title")

    def open_item(item: dict):
        """Card body → the next episode to watch; the poster thumbnail
        stays the shortcut to the show/title page (wired separately)."""
        season, episode = item.get("next_season"), item.get("next_episode")
        if item["media_type"] == "tv_show" and item.get("title_id") and season is not None and episode is not None:
            page.session.store.set(
                "episode_ctx",
                {
                    "title_id": item["title_id"],
                    "item_id": item["id"],
                    "show_title": shown_title(page, item),
                    "show_poster_url": item.get("poster_url"),
                    "season": season,
                    "episode": episode,
                    "back": "/home",
                },
            )
            page.navigate("/episode")
        else:
            open_detail(item["id"], item["media_type"])

    def watch_next_episode(item: dict, on_done, busy_control: ft.Control | None = None):
        """One tap sends one request: `busy_control` (the tapped button) is disabled until the answer comes back, and a
        tap while it is out is dropped by run_action."""
        stored: dict = {}

        def mark():
            # a film has no episodes: marking it watched is its status change
            if item["media_type"] == "film":
                api.update_media(item["id"], {"status": "completed"})
            else:
                stored.update(mark_next_episode_watched(api, item))

        def marked():
            if is_caught_up(stored):
                notify(_("That was the last episode known so far"))
            on_done()

        run_action(
            page,
            api,
            mark,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=marked,
            busy_control=busy_control,
        )

    def hero_card(item: dict, on_watched) -> ft.Container:
        if item["media_type"] == "book":
            return BookCard(page, api, item, on_changed=on_watched).control()
        se = next_episode_label(item, prefs["episode_style"], page)
        show_progress = (
            min(1.0, (item.get("episodes_watched") or 0) / item["total_episodes"])
            if item.get("total_episodes")
            else None
        )
        season_progress = season_fraction(item)
        return render_hero_card(
            api,
            _,
            title=shown_title(page, item),
            meta_bits=[b for b in (se, item.get("next_episode_name")) if b],
            backdrop_url=item.get("backdrop_url"),
            poster_url=item.get("poster_url"),
            media_type=item["media_type"],
            is_favorite=bool(item.get("is_favorite")),
            style=prefs["style"],
            season_progress=season_progress,
            show_progress=show_progress,
            season_color=prefs["season_color"] or accents(page)["yellow"],
            series_color=prefs["series_color"] or accents(page)["blue"],
            status_color=accents(page)["yellow"],
            watch_label=_("Mark as watched") if item["media_type"] == "film" else _("Mark next episode watched"),
            on_click=lambda e: open_item(item),
            on_poster_click=lambda e: open_detail(item["id"]),
            on_watch_click=lambda e: watch_next_episode(item, on_watched, e.control),
        )

    def continuing_row(item: dict, on_watched) -> ft.Container:
        if item["media_type"] == "book":
            return BookCard(page, api, item, on_changed=on_watched).control()
        se = next_episode_label(item, prefs["episode_style"], page)
        show_progress = (
            min(1.0, (item.get("episodes_watched") or 0) / item["total_episodes"])
            if item.get("total_episodes")
            else None
        )
        season_progress = season_fraction(item)
        return render_continuing_row(
            api,
            title=shown_title(page, item),
            meta=" · ".join(b for b in (se, item.get("next_episode_name")) if b),
            poster_url=item.get("poster_url"),
            media_type=item["media_type"],
            is_favorite=bool(item.get("is_favorite")),
            style=prefs["style"],
            season_progress=season_progress,
            show_progress=show_progress,
            season_color=prefs["season_color"] or accents(page)["yellow"],
            series_color=prefs["series_color"] or accents(page)["blue"],
            watch_tooltip=_("Mark as watched") if item["media_type"] == "film" else _("Watched next episode"),
            on_click=lambda e: open_item(item),
            on_poster_click=lambda e: open_detail(item["id"]),
            on_watch_click=lambda e: watch_next_episode(item, on_watched, e.control),
        )

    # "Continue-watching hero" preference (Profile → Home) — off falls back
    # to every in-progress item rendered as a plain row, no featured card.
    hero_enabled = [True]
    # Progress-indicator style/colors (Profile → Home → Progress style, and
    # Premium → Style for the colors). Free default: rings, theme accents.
    prefs = {
        "style": DEFAULT_PROGRESS_STYLE,
        "season_color": None,
        "series_color": None,
        "episode_style": DEFAULT_EPISODE_LABEL_STYLE,
    }

    last_items: list[dict] = []
    loaded = [False]
    # One-shot defensive nudge for the very first paint: Flet's web/desktop
    # client has occasionally shown a blank frame on this screen's first
    # render (no Python-side exception, so it isn't a fetch/logic bug — a
    # client-side canvas race), only resolved by a second full re-render
    # from navigating away and back. A cheap follow-up page.update() shortly
    # after the first real render does the same thing automatically instead
    # of leaving the user stuck until they notice and navigate manually.
    _first_paint_kicked = [False]

    def _kick_first_paint() -> None:
        if _first_paint_kicked[0]:
            return
        _first_paint_kicked[0] = True
        timer = threading.Timer(0.4, lambda: page.run_thread(page.update))
        timer.daemon = True  # never holds the app open on quit
        timer.start()

    # Size reason: over the limits until BACKLOG B38 splits it.
    def render(items: list[dict]) -> None:
        last_items[:] = items
        loaded[0] = True
        if not items:
            body.controls = [
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Icon(ft.Icons.PLAY_CIRCLE_OUTLINE, size=48, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(_("Nothing in progress"), size=16, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                _("Pick something up on your library to see it here."),
                                size=13,
                                text_align=ft.TextAlign.CENTER,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                            ft.FilledTonalButton(
                                _("Library"),
                                icon=ft.Icons.VIDEO_LIBRARY_OUTLINED,
                                on_click=lambda e: page.navigate("/library"),
                            ),
                        ],
                        spacing=10,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=40,
                    expand=True,
                )
            ]
            page.update()
            _kick_first_paint()
            return

        refresh_ref = {"fn": lambda: None}
        refresh_ref["fn"] = lambda: page.run_thread(refresh)
        n = _visible_row_count(page, hero_enabled[0])

        if hero_enabled[0]:
            controls: list[ft.Control] = [_guarded_row(hero_card, items[0], refresh_ref["fn"])]
            rest = items[1 : 1 + n]
            if rest:
                controls.append(
                    ft.Container(
                        content=ft.Text(
                            _("ALSO IN PROGRESS"),
                            size=11,
                            weight=ft.FontWeight.W_800,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        padding=ft.Padding(top=6, bottom=2),
                    )
                )
                controls.extend(_guarded_row(continuing_row, it, refresh_ref["fn"]) for it in rest)
        else:
            controls = [_guarded_row(continuing_row, it, refresh_ref["fn"]) for it in items[:n]]
        controls.append(
            ft.Container(
                content=ft.TextButton(_("See full library →"), on_click=lambda e: page.navigate("/library")),
                alignment=ft.Alignment.CENTER,
            )
        )
        body.controls = controls
        page.update()
        _kick_first_paint()

    # If the very first load fails (backend mid-restart, a dropped
    # connection right as the app starts) and nothing has ever painted,
    # refresh() below used to just give up — the spinner stays up forever
    # until the user notices and manually navigates away and back. Retried
    # a few times with backoff instead, same shape as
    # events_stream.py's reconnect loop. The check runs again when each timer
    # fires, not only when it is scheduled: a retry that comes due after
    # something rendered or after the user left this screen does nothing.
    _RETRY_BACKOFFS_S = (2.0, 5.0, 10.0)
    _retry = {"attempt": 0}

    def _retry_wanted() -> bool:
        return not loaded[0] and api.token is not None and page.route == "/home"

    def _fire_retry() -> None:
        if _retry_wanted():
            page.run_thread(refresh)

    def _retry_if_stuck() -> bool:
        """True if another attempt was scheduled — callers use this to know
        whether giving up here should also repaint an error state, or leave
        that to the retry that's still coming."""
        if not _retry_wanted():
            return False
        attempt = _retry["attempt"]
        if attempt >= len(_RETRY_BACKOFFS_S):
            return False
        _retry["attempt"] = attempt + 1
        timer = threading.Timer(_RETRY_BACKOFFS_S[attempt], _fire_retry)
        timer.daemon = True  # a pending retry must never hold the app open on quit
        timer.start()
        return True

    def _guarded_row(build, item: dict, on_watched) -> ft.Control:
        """One item's row, or a line saying it could not be shown: a bad item must not blank the whole list."""
        try:
            return build(item, on_watched)
        except Exception:
            _log.error("could not draw the home row of item %r", item.get("id"), exc_info=True)
            return ft.Text(tr(page)("This item couldn't be shown"), color=text_error())

    def _show_load_error(message: str) -> None:
        """The error that replaces the spinner when nothing has painted, with a "Try again" that starts a fresh round of
        attempts."""
        body.controls = [
            ft.Text(message, color=text_error()),
            ft.TextButton(tr(page)("Try again"), on_click=lambda e: _try_again()),
        ]
        page.update()

    def _try_again() -> None:
        _retry["attempt"] = 0
        body.controls = [loading_row(page)]
        page.update()
        page.run_thread(refresh)

    # newest refresh wins: several can overlap (a watched tap, a retry timer, "Try again"), and an older answer must
    # neither overwrite the newer list in the "home" cache nor put its error on screen (same as Explore's `latest`)
    latest = {"token": None}

    def _refresh_failed(err: Exception, cached, token: object) -> None:
        if isinstance(err, ApiError) and handle_401(page, api, err):
            return
        if latest["token"] is not token:
            return  # a newer refresh is on its way and decides what is shown
        retrying = _retry_if_stuck()
        if cached is None:
            message = api_error_message(err, _)  # logs the failure, whether or not another attempt is coming
            # retry budget exhausted with nothing ever painted — leaving
            # `body` on the spinner here means it stays that way forever,
            # since nothing else will repaint this screen on its own.
            # The inline error is the one notice: no toast on top of it.
            if not retrying:
                _show_load_error(message)
        else:
            # the last-known list stays on screen; say the refresh did not happen, once the attempts are spent
            log_api_failure(_log, "could not refresh the home list")
            if not retrying and page.route == "/home":  # no toast once the reader has left Home
                notify(_("Could not refresh the list"), error=True)

    def refresh():
        token = latest["token"] = object()
        cached = api.cache_get("home")
        if cached is not None:
            hero_enabled[0], fresh_prefs, items = cached
            prefs.update(fresh_prefs)
            render(items)  # paint the last-known home instantly, then refresh below
        try:
            fresh_hero, fresh_prefs, items = _fetch_home(api, get_lang(page))
        except Exception as err:
            _refresh_failed(err, cached, token)
            return
        if latest["token"] is not token:
            return  # a newer refresh answered or will: this list must not reach the cache or the screen
        _retry["attempt"] = 0
        if api.cache_set_changed("home", (fresh_hero, fresh_prefs, items)):
            hero_enabled[0] = fresh_hero
            prefs.update(fresh_prefs)
            render(items)  # unchanged data keeps the rows already on screen

    view = themed_view(
        page,
        route="/home",
        appbar=ft.AppBar(
            leading=home_button(page, tooltip=_("Home"), auto_draw=True),
            title=ft.Text(_("Home")),
            actions=[
                ft.IconButton(
                    ft.Icons.NOTIFICATIONS_NONE,
                    tooltip=_("Notifications"),
                    on_click=lambda e: page.navigate("/notifications"),
                )
            ],
        ),
        # Home has no nav-bar slot of its own (see nav.py) — no destination
        # is highlighted while on this screen.
        bottom_appbar=build_home_bottom_bar(page),
        controls=[ft.Container(content=body, padding=ft.Padding(left=12, right=12, top=6), expand=True)],
    )

    # rotate/resize (or a desktop window drag) changes how many rows fit —
    # re-render off the already-fetched list rather than refetching. Routed
    # through run_thread like refresh()'s own call to render() below: render()
    # calls poster_image() per row, which does a synchronous disk-cache stat
    # per poster — inline on the resize/rotate event thread that would jank
    # the gesture itself, especially on a rapid window drag.
    def _on_resize(e) -> None:
        if page.route != "/home":  # left this screen: drop the handler instead of repainting it
            page.on_resize = None
            return
        if loaded[0]:
            page.run_thread(render, last_items)

    page.on_resize = _on_resize

    body.controls = [loading_row(page)]
    page.run_thread(refresh)
    return view
