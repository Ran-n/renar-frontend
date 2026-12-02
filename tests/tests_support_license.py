#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 17:57:28.197185
Revised: 2026/11/29 17:57:28.197185

Shared test helpers for the two About license pages (test_license_view.py and
test_third_party_licenses_view.py): a synchronous fake page and the texts a control shows.
"""

from types import SimpleNamespace

import flet as ft


def fake_license_page() -> SimpleNamespace:
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.update = lambda: None
    page.views = []
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    return page


def shown_texts(control) -> list[str]:
    """Every text shown under `control`, through its children and its content."""
    found = []
    if isinstance(control, ft.Text) and control.value:
        found.append(control.value)
    for child in [*(getattr(control, "controls", None) or []), getattr(control, "content", None)]:
        if child is not None:
            found.extend(shown_texts(child))
    return found
