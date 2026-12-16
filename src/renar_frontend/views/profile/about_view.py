#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/18 00:00:00.000000
Revised: 2026/12/14 18:31:26.703133

About view: the story behind the name, the mark, and the palette.
"""

import flet as ft

from api_client import ApiClient
from branding import (
    DRAW_LOGO_FRAMES,
    DRAW_LOGO_FRAMES_LIGHT,
    LOGO_B64,
    LOGO_LIGHT_B64,
    SPIN_LOGO_FRAMES,
    SPIN_LOGO_FRAMES_LIGHT,
    drawing_logo,
    interactive_mark,
    logo,
)
from branding.mark_gesture import MarkLook
from branding.text_colors import text_primary
from branding.themes import themed_view
from i18n import tr
from views.ui import back_button

# Brand palette (fixed identity colors, distinct from the user's chosen
# in-app theme in branding/themes.py) — light/dark pair per gen_logo.py.
_SLATE_INK = ("#26282a", "#e9e5da")
_PATINA = ("#3f6c5f", "#6fa391")
_BRONZE = ("#a67a4f", "#c99b6c")
_STONE = ("#edebe4", "#17191a")

# Fixed grounds for the lockup preview below — not theme tokens: the point is
# to show both mark variants on the background each was actually drawn for,
# regardless of which theme the app happens to be in right now.
_DARK_GROUND = "#17191a"
_LIGHT_GROUND = "#edebe4"

# Scroll distance (px) over which the hero collapses into the compact app
# bar brand mark, mirroring an iOS/Material large-title collapse.
_COLLAPSE_RANGE = 90.0


# Size reason: over the limits until BACKLOG B37 splits it.
def about_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901 until BACKLOG B37 splits it
    _ = tr(page)
    on_light = page.theme_mode == ft.ThemeMode.LIGHT

    def brand_color(pair: tuple[str, str]) -> str:
        return pair[0] if on_light else pair[1]

    def card(title: str, subtitle: str, *controls: ft.Control) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Column(
                        [
                            ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=text_primary()),
                            ft.Text(subtitle, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=2,
                    ),
                    *controls,
                ],
                # Wider than a pair()'s internal spacing (4) so each chunk
                # (intro, a pair, a divider, ...) reads as visually distinct
                # from its neighbors instead of every line being equidistant.
                spacing=14,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            padding=18,
        )

    def body(text: str) -> ft.Text:
        # height=1.45 (line-height multiplier) opens up the leading on these
        # longer paragraphs — at the default (~1.15) they read as a dense
        # block rather than something meant to be read start to finish.
        return ft.Text(text, size=14, color=ft.Colors.ON_SURFACE, style=ft.TextStyle(height=1.45))

    def aside(text: str) -> ft.Text:
        """Supplementary italic note — historical/etymological color, not
        load-bearing for the main point. Same treatment everywhere it's used
        (name's phonology note, mark's cup-and-ring note, ...) rather than
        each call site restating size/color/italic."""
        return ft.Text(text, size=13, italic=True, color=ft.Colors.ON_SURFACE_VARIANT, style=ft.TextStyle(height=1.4))

    def subhead(text: str) -> ft.Text:
        return ft.Text(text, size=13, weight=ft.FontWeight.W_600)

    def section_head(text: str) -> ft.Text:
        return ft.Text(text, size=15, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)

    def pair(head: str, *paragraphs: str) -> ft.Column:
        """A subhead and its supporting paragraph(s), grouped tightly so it
        reads as one chunk — the card's own wider spacing then separates it
        from the next chunk, instead of every line sitting at a uniform gap
        regardless of which lines actually belong together."""
        return ft.Column([subhead(head), *(body(p) for p in paragraphs)], spacing=4)

    def section_divider() -> ft.Divider:
        return ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT)

    # Size reason: over the limits until BACKLOG B37 splits it.
    def lockup(b64: str | None, draw_frames, spin_frames, ground: str, caption: str) -> ft.Column:
        return ft.Column(
            [
                ft.Container(
                    content=interactive_mark(MarkLook(b64, draw_frames, spin_frames), 176),
                    height=184,
                    padding=4,
                    bgcolor=ground,
                    border_radius=8,
                    alignment=ft.Alignment.CENTER,
                    expand=True,
                ),
                ft.Text(caption, size=11, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
            expand=True,
        )

    def swatch(color_pair: tuple[str, str], name: str, note: str) -> ft.Row:
        return ft.Row(
            [
                ft.Container(
                    width=28,
                    height=28,
                    bgcolor=brand_color(color_pair),
                    border_radius=6,
                    # a border so the chip stays visible even when its color
                    # is close to (or matches) the card background behind it
                    # — the "Stone" swatch is exactly the light-theme ground
                    border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                ),
                ft.Column(
                    [
                        ft.Text(name, size=13, weight=ft.FontWeight.W_600),
                        ft.Text(note, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=0,
                    expand=True,
                ),
            ],
            spacing=12,
        )

    hero_ref: ft.Ref[ft.Container] = ft.Ref()
    appbar_brand_ref: ft.Ref[ft.Container] = ft.Ref()

    hero = ft.Container(
        ref=hero_ref,
        content=ft.Column(
            [
                # drawing_logo() plays its reveal once on mount and replays
                # on tap entirely under its own control (see branding.py) —
                # nothing to wire up here.
                drawing_logo(96, page=page),
                ft.Text("Renar", size=28, weight=ft.FontWeight.W_500),
                ft.Text(
                    _("The journey, and the vessel that holds it."),
                    size=13,
                    italic=True,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        ),
        opacity=1,
        scale=1,
        alignment=ft.Alignment.CENTER,
    )

    def on_content_scroll(e: ft.OnScrollEvent) -> None:
        fraction = max(0.0, min(1.0, e.pixels / _COLLAPSE_RANGE))
        hero_ref.current.opacity = 1 - fraction
        hero_ref.current.scale = 1 - 0.12 * fraction
        hero_ref.current.update()
        appbar_brand_ref.current.opacity = fraction
        appbar_brand_ref.current.update()

    content = ft.Column(
        [
            hero,
            card(
                _("The name"),
                _('Where "Renar" comes from, and how it\'s said.'),
                body(
                    _(
                        '"Renar" is built from ren — journey, the course of a life — and '
                        "-ar — vessel, the thing that holds and endures."
                    )
                ),
                body(
                    _(
                        "It names two things at once: the journey itself — the continuous "
                        "thread of a life, every book, film, city and encounter along it — "
                        "and the vessel that keeps it, the record without which the journey "
                        "would leave no trace."
                    )
                ),
                section_divider(),
                section_head(_("Etymology")),
                pair(
                    _("ren — journey"),
                    _(
                        "From a root for flowing and running its course, the same one behind "
                        "old Celtic river names such as the Rhine (Gaulish Rēnos): a life, "
                        "like a current, moves on and doesn't repeat itself."
                    ),
                ),
                pair(
                    _("-ar — vessel"),
                    _(
                        "A Latin suffix still alive in Galician, the one in pomar (orchard, "
                        '"place of apples") and fogar (hearth, "place of fire"): a small '
                        "ending that turns a thing into the place where it gathers and stays."
                    ),
                ),
                section_divider(),
                pair(_("Pronunciation"), _("REN-ar — /ˈre.nar/, with a rolled r, as in Galician.")),
                section_divider(),
                aside(
                    _(
                        "Renar isn't an attested historical word. It's built to sound like "
                        "one — inspired by the phonology of ancient Gallaecian and "
                        "Proto-Celtic, the same way many enduring names are: a coherent "
                        "invented history, not a claim to authenticity."
                    )
                ),
            ),
            card(
                _("The mark & the palette"),
                _("The spiral's meaning, and the colors it's drawn in."),
                section_head(_("The mark")),
                body(
                    _(
                        "Every life shares the same few things: a point where it starts, a "
                        "line, and two rings around them. Everything else is personal: where "
                        "the point sits, how big the circle is, how far apart the rings are, "
                        "how thick the line runs and which way it goes. This mark is one life "
                        "drawn that way."
                    )
                ),
                ft.Row(
                    [
                        lockup(LOGO_B64, DRAW_LOGO_FRAMES, SPIN_LOGO_FRAMES, _DARK_GROUND, _("On dark")),
                        lockup(
                            LOGO_LIGHT_B64,
                            DRAW_LOGO_FRAMES_LIGHT,
                            SPIN_LOGO_FRAMES_LIGHT,
                            _LIGHT_GROUND,
                            _("On light"),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=16,
                ),
                pair(
                    _("The point — the start"),
                    _(
                        "You, at birth. It's also the vessel: it goes with you and carries "
                        "your record, whether that's an app, a diary or only memory. It can "
                        "sit at the centre or nearer one edge, so some roads ahead are longer "
                        "than others."
                    ),
                ),
                pair(
                    _("The line — ren"),
                    _(
                        "Your life. It thins as it goes, like a crayon wearing down, because "
                        "time is being spent; how thick it starts and how fast it thins "
                        "differ for everyone. Some lines run straight from start to end; "
                        "others loop and spiral, living more in the same time. The finished "
                        "line is the renar: the log of a life."
                    ),
                ),
                pair(
                    _("The rings — the end"),
                    _(
                        "Reaching the inner ring is when the end is marked. The gap after it "
                        "is extra time, like stoppage time in a match: some lives end right "
                        "at the first ring, others get a few more minutes, but every line "
                        "ends before the second. Past it lies the otherworld."
                    ),
                ),
                section_divider(),
                aside(
                    _(
                        "The spiral and its ring take their shape from the cup-and-ring carvings "
                        "left across Atlantic Galicia in the Bronze Age, and from the old "
                        "tradition of giving a seal or coin die a fixed boundary to live inside."
                    )
                ),
                aside(
                    _(
                        "The rings are the threshold of the otherworld of Celtic and Galician "
                        "lore, which the dead reach by a crossing, much as Charon ferried them "
                        "in Greek myth. Galicia still says that whoever doesn't go to San "
                        "Andrés de Teixido alive goes there dead."
                    )
                ),
                section_divider(),
                section_head(_("The palette")),
                body(
                    _(
                        "Granite and weathered bronze rather than terracotta and cream — colors "
                        "worn by permanence, not warmed by nostalgia."
                    )
                ),
                ft.Column(
                    [
                        swatch(_SLATE_INK, _("Slate ink"), _("The mark and the type.")),
                        swatch(_PATINA, _("Patina"), _("The single accent color, used once per view.")),
                        swatch(_BRONZE, _("Bronze"), _("Reserved for the point where the line starts.")),
                        swatch(_STONE, _("Stone"), _("The ground the mark rests on.")),
                    ],
                    spacing=10,
                ),
            ),
            ft.Container(
                content=ft.Text(
                    _("ren — journey · -ar — vessel"),
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding(top=4, bottom=16, left=0, right=0),
            ),
        ],
        scroll=ft.ScrollMode.AUTO,
        scroll_interval=0,
        on_scroll=on_content_scroll,
        expand=True,
        spacing=16,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    return themed_view(
        page,
        route="/about",
        appbar=ft.AppBar(
            leading=back_button(page, "/profile"),
            title=ft.Container(
                ref=appbar_brand_ref,
                content=ft.Row(
                    [logo(24, page=page), ft.Text("Renar", size=18, weight=ft.FontWeight.W_500)],
                    spacing=8,
                    alignment=ft.MainAxisAlignment.START,
                ),
                opacity=0,
            ),
        ),
        controls=[content],
        padding=20,
    )
