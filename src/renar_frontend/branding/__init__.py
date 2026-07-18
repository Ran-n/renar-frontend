#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:29.396407
Revised: 2026/07/18 13:28:35.910084

App logo and badge artwork embedded as base64 so they render regardless of
asset serving.
"""

import base64
import logging
import weakref
from pathlib import Path

_log = logging.getLogger(__name__)

_ASSETS = Path(__file__).parent.parent / "assets"

# Image.src is a plain data URI that Flet never re-resolves on page.update()
# the way theme-color tokens (ft.Colors.PRIMARY, ...) are, so a logo built
# under one theme keeps that theme's PNG baked in forever unless something
# flips it explicitly. Track every mounted logo per page (weakly, so views
# popped off page.views don't leak) and let apply_theme() re-point them.
_page_logos: weakref.WeakKeyDictionary[object, weakref.WeakSet] = weakref.WeakKeyDictionary()


def _asset_b64(filename: str) -> str | None:
    try:
        return base64.b64encode((_ASSETS / filename).read_bytes()).decode()
    except OSError:
        _log.warning("branding asset missing: %s", filename, exc_info=True)
        return None


LOGO_B64: str | None = _asset_b64("icon.png")
LOGO_LIGHT_B64: str | None = _asset_b64("icon_light.png")
_PREMIUM_BADGE_B64 = _asset_b64("badge_premium.svg")
_VERIFIED_BADGE_B64 = _asset_b64("badge_verified.svg")


def logo(size: int, page=None) -> object:
    """App logo, dark-mark variant by default (matches the app icon).

    Pass `page` so a light-theme page (white/light background) gets the
    light-background variant (dark mark) instead of the dark-bg reversed
    mark, which would otherwise wash out.
    """
    import flet as ft

    on_light = page is not None and page.theme_mode == ft.ThemeMode.LIGHT
    b64 = (LOGO_LIGHT_B64 if on_light else LOGO_B64) or LOGO_B64
    if b64:
        img = ft.Image(src=b64, width=size, height=size)
        if page is not None:
            _page_logos.setdefault(page, weakref.WeakSet()).add(img)
        return img
    return ft.Icon(ft.Icons.PLAY_CIRCLE, size=size)


def sync_logo_theme(page) -> None:
    """Re-point every logo mounted on `page` at the light/dark PNG matching
    its current theme_mode. Call after changing page.theme_mode so logos
    built under the previous theme don't keep showing the wrong variant."""
    import flet as ft

    logos = _page_logos.get(page)
    if not logos:
        return
    on_light = page.theme_mode == ft.ThemeMode.LIGHT
    b64 = (LOGO_LIGHT_B64 if on_light else LOGO_B64) or LOGO_B64
    if not b64:
        return
    for img in logos:
        img.src = b64


def primary_button(icon, tooltip: str, on_click=None, width: int = 320) -> object:
    """Wide filled icon button used for a page's main action (log in, save…)."""
    import flet as ft

    return ft.IconButton(
        icon,
        tooltip=tooltip,
        icon_size=28,
        width=width,
        height=48,
        style=ft.ButtonStyle(
            bgcolor=ft.Colors.PRIMARY, color=ft.Colors.ON_PRIMARY, shape=ft.RoundedRectangleBorder(radius=8)
        ),
        on_click=on_click,
    )


def avatar(user: dict, radius: int, api=None) -> object:
    """Round profile picture, or an initial when the user has none.

    `user["avatar"]` is a backend URL path (/images/<hash>); the bytes are
    fetched server-side through the api client and embedded base64.
    Premium users with a ring_color (already blanked server-side when
    premium lapses) get a colored ring around it.
    """
    import flet as ft

    b64 = api.image_b64(user.get("avatar")) if api else None
    if b64:
        d = radius * 2
        pic = ft.Container(
            content=ft.Image(src=b64, width=d, height=d, fit=ft.BoxFit.COVER),
            width=d,
            height=d,
            border_radius=radius,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        )
    else:
        pic = ft.CircleAvatar(
            content=ft.Text((user.get("username") or "?")[:1].upper(), size=max(12, int(radius * 0.75))),
            radius=radius,
        )
    ring = user.get("ring_color")
    if not ring:
        return pic
    return ft.Container(
        content=pic,
        padding=max(1, radius // 12),
        border=ft.Border.all(max(2, radius // 10), ring),
        border_radius=radius * 2,
    )


# Badges are fixed brand artwork, not theme colors: the same gold and blue
# SVGs on every theme, like every other platform's badges. The plain-color
# font icons only appear if the SVG assets are missing.
_PREMIUM_BADGE_COLOR = "#FFB224"
_VERIFIED_BADGE_COLOR = "#0090FF"


def _badge_image(b64: str | None, fallback_icon, fallback_color: str, size: int, tooltip: str | None) -> object:
    import flet as ft

    if b64:
        return ft.Image(src=b64, width=size, height=size, fit=ft.BoxFit.CONTAIN, tooltip=tooltip)
    return ft.Icon(fallback_icon, size=size, color=fallback_color, tooltip=tooltip)


def premium_icon(size: int = 20, tooltip: str | None = None) -> object:
    """The premium crown on its own, for menus and buttons that point at the
    premium page (the username badge comes from badge_icon instead)."""
    import flet as ft

    return _badge_image(_PREMIUM_BADGE_B64, ft.Icons.AUTO_AWESOME, _PREMIUM_BADGE_COLOR, size, tooltip)


def locked_premium_icon(size: int = 24, tooltip: str | None = None) -> object:
    """Crown + lock badge, for a premium feature a free account can't use yet
    (as opposed to premium_icon, which just points at the premium page)."""
    import flet as ft

    crown = ft.Icon(ft.Icons.WORKSPACE_PREMIUM, size=size, color=ft.Colors.ON_SURFACE_VARIANT)
    lock_size = max(10, round(size * 0.5))
    lock_badge = ft.Container(
        content=ft.Icon(ft.Icons.LOCK, size=round(lock_size * 0.65), color=ft.Colors.ON_SURFACE_VARIANT),
        width=lock_size,
        height=lock_size,
        border_radius=lock_size,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border=ft.Border.all(1, ft.Colors.SURFACE),
        alignment=ft.Alignment.CENTER,
        right=-lock_size * 0.15,
        bottom=-lock_size * 0.15,
    )
    return ft.Stack(
        [crown, lock_badge],
        width=size,
        height=size,
        tooltip=tooltip,
    )


def badge_icon(user: dict, size: int = 14, _=None) -> object | None:
    """The single badge next to a username (server sends at most one:
    verified replaces premium). None for users without one."""
    import flet as ft

    badge = user.get("badge")
    if badge == "verified":
        img = _badge_image(
            _VERIFIED_BADGE_B64, ft.Icons.VERIFIED, _VERIFIED_BADGE_COLOR, size, _("Verified") if _ else None
        )
    elif badge == "premium":
        img = _badge_image(
            _PREMIUM_BADGE_B64, ft.Icons.AUTO_AWESOME, _PREMIUM_BADGE_COLOR, size, _("Premium") if _ else None
        )
    else:
        return None
    # Rows center the badge on the text's full line box, which reads as
    # floating above lowercase-heavy names; nudge it down to the glyphs'
    # optical center (offset is a fraction of the control's own height).
    img.offset = ft.Offset(0, 0.08)
    return img


def display_user(user: dict) -> dict:
    """/auth/me returns the stored colors and background even while premium
    is lapsed (so the style picker can show the saved choice); blank them for
    rendering so the owner sees exactly what everyone else sees. Public
    payloads arrive already blanked — passing them through here is a no-op."""
    if user.get("is_premium", True):
        return user
    return {**user, "ring_color": None, "name_color": None, "background": None}


def tappable_avatar(user: dict, radius: int, api, on_tap, *, camera_badge: bool = False) -> object:
    """Avatar wrapped in a GestureDetector for tap-to-edit interactions.

    Pass ``camera_badge=True`` (edit-profile view) to overlay a camera icon in
    the bottom-right corner so the tap affordance is visually obvious. Badge
    dimensions are derived from ``radius`` so the proportions stay consistent
    across different avatar sizes.
    """
    import flet as ft

    pic = avatar(user, radius, api)
    if camera_badge:
        badge_size = max(24, round(radius * 0.64))
        pic = ft.Stack(
            [
                pic,
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.PHOTO_CAMERA,
                        size=round(badge_size * 0.5),
                        color=ft.Colors.ON_PRIMARY,
                    ),
                    width=badge_size,
                    height=badge_size,
                    bgcolor=ft.Colors.PRIMARY,
                    border_radius=badge_size // 2,
                    alignment=ft.Alignment.CENTER,
                    right=0,
                    bottom=0,
                ),
            ],
            width=radius * 2,
            height=radius * 2,
        )
    return ft.GestureDetector(content=pic, on_tap=on_tap, mouse_cursor=ft.MouseCursor.CLICK)


def profile_header_stack(user: dict, api, foreground, padding=None) -> object:
    """Profile header that renders a background image (premium flair) when present.

    When ``user["background"]`` is set and the image can be fetched, the
    foreground (avatar + username Column, etc.) is overlaid on a full-bleed
    background image with a semi-transparent dark scrim for legibility.
    Falls back to a plain centred Container — identical to the pre-background
    layout — when there is no background image.

    The header sizes itself to the foreground's natural height rather than
    clipping to a fixed height, so callers that add extra rows (follow
    button, watch-time line, ...) never get their content cut off or pushed
    out of reach. Foreground text/icons that use theme colour roles
    (``ON_SURFACE_VARIANT``, ``PRIMARY``, ...) are forced to light,
    scrim-safe variants so they stay readable regardless of the app's
    light/dark theme or the background image's own colours.

    ``padding`` defaults to ``ft.Padding(top=12, bottom=4)`` (matching the
    own-profile header).  Pass an int (e.g. ``10``) for the other-user header.
    """
    import flet as ft

    if padding is None:
        padding = ft.Padding(top=12, bottom=4)

    bg_url = user.get("background")
    b64 = api.image_b64(bg_url) if (api and bg_url) else None

    if not b64:
        return ft.Container(
            content=foreground,
            padding=padding,
            alignment=ft.Alignment.CENTER,
        )

    # The scrim is always dark, so force theme-role colours used by the
    # foreground to light, scrim-safe values instead of whatever the app's
    # active (possibly light) theme would otherwise resolve them to.
    on_scrim_theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            on_surface=ft.Colors.WHITE,
            on_surface_variant=ft.Colors.WHITE_70,
            primary=ft.Colors.WHITE,
        )
    )

    # Background image and scrim are absolutely positioned to fill the
    # Stack's bounds; the foreground is a normal (non-positioned) child, so
    # the Stack sizes itself to fit the foreground's actual content instead
    # of clipping it to a fixed height.
    bg_layer = ft.Container(
        content=ft.Image(src=b64, fit=ft.BoxFit.COVER, expand=True),
        top=0,
        left=0,
        right=0,
        bottom=0,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )
    scrim = ft.Container(
        bgcolor=ft.Colors.BLACK,
        opacity=0.6,
        top=0,
        left=0,
        right=0,
        bottom=0,
    )
    fg_layer = ft.Container(
        content=foreground,
        alignment=ft.Alignment.CENTER,
        padding=padding,
        theme=on_scrim_theme,
        theme_mode=ft.ThemeMode.LIGHT,
    )
    return ft.Container(
        content=ft.Stack([bg_layer, scrim, fg_layer], alignment=ft.Alignment.CENTER),
        border_radius=12,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )


_HALO_OFFSETS = [(-1, -1), (1, -1), (-1, 1), (1, 1)]

# Saturated palette accents (red, blue, teal, ...) already read as color on
# both the light and dark theme, per premium.PALETTE's own design intent —
# only the true neutrals (black/white/grey) risk vanishing into a same-toned
# surface, so only those get the halo treatment.
_NEUTRAL_SATURATION_THRESHOLD = 0.15


def needs_halo(name_color: str) -> bool:
    import colorsys

    hex_color = name_color.lstrip("#")
    if len(hex_color) != 6:
        return False
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4))
    _, _, saturation = colorsys.rgb_to_hls(r, g, b)
    return saturation < _NEUTRAL_SATURATION_THRESHOLD


def _name_halo():
    """A soft, blurred glow (not a hard-edged stroke) behind neutral-colored
    names, so black/white/grey text stays readable instead of blending into
    a same-toned surface."""
    import flet as ft

    on_surface = ft.Colors.with_opacity(0.5, ft.Colors.ON_SURFACE)
    return ft.TextStyle(
        shadow=[ft.BoxShadow(blur_radius=3, offset=offset, color=on_surface) for offset in _HALO_OFFSETS]
    )


def username_controls(
    user: dict, size: int = 13, weight=None, badge_size: int = 14, _=None, expand: bool = False
) -> list:
    """Username text (in the user's premium name color, when set) followed by
    their badge icon — splice into any Row next to other content.

    Pass expand=True when the row also has other content after the username
    (a badge, a date, ...) so a long username gets bounded width and ellipsis
    instead of overflowing/overlapping that trailing content."""
    import flet as ft

    name_color = user.get("name_color")
    controls: list = [
        ft.Text(
            user.get("username") or "",
            size=size,
            weight=weight or ft.FontWeight.W_600,
            color=name_color,
            style=_name_halo() if name_color and needs_halo(name_color) else None,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=expand,
        )
    ]
    badge = badge_icon(user, size=badge_size, _=_)
    if badge is not None:
        controls.append(badge)
    return controls
