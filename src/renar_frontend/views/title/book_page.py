#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 10:03:49.489919
Revised: 2026/12/14 18:43:18.591627


The book page (TODO 63): the view a book opens on. title_view hands a book
over here before it loads anything, so a book never asks for film or series data. The
book comes from the library entry (``item_id``) or, when it isn't in the
library yet, from the Explore card in the context (``catalog``).
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from book_labels import kind_label
from branding.themes import themed_view
from i18n import get_lang, tr
from views.load_failure import failure_with_retry
from views.title.book_section import BookSection
from views.ui import api_error_message, back_button, handle_401, loading_row

_log = logging.getLogger(__name__)


def is_book_context(ctx: dict) -> bool:
    """True when the title context names a book, by its type or its catalog card."""
    return ctx.get("media_type") == "book" or (ctx.get("catalog") or {}).get("media_type") == "book"


def _fetch_entry(api: ApiClient, ctx: dict) -> dict | None:
    """The library entry the context names, None when the book isn't in the library."""
    catalog = ctx.get("catalog") or {}
    if ctx.get("item_id"):
        return api.get_media(ctx["item_id"])
    if catalog.get("title_id"):
        return api.get_media_by_title(catalog["title_id"])
    return None


def _fetch_details(page: ft.Page, api: ApiClient, title_id: int | None) -> dict:
    if not title_id:
        return {}
    try:
        return api.catalog_details(title_id, language=get_lang(page))
    except Exception:
        # the page still shows what the library knows; the description is supplementary
        log_api_failure(_log, "could not load a book's details")
        return {}


class _BookLoad:
    """The page's load. The newest load wins: a load started while an older one is still on its way is not painted
    over by the older one. A failed load shows its error with a "Try again" that runs the load once more."""

    def __init__(self, page: ft.Page, api: ApiClient, *, ctx: dict, body: ft.Column):
        self._page = page
        self._api = api
        self._ctx = ctx
        self._body = body
        self._latest: object = None
        self._section = BookSection(page, api, reload=lambda: page.run_thread(self.load))

    def retry(self) -> None:
        self._body.controls = [loading_row(self._page)]
        self._page.update()
        self._page.run_thread(self.load)

    def load(self) -> None:
        token = self._latest = object()
        catalog = self._ctx.get("catalog") or {}
        try:
            entry = _fetch_entry(self._api, self._ctx)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(self._page, self._api, err):
                return
            if self._latest is token:
                self._show_error(err)
            return
        if self._latest is not token:
            return
        details = _fetch_details(self._page, self._api, (entry or catalog).get("title_id"))
        if self._latest is not token:
            return  # a newer load paints; the Notes typed so far are carried over by the paint
        self._body.controls = self._section.controls(entry, catalog, details)
        self._page.update()

    def _show_error(self, err: BaseException) -> None:
        # api_error_message logs the failure once
        message = api_error_message(err, tr(self._page))  # the body is replaced; the typed Notes wait for the retry
        self._body.controls = [failure_with_retry(self._page, message, self.retry)]
        self._page.update()


def book_page_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    ctx: dict = page.session.store.get("title_ctx") or {}
    back_route: str = ctx.get("back", "/library")
    body = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=18)
    loader = _BookLoad(page, api, ctx=ctx, body=body)
    view = themed_view(
        page,
        route="/title",
        appbar=ft.AppBar(leading=back_button(page, back_route), title=ft.Text(_(kind_label("book")))),
        controls=[body],
        padding=16,
    )
    body.controls = [loading_row(page)]
    page.run_thread(loader.load)
    return view
