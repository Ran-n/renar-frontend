#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/20 17:57:06.796472
Revised: 2026/12/20 17:57:06.796472

The name of a title in its page's top bar. The bar has one line of large text between its buttons, which cut most
names after a dozen letters on a phone: a longer name is set smaller, on two lines.
"""

import flet as ft

_SHORT = 14  # letters that fit beside three buttons on a 360 px screen at the bar's own size
_BAR_SIZE = 22
_LONG_SIZE = 16


def bar_title(text: str) -> ft.Text:
    title = ft.Text(max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)
    set_bar_title(title, text)
    return title


def set_bar_title(title: ft.Text, text: str) -> None:
    title.value = text
    title.size = _BAR_SIZE if len(text) <= _SHORT else _LONG_SIZE
