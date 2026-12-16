#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 02:36:03.007998
Revised: 2026/12/16 01:27:35.964057

A fake page for the authenticator screens (a real dict as the session store) and
helpers to find what a screen shows: texts, buttons by label, controls by type.
"""

import asyncio
from types import SimpleNamespace

import flet as ft

TOTP_KEY = "ABCDEFGHIJKLMNOP"
SECRET = {"secret": TOTP_KEY, "otpauth_uri": f"otpauth://totp/Renar:alice?secret={TOTP_KEY}"}


class FakePage:
    def __init__(self):
        self._renar_lang = "en"
        self.theme_mode = ft.ThemeMode.DARK
        self.width, self.height = 480, 850
        self.web = False
        self.platform = ft.PagePlatform.WINDOWS
        self.route = "/login"
        self.routes = []
        self.tasks = []
        self.updates = 0
        self.overlay = []
        self.store = {}
        self.session = SimpleNamespace(
            store=SimpleNamespace(
                set=self.store.__setitem__, get=lambda key, default=None: self.store.get(key, default)
            )
        )
        self.navigate = self.routes.append
        self.run_task = lambda fn, *a, **k: self.tasks.append((fn, a))
        self.show_dialog = lambda d: None

    async def push_route(self, route):
        self.routes.append(route)

    def update(self, *controls):
        self.updates += 1


def walk(control):
    yield control
    for name in ("controls", "content", "actions"):
        child = getattr(control, name, None)
        if isinstance(child, list):
            for c in child:
                yield from walk(c)
        elif isinstance(child, ft.Control):
            yield from walk(child)


def texts(control):
    return [c.value for c in walk(control) if isinstance(c, ft.Text)]


def button(control, label):
    for c in walk(control):
        if isinstance(c, (ft.FilledButton, ft.TextButton, ft.OutlinedButton)) and c.content == label:
            return c
    raise AssertionError(f"no button {label!r} in {texts(control)}")


def of_type(control, kind):
    return [c for c in walk(control) if isinstance(c, kind)]


def run_tasks(page):
    while page.tasks:
        fn, args = page.tasks.pop(0)
        asyncio.run(fn(*args))
