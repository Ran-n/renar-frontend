#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:45:28.321602
Revised: 2026/12/20 21:42:17.525403

Where a watch happened, as data and as a mark (item 53): the screen and the
platform of a watch row, this session's platforms (fetched once), their order
in the picker, and the logo or icon with the name that the chip and the diary show.
"""

import logging
import threading
import weakref

import flet as ft

from api_client import ApiClient
from api_params import WatchPlaceKey
from branding import edge_halo
from views.ui import poster_image

_log = logging.getLogger(__name__)

# the screens, each with its icon and label (a translation key)
SCREENS = {
    "tv": (ft.Icons.TV, "TV"),
    "computer": (ft.Icons.COMPUTER, "Computer"),
    "tablet": (ft.Icons.TABLET_ANDROID, "Tablet"),
    "phone": (ft.Icons.SMARTPHONE, "Phone"),
    "cinema": (ft.Icons.THEATERS, "Cinema"),
}
# the platforms that are no streaming service, in the picker's order: the server's `own` mark, the icon, and the label
# (a translation key; None for a product, which keeps its own name)
OWN_PLATFORMS = {
    "plex": (ft.Icons.DNS_OUTLINED, None),
    "jellyfin": ("platforms/jellyfin.svg", None),
    "emby": ("platforms/emby.svg", None),
    "kodi": ("platforms/kodi.svg", None),
    "pirated": (ft.Icons.SAILING_OUTLINED, "Pirated"),
    "broadcast": (ft.Icons.LIVE_TV, "TV channel"),
    "disc": (ft.Icons.ALBUM_OUTLINED, "Disc"),
    "file": (ft.Icons.VIDEO_FILE_OUTLINED, "File"),
    "other": (ft.Icons.MORE_HORIZ, "Other"),
}
STREAMING_ICON = ft.Icons.SMART_DISPLAY_OUTLINED
EMPTY_ICON = ft.Icons.ADD_LOCATION_ALT_OUTLINED

_providers: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
_providers_lock = threading.Lock()


def place_of(row: dict | None) -> WatchPlaceKey | None:
    """The screen and platform of a watch row; None when there is no watch, or
    the server is too old to keep the two apart."""
    if row is None or "screen" not in row:
        return None
    return WatchPlaceKey(row["screen"], row.get("provider_id"))


def known_providers(api: ApiClient) -> list[dict] | None:
    """This session's platforms when already fetched, else None (nothing is sent)."""
    with _providers_lock:
        return _providers.get(api)


def session_providers(api: ApiClient) -> list[dict]:
    """The platforms, fetched once per session. Blocking: call it off
    the UI loop. A failure raises and is not kept, so the next call tries again;
    nor is a list without the catalog's services."""
    cached = known_providers(api)
    if cached is not None:
        return cached
    providers = api.streaming_providers()
    if any(p.get("own") is None for p in providers):
        with _providers_lock:
            _providers[api] = providers
    else:  # the catalog was down: the platforms it lists are missing, so they are asked again at the next opening
        _log.info("only the platforms that need no catalog were listed: not kept")
    return providers


def service_name(service: dict, _) -> str:
    """A platform's name: ours in the app's language, a product's as it is."""
    label = OWN_PLATFORMS.get(service.get("own"), (None, None))[1]
    return _(label) if label else service["name"]


def ordered_services(providers: list[dict], first: list[int], _, *, query: str = "") -> list[dict]:
    """The platforms in `first` (the chosen one, then those used before), then the server's order; only names
    containing `query` (any case) when one is typed. One per name: the catalog lists some services twice, once per
    group of countries, and the one kept is the one that comes first here, so a chosen one is never dropped."""
    by_id = {p["id"]: p for p in providers}
    needle = query.strip().casefold()
    kept: dict[str, dict] = {}
    for service in (*(by_id[i] for i in first if i in by_id), *providers):
        name = service_name(service, _).casefold()
        if needle in name:
            kept.setdefault(name, service)
    return list(kept.values())


def find_service(where: WatchPlaceKey, providers: list[dict] | None) -> dict | None:
    return next((p for p in providers or [] if p["id"] == where.provider_id), None)


def platform_name(where: WatchPlaceKey, providers: list[dict] | None, _) -> str | None:
    if where.provider_id is None:
        return None
    service = find_service(where, providers)
    return service_name(service, _) if service else _("Streaming")


def screen_name(where: WatchPlaceKey, _) -> str | None:
    return _(SCREENS[where.screen][1]) if where.screen in SCREENS else None


def place_name(where: WatchPlaceKey, providers: list[dict] | None, _) -> str:
    """Both facts in words: "Netflix · TV", either alone, or "Where?"."""
    return " · ".join(filter(None, (platform_name(where, providers, _), screen_name(where, _)))) or _("Where?")


def service_mark(api: ApiClient, service: dict | None, size: int) -> ft.Control:
    """A platform's logo, or its icon. A logo gets a hairline halo, so a dark logo
    on a dark theme (or a light one on a light theme) keeps an edge."""
    if service and service.get("logo_url"):
        return logo_tile(api, service["logo_url"], size)
    icon = OWN_PLATFORMS.get((service or {}).get("own"), (STREAMING_ICON, None))[0]
    if isinstance(icon, str):
        return ft.Image(src=icon, width=size, height=size, border_radius=_corner(size))
    return ft.Icon(icon, size=size)


def place_mark(api: ApiClient, where: WatchPlaceKey, providers: list[dict] | None, *, size: int = 20) -> ft.Control:
    """The platform's mark; the screen's icon when no platform is said."""
    if where.provider_id is not None:
        return service_mark(api, find_service(where, providers), size)
    if where.screen in SCREENS:
        return ft.Icon(SCREENS[where.screen][0], size=size)
    return ft.Icon(EMPTY_ICON, size=size, color=ft.Colors.ON_SURFACE_VARIANT)


def place_marks(
    api: ApiClient, where: WatchPlaceKey, providers: list[dict] | None, *, size: int = 20
) -> list[ft.Control]:
    """The platform's mark, and the screen's small icon after it when both are said."""
    marks = [place_mark(api, where, providers, size=size)]
    if where.provider_id is not None and where.screen in SCREENS:
        marks.append(ft.Icon(SCREENS[where.screen][0], size=size - 4, color=ft.Colors.ON_SURFACE_VARIANT))
    return marks


def _corner(size: int) -> int:
    return max(4, size // 5)


def logo_tile(api: ApiClient, logo_url: str, size: int) -> ft.Control:
    tile = poster_image(api, logo_url, STREAMING_ICON, width=size, height=size, size=None, border_radius=_corner(size))
    tile.shadow = edge_halo()
    return tile


# Size reason: over the limits until BACKLOG B36 splits it.
def diary_place_mark(api: ApiClient, entry: dict, providers: list[dict] | None, _) -> ft.Control | None:
    """The diary row's place: its marks with the names as tooltip; None when not said."""
    where = place_of(entry)
    if where is None or where == WatchPlaceKey():
        return None
    marks = ft.Row(place_marks(api, where, providers, size=18), spacing=4, tight=True)
    return ft.Container(content=marks, tooltip=place_name(where, providers, _))
