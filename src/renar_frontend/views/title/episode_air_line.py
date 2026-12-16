#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>

The air line under an episode's title: a yellow "Unaired · date" callout for an episode not yet on air, a plain
date otherwise. Split from episode_header.py; its colour is read against the still the line sits on, when there is one.
"""

import flet as ft

from branding import name_color_on
from branding.name_contrast import named_hex
from branding.text_colors import text_accent
from branding.themes import accents
from i18n import tr
from media_labels import format_air_date, is_future_episode
from views.title.episode_state import ScreenPort
from views.ui import halo_style


def unaired_colour(page: ft.Page, on_still: bool) -> str:
    """The yellow of an unaired line. Over a still it sits on the scrimmed image, so it is read against that scrim
    (light themes included); without a still it is read against the app's surface."""
    if on_still:
        return name_color_on(page, named_hex(accents(page)["yellow"]), on_image=True)
    return text_accent(page, "yellow")


def air_date_banner(screen: ScreenPort, ep: dict, still_url: str | None) -> tuple[ft.Text, str]:
    """The air line under the title: a yellow "Unaired · date" callout for an episode not yet on air (a plain date
    otherwise). The disabled watched-checkmark is a quiet guard, not a label a viewer would notice at a glance, so
    this line is what says it is unaired."""
    _ = tr(screen.page)
    unaired_ep = is_future_episode(ep.get("air_date"))
    aired_on = format_air_date(ep["air_date"], _) if ep.get("air_date") else ""
    muted_color = ft.Colors.WHITE_70 if still_url else ft.Colors.ON_SURFACE_VARIANT
    text = ft.Text(
        f"{_('Unaired')} · {aired_on}" if unaired_ep else aired_on,
        size=13,
        color=unaired_colour(screen.page, bool(still_url)) if unaired_ep else muted_color,
        style=halo_style(accents(screen.page)["yellow"]) if unaired_ep else None,
        weight=ft.FontWeight.W_600 if unaired_ep else None,
    )
    return text, aired_on
