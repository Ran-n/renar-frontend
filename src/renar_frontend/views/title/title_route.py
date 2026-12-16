#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:23:04.000000
Revised: 2026/12/14 01:22:58.827292

The route check the title screen's background work asks before it opens a dialog or
shows a toast: once the reader has navigated away, the answer must not appear over
another screen. The title screen is "/title" (main.py's route table).
"""

import flet as ft


def on_title_route(page: ft.Page) -> bool:
    """True while the title screen is the one on the page."""
    return page.route == "/title"
