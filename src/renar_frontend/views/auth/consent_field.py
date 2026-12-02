#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/22 01:51:04.712250
Revised: 2026/11/30 03:36:17.664414

The sign-up consent checkbox for register_view(): "I'm 14 or older and I
accept the Terms of Service and the Privacy Policy", with both names as
links that open the pages in the browser. The minimum age is the Terms'
"Eligibility" rule (LOPDGDD art. 7 sets 14 in Spain). It starts unticked on
every visit and is never saved in the sign-up draft, so every sign-up is a
fresh consent; the server refuses an account without it.
"""
# File-size reason: functions over the clean-code limits (`set_disabled` (bool flag `disabled`)) until the split
# planned in BACKLOG.md B39 lands.

import re
from collections.abc import Callable

import flet as ft

from views.profile.legal_view import PRIVACY_POLICY_URL, TERMS_OF_SERVICE_URL, legal_url
from views.ui import open_url

# The sentence is translated whole, with the two link names as placeholders,
# so each language can put them where its word order needs them.
CONSENT_TEMPLATE = "I'm 14 or older and I accept the {terms} and the {privacy}"
_PLACEHOLDER = re.compile(r"\{(terms|privacy)\}")


class ConsentField:
    """``control`` is the row to place in the form; ``accepted`` is whether
    the box is ticked. ``on_change`` runs after every tick or untick."""

    def __init__(self, page: ft.Page, _: Callable[[str], str], on_change: Callable[[], None]):
        self.checkbox = ft.Checkbox(value=False, on_change=lambda e: on_change())
        links = {
            "terms": (_("Terms of Service"), legal_url(page, TERMS_OF_SERVICE_URL)),
            "privacy": (_("Privacy Policy"), legal_url(page, PRIVACY_POLICY_URL)),
        }
        self.label = ft.Text(spans=_spans(page, _(CONSENT_TEMPLATE), links), size=13, expand=True)
        self.control = ft.Row(
            [self.checkbox, self.label],
            width=320,
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    @property
    def accepted(self) -> bool:
        return bool(self.checkbox.value)

    def set_disabled(self, disabled: bool) -> None:
        self.checkbox.disabled = disabled


def _spans(page: ft.Page, template: str, links: dict[str, tuple[str, str]]) -> list[ft.TextSpan]:
    link_style = ft.TextStyle(color=ft.Colors.PRIMARY, decoration=ft.TextDecoration.UNDERLINE)
    spans = []
    for i, part in enumerate(_PLACEHOLDER.split(template)):
        if i % 2 == 0:
            if part:
                spans.append(ft.TextSpan(part))
            continue
        text, url = links[part]
        spans.append(ft.TextSpan(text, style=link_style, on_click=lambda e, url=url: open_url(page, url)))
    return spans
