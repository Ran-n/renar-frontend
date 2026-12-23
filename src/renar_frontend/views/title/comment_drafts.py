#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 18:48:52.525828
Revised: 2026/12/23 18:53:48.601979

What someone is writing under a title. A change made on another device, or
another reader's comment, builds the whole screen again: the new one takes up
the half-typed comment, the half-typed replies and the open threads of the one
before. Kept for the last discussion only, and forgotten at sign-out.
"""

from dataclasses import dataclass, field

import flet as ft

from api_params import ThreadRef


@dataclass
class Writing:
    """One discussion on screen: its comment box, and what its reader opened, by comment id."""

    thread: ThreadRef
    box: ft.TextField
    opened: dict = field(default_factory=lambda: {"drafts": {}, "threads": set()})


def take_up(page: ft.Page, thread: ThreadRef, box: ft.TextField) -> Writing:
    """The discussion now on screen in ``box``, with what was being written in it before."""
    before: Writing | None = getattr(page, "_comment_writing", None)
    writing = Writing(thread, box)
    if before is not None and before.thread == thread:
        box.value, writing.opened = before.box.value, before.opened
    page._comment_writing = writing
    return writing


def clear_sent(page: ft.Page, writing: Writing, sent: str) -> None:
    """``sent`` was posted: it leaves the box, and the one of a screen built meanwhile. Text typed since stays."""
    now: Writing | None = getattr(page, "_comment_writing", None)
    for box in {id(w.box): w.box for w in (writing, now or writing) if w.thread == writing.thread}.values():
        if (box.value or "") == sent:
            box.value = ""


def forget(page: ft.Page) -> None:
    page._comment_writing = None
