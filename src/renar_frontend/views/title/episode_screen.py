#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 23:23:57.750972
Revised: 2026/12/20 17:57:07.871865

The episode detail screen's state and its build. Holds what is on screen, the watch state of every episode the screen
knows, and the cached widgets that survive a rebuild. The sections it draws live in episode_header.py, episode_watch.py
and the body helpers below; loads and navigation in episode_loading.py and episode_nav.py.
"""

import logging

import flet as ft

from api_client import ApiClient, log_api_failure
from branding.text_colors import text_error
from branding.themes import DEFAULT_EPISODE_LABEL_STYLE, format_episode_label, themed_view
from i18n import tr
from views.title import episode_nav
from views.title.bar_title import bar_title, set_bar_title
from views.title.comments_widget import build_comments
from views.title.episode_gaps import on_episode_route
from views.title.episode_header import header_controls, section_label
from views.title.episode_loading import load
from views.title.episode_state import EpisodeRef, EpisodeSnapshot, Position, watched_index
from views.title.episode_watch import watch_section
from views.title.people_row import build_people_row
from views.ui import back_button, loading_row, make_notifier

_log = logging.getLogger(__name__)


class EpisodeScreen:
    def __init__(self, page: ft.Page, api: ApiClient, ref: EpisodeRef):
        _ = tr(page)
        self.page = page
        self.api = api
        self.show = ref.show
        self.season = ref.position.season
        self.episode = ref.position.episode
        self.back_route = ref.back_route
        self.state: dict = {
            "ep": None,
            "watch": None,
            "eps": None,
            "watched_all": {},
            "custom_still_url": None,
            "custom_still_artwork_id": None,
            "episode_style": DEFAULT_EPISODE_LABEL_STYLE,
            "ep_ratings": {"average": None, "count": 0},
            "history_failed": False,
            "busy": False,
        }
        self.body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
        self.title_text = bar_title(_("Episode"))
        self.share_button = ft.IconButton(ft.Icons.SHARE_OUTLINED, tooltip=_("Share"))
        # Reused across builds of the same episode: rebuilding the comments widget would refetch the thread and discard
        # a half-typed draft; the guest cast never changes after load. load() clears these on a move to another episode.
        self.cached: dict = {"comments": None, "guest_row": None}
        self.notify = make_notifier(page)

    def title_button(self) -> ft.Container:
        title_id = self.show.title_id
        return ft.Container(
            content=self.title_text,
            on_click=self.open_series if title_id else None,
            ink=bool(title_id),
            border_radius=6,
            padding=ft.Padding.symmetric(horizontal=4),
        )

    def open_series(self, e=None) -> None:
        ctx_out = {"back": "/episode"}
        if self.show.item_id:
            ctx_out["item_id"] = self.show.item_id
        else:
            ctx_out["catalog"] = {"title_id": self.show.title_id, "title": self.show.title}
            ctx_out["media_type"] = "tv_show"
        self.page.session.store.set("title_ctx", ctx_out)
        self.page.navigate("/title")

    def view(self) -> ft.View:
        swipe_area = ft.GestureDetector(
            content=self.body,
            on_horizontal_drag_end=lambda e: episode_nav.on_swipe_end(self, e),
            expand=True,
        )
        view = themed_view(
            self.page,
            route="/episode",
            appbar=ft.AppBar(
                leading=back_button(self.page, self.back_route),
                title=self.title_button(),
                actions=[self.share_button],
            ),
            controls=[swipe_area],
            padding=16,
        )
        self.body.controls = [loading_row(self.page)]
        self.state["busy"] = True
        self.page.run_thread(lambda: load(self))
        return view

    def set_watch(self, where: tuple[int, int], watch: dict | None) -> None:
        """Record what is now known of one episode's watch, whether or not it is still the one on screen."""
        if watch is None:
            self.state["watched_all"].pop(where, None)
        else:
            self.state["watched_all"][where] = watch
        if where == (self.season, self.episode):
            self.state["watch"] = watch

    def apply_watched(self, watched_data: dict) -> None:
        """Replace the whole watch list from the server and re-read the episode on screen from it."""
        self.state["watched_all"] = watched_index(watched_data["watched"])
        self.state["watch"] = self.state["watched_all"].get((self.season, self.episode))

    def repaint(self) -> None:
        # while the next episode is on its way, its own load() repaints
        if not self.state["busy"]:
            self.build()

    def reload(self, e=None) -> None:
        episode_nav.reload(self, e)

    def refresh_ep_ratings(self, where: Position, *, quiet: bool = False) -> None:
        """Re-read the community average after this episode's own grade changed. It is a single indexed AVG/COUNT query,
        so refetching the one row is as cheap as the badge being stale is wrong. A failed read says so, while this
        episode is still on the page, unless the caller has already said so (``quiet``)."""
        try:
            ratings = self.api.episode_ratings(self.show.title_id, *where)
        except Exception:
            log_api_failure(_log, "could not refresh episode ratings for %d×%02d", *where)
            # the community average on screen is not the server's now: say so, while this episode is still on the page
            if not quiet and on_episode_route(self.page) and where == (self.season, self.episode):
                self.notify(tr(self.page)("Could not load episode grades"), error=True)
            return
        if where == (self.season, self.episode):
            self.state["ep_ratings"] = ratings

    def build(self) -> None:
        """Draw the episode on screen. The handlers it wires act on the episode they were drawn for, not whichever one
        is on screen when they run."""
        _ = tr(self.page)
        here = Position(self.season, self.episode)
        ep = self.state["ep"]
        if ep is None:
            self.body.controls = [ft.Text(_("Episode not found"), color=text_error())]
            self.page.update()
            return
        label = format_episode_label(self.state["episode_style"], self.season, self.episode, self.page)
        set_bar_title(self.title_text, f"{self.show.title} · {label}")
        watch = self.state["watch"]
        controls = header_controls(self, here, ep)
        comments = self._comments_widget(ep)
        snap = EpisodeSnapshot(here, ep, watch, comments)
        controls += watch_section(self, snap)
        controls += self._body_sections(ep, comments)
        self.body.controls = controls
        self.page.update()

    def _comments_widget(self, ep: dict):
        _ = tr(self.page)
        if self.cached["comments"] is None:
            self.cached["comments"] = build_comments(
                self.page,
                self.api,
                self.notify,
                "tv_show",
                self.show.title_id,
                ep["name"],
                season=self.season,
                episode=self.episode,
                scroll_container=self.body,
                # the show's own poster, not the still: a 16:9 still forced into the card's 2:3 tile reads soft
                poster_url=self.show.poster_url,
                kind=f"{_('TV Show')} · {_('Episode')}",
                show_title=self.show.title,
                episode_label=format_episode_label(self.state["episode_style"], self.season, self.episode, self.page),
            )
        return self.cached["comments"]

    def _body_sections(self, ep: dict, comments) -> list:
        _ = tr(self.page)
        controls: list = []
        if ep.get("overview"):
            controls += [section_label(_("Overview")), ft.Text(ep["overview"], size=14)]
        if ep.get("guest_stars"):
            if self.cached["guest_row"] is None:
                self.cached["guest_row"] = build_people_row(ep["guest_stars"], self.api)
            controls += [section_label(_("Guest cast")), self.cached["guest_row"]]
        controls += [section_label(_("Comments")), comments]
        return controls
