#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/16 09:21:34.634563
Revised: 2026/12/13 23:13:44.533968

First-login welcome tour: a handful of steps introducing the app's main
sections, shown once (has_seen_welcome flips server-side so it doesn't
reappear on another device) right after login/registration.

Every step but the intro goes fully black except for a soft circular
"spotlight" window over the one piece of chrome being introduced — like a
torch through dark paper. Getting a real hole meant giving up View's own
appbar/navigation_bar slots: Flet's page.overlay (the layer dialogs use)
turned out to only cover the body, not those slots, leaving them fully lit
no matter what the overlay drew. So this view draws its own copy of that
chrome (same icons/labels/order as nav.py, positioned the same way) as
regular body content, in the same Stack as the spotlight mask, which is the
only way in this framework to actually darken it. Tapping the revealed
chrome advances the tour instead of navigating for real, so the walkthrough
stays in control of pacing.
"""

import logging
import threading

import flet as ft

from api_client import ApiClient, log_api_failure
from api_params import ProfileUpdate
from branding import animated_logo, drawing_logo, logo
from branding.themes import themed_view
from i18n import tr
from views.nav import destinations
from views.ui import navigate_safe, run_action

_log = logging.getLogger(__name__)
_PREFS_WAIT_SECONDS = 5  # the tour's own pref read; past this the Library default is used

# The tour's colours are theme roles, so they show the look of the theme in use: the device's look until a theme is
# chosen (themes.match_signed_out_theme, Session.ONBOARDING), the chosen theme after that. Text sits only on the
# surfaces, never on the accent. The accent is the primary container: its on-colour pair reaches 4.5:1 in both Gruvbox
# looks (the primary itself gives 3.3:1 for the on-primary text in Gruvbox light), so the Next button and the selected
# tab keep their text and icon readable. Dim is for icons and the inactive dots only (3:1), never for text.
_ROLE_BG = ft.Colors.SURFACE
_ROLE_PANEL = ft.Colors.SURFACE_CONTAINER_HIGH
_ROLE_TEXT = ft.Colors.ON_SURFACE
_ROLE_TEXT_DIM = ft.Colors.ON_SURFACE_VARIANT
_ROLE_ACCENT = ft.Colors.PRIMARY_CONTAINER
_ROLE_ON_ACCENT = ft.Colors.ON_PRIMARY_CONTAINER


def _accent_button_style() -> ft.ButtonStyle:
    """The filled accent button, with a disabled state that looks disabled: a flat colour would paint the same in
    every state (see branding.primary_button)."""
    return ft.ButtonStyle(
        bgcolor={
            ft.ControlState.DISABLED: ft.Colors.with_opacity(0.12, _ROLE_TEXT),
            ft.ControlState.DEFAULT: _ROLE_ACCENT,
        },
        color={
            ft.ControlState.DISABLED: ft.Colors.with_opacity(0.38, _ROLE_TEXT),
            ft.ControlState.DEFAULT: _ROLE_ON_ACCENT,
        },
    )


def _text_button_style() -> ft.ButtonStyle:
    """A text button in the text colour (not the primary, which a user can pick too light to read on the surface),
    greyed out while disabled."""
    return ft.ButtonStyle(
        color={
            ft.ControlState.DISABLED: ft.Colors.with_opacity(0.38, _ROLE_TEXT),
            ft.ControlState.DEFAULT: _ROLE_TEXT,
        },
    )


# Real per-tab AppBar titles, exactly as each view sets them (library_view.py,
# explore_view.py, upcoming_view.py, stats_view.py, profile_view.py) — Library
# alone shows the app name instead of its own section name.
_TAB_APPBAR_TITLES = ["Renar", "Explore", "Upcoming", "Stats", "Profile"]

_HOLE_RADIUS_PX = 40  # fully clear inside this radius
_EDGE_RADIUS_PX = 56  # fully opaque beyond this radius

# The mock bars are sized to comfortably contain the spotlight circle above
# (half-height > _EDGE_RADIUS_PX, with margin) rather than the other way
# around — shrinking the circle to fit a realistically-sized bar left the
# spotlight looking cramped; growing the bar instead keeps the nicer, bigger
# circle and still avoids the circle poking past the bar's own edge (which is
# what showed up as a hard straight line cutting through it).
_TOP_BAR_HEIGHT = 140
_BOTTOM_BAR_HEIGHT = 140
_DEFAULT_PAGE_SIZE = (480, 850)  # main.py's desktop window size, used as a fallback


# Size reason: over the limits until BACKLOG B39 splits it.
def _steps(_):
    # (kind, tab_index, tour_title, tour_description)
    # kind: "intro" (no chrome, no spotlight), "home" (mock of Home's own
    # appbar/bottom bar, spotlight on the logo), or "tab" (a mock bottom tab
    # bar, tab_index into nav.ROUTES, spotlight on that icon).
    return [
        (
            "intro",
            None,
            _("Welcome to Renar"),
            _("Your films, shows & books in one place. Here's a quick look at what's where."),
        ),
        (
            "home",
            None,
            _("Home"),
            _(
                "Your continue-watching hub — pick up where you left off. "
                "The logo in the top-left corner (shown the same way on every other tab) always brings you back here."
            ),
        ),
        (
            "tab",
            0,
            _("Library"),
            _("Everything you're watching, watched, or plan to watch. Add titles and track progress season by season."),
        ),
        (
            "tab",
            1,
            _("Explore"),
            _("Discover new films and shows, browse by genre, and see what's trending."),
        ),
        (
            "tab",
            2,
            _("Upcoming"),
            _("New episodes and releases for the titles you follow, so you never miss a premiere."),
        ),
        (
            "tab",
            3,
            _("Stats"),
            _("Your watch time, ratings, and genre breakdown — a look back at everything you've watched."),
        ),
        (
            "tab",
            4,
            _("Profile & friends"),
            _("Customize your profile, follow friends, and see their activity from the Profile tab."),
        ),
    ]


def _mock_top_bar(page: ft.Page, title: str, on_tap) -> ft.Container:
    """Stand-in for the real per-tab AppBar (ui.home_button + a title) —
    plain body content, positioned to fill the same top strip, so it can
    actually sit under the spotlight mask drawn in the same Stack."""
    logo_box = ft.Container(
        content=logo(28, page=page),
        width=48,
        height=48,
        border_radius=24,
        alignment=ft.Alignment.CENTER,
        on_click=on_tap,
        ink=True,
    )
    return ft.Container(
        content=ft.Row([
            ft.Container(width=8),
            logo_box,
            ft.Container(width=12),
            ft.Text(title, size=18, color=_ROLE_TEXT),
        ]),
        height=_TOP_BAR_HEIGHT,
        bgcolor=_ROLE_PANEL,
        alignment=ft.Alignment.CENTER_LEFT,
        top=0,
        left=0,
        right=0,
    )


# Size reason: over the limits until BACKLOG B39 splits it.
def _mock_bottom_tabs(selected_index: int, _, on_tap) -> ft.Container:
    """Stand-in for the real bottom NavigationBar (same icons/order/labels
    as nav.destinations), one tab marked selected."""

    # Size reason: over the limits until BACKLOG B39 splits it.
    def item(icon, selected_icon, label, selected: bool) -> ft.Control:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Container(
                        content=ft.Icon(
                            selected_icon if selected else icon,
                            size=22,
                            color=_ROLE_ON_ACCENT if selected else _ROLE_TEXT_DIM,
                        ),
                        width=44,
                        height=30,
                        border_radius=15,
                        bgcolor=_ROLE_ACCENT if selected else None,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(
                        label,
                        size=11,
                        color=_ROLE_TEXT,
                        weight=ft.FontWeight.W_700 if selected else ft.FontWeight.W_400,
                    ),
                ],
                spacing=3,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
            expand=True,
            alignment=ft.Alignment.CENTER,
            on_click=on_tap,
            ink=True,
        )

    return ft.Container(
        content=ft.Row(
            [
                item(icon, sel_icon, label, i == selected_index)
                for i, (icon, sel_icon, label) in enumerate(destinations(_))
            ],
            alignment=ft.MainAxisAlignment.SPACE_EVENLY,
        ),
        height=_BOTTOM_BAR_HEIGHT,
        bgcolor=_ROLE_PANEL,
        padding=ft.Padding(top=10, bottom=14, left=4, right=4),
        bottom=0,
        left=0,
        right=0,
    )


def _mock_home_bottom_bar(_, on_tap) -> ft.Container:
    """Stand-in for nav.build_home_bottom_bar — no tab highlighted, since
    Home has none of its own."""

    def item(icon, label) -> ft.Control:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(icon, size=22, color=_ROLE_TEXT_DIM),
                    ft.Text(label, size=11, color=_ROLE_TEXT),
                ],
                spacing=3,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
            expand=True,
            alignment=ft.Alignment.CENTER,
            on_click=on_tap,
            ink=True,
        )

    return ft.Container(
        content=ft.Row(
            [item(icon, label) for icon, _sel, label in destinations(_)],
            alignment=ft.MainAxisAlignment.SPACE_EVENLY,
        ),
        height=_BOTTOM_BAR_HEIGHT,
        bgcolor=_ROLE_PANEL,
        padding=ft.Padding(top=10, bottom=14, left=4, right=4),
        bottom=0,
        left=0,
        right=0,
    )


# Size reason: over the limits until BACKLOG B39 splits it.
def _spot_alignment(target_x: float, target_y: float, page_w: float, page_h: float) -> ft.Alignment:
    """Pixel coordinate -> Alignment fraction in [-1, 1] x [-1, 1], the
    coordinate space RadialGradient.center is expressed in."""
    ax = max(-1.0, min(1.0, (target_x / page_w) * 2 - 1))
    ay = max(-1.0, min(1.0, (target_y / page_h) * 2 - 1))
    return ft.Alignment(ax, ay)


# Size reason: over the limits until BACKLOG B39 splits it.
def welcome_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0914, PLR0915 until BACKLOG B39 splits it
    _ = tr(page)
    steps = _steps(_)
    state = {"index": 0, "home_on_launch": True, "busy": False}
    prefs_loaded = threading.Event()  # set once load() has read the pref, or failed to

    intro_logo = ft.Container(content=drawing_logo(96, page=page), alignment=ft.Alignment.CENTER, height=0)
    hint_text = ft.Text(size=12, color=_ROLE_TEXT, text_align=ft.TextAlign.CENTER)
    title_text = ft.Text(size=24, weight=ft.FontWeight.BOLD, color=_ROLE_TEXT, text_align=ft.TextAlign.CENTER)
    desc_text = ft.Text(size=14, color=_ROLE_TEXT, text_align=ft.TextAlign.CENTER)
    dots = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=8)
    prev_button = ft.TextButton(_("Previous"), style=_text_button_style())
    skip_button = ft.TextButton(_("Skip"), style=_text_button_style())
    next_button = ft.FilledButton(style=_accent_button_style())

    # A single Stack is the whole View body (no view.appbar/navigation_bar):
    # chrome_layer holds our own mock top/bottom bars, spotlight_layer is the
    # black-with-a-hole mask drawn on top of them, and content_layer (the
    # text + buttons) sits above both so it's never darkened.
    chrome_layer = ft.Stack([], expand=True)
    spotlight_layer = ft.Container(expand=True, visible=False)
    content_layer = ft.Container(
        expand=True,
        padding=24,
        alignment=ft.Alignment.CENTER,
        content=ft.SafeArea(
            ft.Column(
                [
                    ft.Container(expand=True),
                    intro_logo,
                    ft.Container(height=16),
                    title_text,
                    ft.Container(height=8),
                    desc_text,
                    ft.Container(height=10),
                    hint_text,
                    ft.Container(height=24),
                    dots,
                    ft.Container(expand=True),
                    ft.Row(
                        [ft.Row([prev_button, skip_button], spacing=4), next_button],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True,
            )
        ),
    )
    root_stack = ft.Stack([chrome_layer, spotlight_layer, content_layer], expand=True)
    view = themed_view(page, route="/welcome", controls=[root_stack], padding=0)

    def go_next(e=None):
        if state["index"] < len(steps) - 1:
            state["index"] += 1
            render()
        else:
            finish()

    def go_prev(e=None):
        if state["index"] > 0:
            state["index"] -= 1
            render()

    def _set_spotlight(target_xy: tuple[float, float] | None):
        """Fully opaque theme surface (_ROLE_BG) on every step outside the hole — nothing
        of the real chrome should be visible except through the hole itself,
        so this is 100% opaque, not a translucent scrim (that let the mock
        bars' unselected icons/labels ghost through). `target_xy=None` (the
        intro, which has no real chrome to point at) just skips the hole."""
        spotlight_layer.visible = True
        page_w = page.width or _DEFAULT_PAGE_SIZE[0]
        page_h = page.height or _DEFAULT_PAGE_SIZE[1]
        bg = _ROLE_BG
        if target_xy is None:
            spotlight_layer.gradient = None
            spotlight_layer.bgcolor = bg
            return
        spotlight_layer.bgcolor = None
        shortest = max(1.0, min(page_w, page_h))
        spotlight_layer.gradient = ft.RadialGradient(
            center=_spot_alignment(target_xy[0], target_xy[1], page_w, page_h),
            radius=_EDGE_RADIUS_PX / shortest,
            colors=[ft.Colors.TRANSPARENT, ft.Colors.TRANSPARENT, bg],
            stops=[0.0, _HOLE_RADIUS_PX / _EDGE_RADIUS_PX, 1.0],
        )

    # Size reason: over the limits until BACKLOG B39 splits it.
    def render():  # noqa: PLR0915 until BACKLOG B39 splits it
        kind, tab_index, title, desc = steps[state["index"]]
        page_w = page.width or _DEFAULT_PAGE_SIZE[0]
        page_h = page.height or _DEFAULT_PAGE_SIZE[1]
        # Same background, text colors and button-row position on every step
        # (including the intro) — only the chrome and the spotlight's target
        # move, so the tour never visually "jumps" between steps.
        content_layer.padding = ft.Padding(top=_TOP_BAR_HEIGHT + 16, bottom=_BOTTOM_BAR_HEIGHT + 16, left=24, right=24)
        if kind == "intro":
            chrome_layer.controls = []
            intro_logo.height = 96
            hint_text.value = ""
            _set_spotlight(None)
        elif kind == "home":
            intro_logo.height = 0
            chrome_layer.controls = [_mock_top_bar(page, _("Home"), go_next), _mock_home_bottom_bar(_, go_next)]
            hint_text.value = _("Tap the highlighted logo above to continue")
            _set_spotlight((32, _TOP_BAR_HEIGHT / 2))
        else:
            intro_logo.height = 0
            chrome_layer.controls = [
                _mock_top_bar(page, _(_TAB_APPBAR_TITLES[tab_index]), go_next),
                _mock_bottom_tabs(tab_index, _, go_next),
            ]
            hint_text.value = _("Tap the highlighted tab below to continue")
            target_x = (tab_index + 0.5) * page_w / len(destinations(_))
            target_y = page_h - _BOTTOM_BAR_HEIGHT / 2
            _set_spotlight((target_x, target_y))
        title_text.value = title
        desc_text.value = desc
        dots.controls = [
            ft.Container(
                width=8,
                height=8,
                border_radius=4,
                bgcolor=_ROLE_TEXT if i == state["index"] else _ROLE_TEXT_DIM,
            )
            for i in range(len(steps))
        ]
        last = state["index"] == len(steps) - 1
        prev_button.visible = state["index"] > 0
        skip_button.visible = not last
        # built here, not once: a spinner made under the look before a switch would keep that look
        next_button.content = (
            animated_logo(20, page=page) if state["busy"] else ft.Text(_("Get Started") if last else _("Next"))
        )
        next_button.disabled = state["busy"]
        prev_button.disabled = state["busy"]
        skip_button.disabled = state["busy"]
        page.update()

    def finish():
        if state["busy"]:
            return
        state["busy"] = True
        render()

        def on_success():
            state["busy"] = False
            navigate_safe(page, "/home" if state["home_on_launch"] else "/library")

        def on_error(_msg: str):
            # best-effort: don't strand the user on the tour if the sync fails; run_action already logged why
            state["busy"] = False
            navigate_safe(page, "/home" if state["home_on_launch"] else "/library")

        def save_seen():
            # the landing screen depends on home_on_launch: wait for the read before it is used
            prefs_loaded.wait(timeout=_PREFS_WAIT_SECONDS)
            return api.update_profile(ProfileUpdate(has_seen_welcome=True))

        run_action(
            page,
            api,
            save_seen,
            on_error=on_error,
            unreachable_msg=_("Cannot reach server"),
            on_success=on_success,
        )

    def skip(e):
        finish()

    prev_button.on_click = go_prev
    next_button.on_click = go_next
    skip_button.on_click = skip

    def load():
        try:
            user = api.me()
            state["home_on_launch"] = bool(user.get("home_on_launch", True))
        except Exception:
            log_api_failure(_log, "welcome tour: could not fetch user prefs")
        finally:
            prefs_loaded.set()
        render()

    render()
    page.run_thread(load)

    return view
