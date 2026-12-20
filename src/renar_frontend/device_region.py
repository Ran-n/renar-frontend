#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:06.610391
Revised: 2026/12/20 17:57:06.610391

The countries of the device's languages ("ES" of es-ES), so the platforms offered there can be listed first. Only the
region of the language settings is read, never a location.
"""

import logging
import re

import flet as ft

_log = logging.getLogger(__name__)

_COUNTRY = re.compile(r"[A-Z]{2}")
# the server takes ten at most; nobody has more than a few
MAX_COUNTRIES = 5


async def device_countries(page: ft.Page) -> tuple[str, ...]:
    """The distinct two-letter countries of the device's languages, in its order; none when it can't tell."""
    try:
        info = await page.get_device_info()
    except Exception:
        _log.warning("could not read the device's languages: platforms keep their general order", exc_info=True)
        return ()
    codes = [locale.country_code for locale in (info.locales if info is not None else None) or []]
    return tuple(dict.fromkeys(code for code in codes if code and _COUNTRY.fullmatch(code)))[:MAX_COUNTRIES]
