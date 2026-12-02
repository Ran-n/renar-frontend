#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.974408
Revised: 2026/11/29 22:29:47.974408

The welcome screen's buttons look disabled while they are: their colours are per state, not flat.
"""

import flet as ft

from views.auth import welcome_view


def test_the_accent_button_is_greyed_out_while_disabled():
    style = welcome_view._accent_button_style()
    assert style.bgcolor[ft.ControlState.DISABLED] != style.bgcolor[ft.ControlState.DEFAULT]
    assert style.color[ft.ControlState.DISABLED] != style.color[ft.ControlState.DEFAULT]


def test_the_text_buttons_are_greyed_out_while_disabled():
    style = welcome_view._text_button_style()
    assert style.color[ft.ControlState.DISABLED] != style.color[ft.ControlState.DEFAULT]
