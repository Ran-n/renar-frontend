#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/01 10:45:28.321602
Revised: 2026/12/07 17:22:57.580295

Where a watch happened, as data and as a mark (item 53): the place of a watch
row, this session's streaming services (fetched once), their order in the
picker, and the logo or icon with the name that the chip and the diary show.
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

# the fixed places, each with its icon and label (a translation key)
PLACES = {
    "cinema": (ft.Icons.THEATERS, "Cinema"),
    "tv": (ft.Icons.TV, "TV"),
    "disc": (ft.Icons.ALBUM, "Disc"),
    "file": (ft.Icons.VIDEO_FILE_OUTLINED, "File"),
    "other": (ft.Icons.MORE_HORIZ, "Other"),
}
STREAMING_ICON = ft.Icons.SMART_DISPLAY_OUTLINED
EMPTY_ICON = ft.Icons.ADD_LOCATION_ALT_OUTLINED
# services listed at once: the search field finds the rest
MAX_SERVICES_SHOWN = 30

_providers: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
_providers_lock = threading.Lock()


def place_of(row: dict | None) -> WatchPlaceKey | None:
    """The place of a watch row; None when there is no watch, or the server is
    older than item 66 and sends no place field."""
    if row is None or "place" not in row:
        return None
    return WatchPlaceKey(row["place"], row.get("provider_id"))


def known_providers(api: ApiClient) -> list[dict] | None:
    """This session's services when already fetched, else None (nothing is sent)."""
    with _providers_lock:
        return _providers.get(api)


def session_providers(api: ApiClient) -> list[dict]:
    """The streaming services, fetched once per session. Blocking: call it off
    the UI loop. A failure raises and is not kept, so the next call tries again."""
    cached = known_providers(api)
    if cached is not None:
        return cached
    providers = api.streaming_providers()
    with _providers_lock:
        _providers[api] = providers
    return providers


def ordered_services(providers: list[dict], remembered: list[int], query: str = "") -> list[dict]:
    """The services used before first (most recent first), then the server's
    order; only names containing `query` (any case) when one is typed."""
    by_id = {p["id"]: p for p in providers}
    first = [by_id[i] for i in remembered if i in by_id]
    rest = [p for p in providers if p["id"] not in set(remembered)]
    needle = query.strip().casefold()
    return [p for p in (*first, *rest) if needle in p["name"].casefold()]


def place_name(where: WatchPlaceKey, providers: list[dict] | None, _) -> str:
    """What the chip and the diary's tooltip say."""
    if where.place is None:
        return _("Where?")
    if where.place == "streaming":
        service = next((p for p in providers or [] if p["id"] == where.provider_id), None)
        return service["name"] if service else _("Streaming")
    return _(PLACES.get(where.place, (None, "Other"))[1])


# Size reason: over the limits until BACKLOG B36 splits it.
def place_mark(api: ApiClient, where: WatchPlaceKey, providers: list[dict] | None, size: int = 20) -> ft.Control:
    """The service's logo, or the place's icon. A logo gets a hairline halo, so
    a dark logo on a dark theme (or a light one on a light theme) keeps an edge."""
    if where.place == "streaming":
        service = next((p for p in providers or [] if p["id"] == where.provider_id), None)
        if service and service.get("logo_url"):
            return logo_tile(api, service["logo_url"], size)
        return ft.Icon(STREAMING_ICON, size=size)
    icon = PLACES[where.place][0] if where.place in PLACES else EMPTY_ICON
    return ft.Icon(icon, size=size, color=ft.Colors.ON_SURFACE_VARIANT if where.place is None else None)


def logo_tile(api: ApiClient, logo_url: str, size: int) -> ft.Control:
    tile = poster_image(api, logo_url, STREAMING_ICON, width=size, height=size, size=None, border_radius=4)
    tile.shadow = edge_halo()
    return tile


# Size reason: over the limits until BACKLOG B36 splits it.
def diary_place_mark(api: ApiClient, entry: dict, providers: list[dict] | None, _) -> ft.Control | None:
    """The diary row's place: its mark with the name as tooltip; None when not said."""
    where = place_of(entry)
    if where is None or where.place is None:
        return None
    return ft.Container(content=place_mark(api, where, providers, 18), tooltip=place_name(where, providers, _))
