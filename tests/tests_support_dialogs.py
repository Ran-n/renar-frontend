#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/25 10:52:54.970587
Revised: 2026/11/25 10:53:03.163464

Dialogs for the tests' fake pages, with Flet's rules: what is shown is open
(SnackBars included), and leaves the list when its `open` goes False and the
page is updated. There is no `pop_dialog`: the app must name what it closes.
"""

from unittest.mock import MagicMock


def add_dialogs(page) -> list:
    """Give `page` a `show_dialog` and `_dialogs`, the ones open now."""
    page._dialogs = []
    repaint = getattr(page, "update", lambda *args: None)

    def show_dialog(dialog):
        dialog.open = True
        page._dialogs.append(dialog)

    def update(*args):
        page._dialogs[:] = [d for d in page._dialogs if d.open]
        repaint(*args)

    page.show_dialog = MagicMock(side_effect=show_dialog)
    page.update = MagicMock(side_effect=update)
    return page._dialogs
