#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:01.902083
Revised: 2026/12/14 18:31:59.662737

Custom lists: "My Lists" overview (create/rename/delete) and a single
list's browse screen (remove item, reorder via up/down). Independent of
LibraryEntry's own tracking status — a title can sit in any number of a
user's lists regardless of whether/how they're tracking it.
"""

import logging
from collections.abc import Callable

import flet as ft

from api_client import LIST_PAGE_SIZE, ApiClient, ApiError, log_api_failure
from branding.text_colors import text_error
from branding.themes import themed_view
from i18n import tr
from views.confirm_dialog import Confirmation, open_confirm_dialog
from views.lazy_list import fill_chunked
from views.load_failure import failure_with_retry
from views.offset_pages import OffsetPages
from views.single_action import SingleAction
from views.ui import back_button, close_dialog, handle_401, loading_row, make_notifier, poster_image, run_action

_log = logging.getLogger(__name__)


def _show_load_error(page: ft.Page, content: ft.Column, message: str, *, load: Callable[[], None]) -> None:
    """A failed list load: the error line, with a "Try again" that shows the loading row and runs `load` on a worker."""

    def retry() -> None:
        content.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    content.controls = [failure_with_retry(page, message, retry)]
    page.update()


_LIST_ROW_PX = 56  # a one-line ListTile
_LIST_PICKER_MAX_PX = 360


# Size reason: over the limits until BACKLOG B38 splits it.
def _name_dialog(page: ft.Page, title: str, initial: str, on_submit) -> None:
    """`on_submit(name, save_button, close)` runs for every accepted tap."""
    _ = tr(page)
    name_field = ft.TextField(label=_("Name"), value=initial, autofocus=True, max_length=100)
    err_text = ft.Text(color=text_error(), visible=False, size=12)
    save_btn = ft.TextButton(_("Save"))

    def do_submit(e):
        name = (name_field.value or "").strip()
        if not name:
            err_text.value = _("Name is required")
            err_text.visible = True
            page.update()
            return
        on_submit(name, save_btn, lambda: close_dialog(page, dialog))

    save_btn.on_click = do_submit
    name_field.on_submit = do_submit
    dialog = ft.AlertDialog(
        title=ft.Row(
            [
                ft.Text(title),
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: close_dialog(page, dialog)),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        content=ft.Column([name_field, err_text], tight=True, width=320),
        actions=[save_btn],
    )
    page.show_dialog(dialog)


# Size reason: over the limits until BACKLOG B38 splits it.
def open_add_to_list_dialog(  # noqa: C901, PLR0915 until BACKLOG B38 splits it
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    title_id: int | None,
    title: str,
) -> None:
    """Shared "Add to list…" picker — a checkbox per existing list plus an
    inline "new list" option — called from both the library grid's per-item
    menu and the title page's action row."""
    _ = tr(page)
    saving = SingleAction(page, api, lambda msg: notify(msg, error=True))

    def on_added(list_name: str, close: Callable[[], None]):
        close()
        notify(_('Added to "{name}"').format(name=list_name))

    def add_to(list_id: int, list_name: str):
        saving.run(
            lambda: api.add_list_item(list_id, media_type, title_id, title),
            lambda: on_added(list_name, lambda: close_dialog(page, dialog)),
        )

    def open_new_list(e):
        close_dialog(page, dialog)
        # the list made by a first try whose second half failed: trying again
        # must fill that one, not make another
        created: dict = {}

        def submit(name, save_btn, close):
            def action():
                if not created:
                    created.update(id=api.create_list(name)["id"], name=name)
                elif created["name"] != name:
                    api.rename_list(created["id"], name)
                    created["name"] = name
                api.add_list_item(created["id"], media_type, title_id, title)

            saving.run(action, lambda: on_added(name, close), busy_control=save_btn)

        _name_dialog(page, _("New list"), "", submit)

    body = ft.Column([loading_row(page)], tight=True, width=320, height=80, scroll=ft.ScrollMode.AUTO)
    dialog = ft.AlertDialog(
        title=ft.Row(
            [
                ft.Text(_("Add to list")),
                ft.IconButton(ft.Icons.CLOSE, tooltip=_("Close"), on_click=lambda e: close_dialog(page, dialog)),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        content=body,
    )
    page.show_dialog(dialog)

    latest: dict = {"token": None}  # the newest picker load: an overtaken one must not paint its lists

    def retry() -> None:
        body.controls = [loading_row(page)]
        page.update()
        page.run_thread(load)

    def load():
        token = latest["token"] = object()
        try:
            lists = api.all_lists()  # every list: "New list…" sits below them and a partial set would hide some
        except Exception as err:
            log_api_failure(_log, "could not load lists for add-to-list picker")
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            if latest["token"] is token:
                body.controls = [failure_with_retry(page, _("Could not load lists"), retry)]
                page.update()
            return
        if latest["token"] is not token:
            return
        rows = [
            ft.ListTile(
                leading=ft.Icon(ft.Icons.PLAYLIST_PLAY),
                title=ft.Text(lst["name"]),
                on_click=lambda e, lst=lst: add_to(lst["id"], lst["name"]),
            )
            for lst in lists
        ]
        rows.append(
            ft.ListTile(
                leading=ft.Icon(ft.Icons.ADD),
                title=ft.Text(_("New list…")),
                on_click=open_new_list,
            )
        )
        body.controls = rows
        # as tall as its rows up to a limit: a longer list scrolls inside
        # instead of running off the dialog, "New list…" out of reach
        body.height = min(len(rows) * _LIST_ROW_PX, _LIST_PICKER_MAX_PX)
        page.update()

    page.run_thread(load)


# Size reason: over the limits until BACKLOG B38 splits it.
def lists_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    notify = make_notifier(page)
    saving = SingleAction(page, api, lambda msg: notify(msg, error=True))
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)

    def open_list(lst: dict):
        page.session.store.set("list_id", lst["id"])
        page.navigate("/list-detail")

    def list_tile(lst: dict) -> ft.Container:
        def do_rename(e):
            def submit(name, save_btn, close):
                saving.run(
                    lambda: api.rename_list(lst["id"], name),
                    lambda: (close(), load()),
                    busy_control=save_btn,
                )

            _name_dialog(page, _("Rename list"), lst["name"], submit)

        def do_delete(e):
            words = Confirmation(
                _("Delete list?"),
                _('This removes "{name}" — the titles in it stay in your library.').format(name=lst["name"]),
                _("Delete"),
            )
            open_confirm_dialog(page, words, lambda: saving.run(lambda: api.delete_list(lst["id"]), load))

        return ft.Container(
            content=ft.ListTile(
                leading=ft.Icon(ft.Icons.PLAYLIST_PLAY),
                title=ft.Text(lst["name"]),
                subtitle=ft.Text(
                    _("1 title") if lst["item_count"] == 1 else _("{n} titles").format(n=lst["item_count"]),
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                trailing=ft.PopupMenuButton(
                    icon=ft.Icons.MORE_VERT,
                    tooltip=_("More options"),
                    items=[
                        ft.PopupMenuItem(content=ft.Text(_("Rename")), icon=ft.Icons.EDIT_OUTLINED, on_click=do_rename),
                        ft.PopupMenuItem(
                            content=ft.Text(_("Delete")), icon=ft.Icons.DELETE_OUTLINE, on_click=do_delete
                        ),
                    ],
                ),
                on_click=lambda e, lst=lst: open_list(lst),
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            border_radius=12,
            margin=ft.Margin.only(bottom=6),
        )

    def open_create_dialog(e):
        def submit(name, save_btn, close):
            saving.run(lambda: api.create_list(name), lambda: (close(), load()), busy_control=save_btn)

        _name_dialog(page, _("New list"), "", submit)

    latest: dict = {"token": None}  # the newest list load: an overtaken one must not paint over the newer one
    # Paged by LIST_PAGE_SIZE and shown through the lazy list, so scrolling to the end loads the next page, as on
    # the other paged screens. `shown` is handed over by reference: a later page is appended to it.
    shown: list[dict] = []
    paging: dict = {"pages": None}  # the pages after the first, kept so scrolling on asks for the right next page

    def empty_state() -> ft.Control:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(ft.Icons.PLAYLIST_PLAY, size=40, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Text(_("No lists yet"), color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
            ),
            padding=32,
            alignment=ft.Alignment.CENTER,
        )

    def render_lists():
        pages = paging["pages"]
        fill_chunked(
            page,
            content,
            shown,
            list_tile,
            empty_state=empty_state(),
            load_more=pages.load_more if pages else None,
            show_end_indicator=False,  # a short list of rows needs no "end of the list" line, as on notifications
        )

    def load():
        token = latest["token"] = object()
        try:
            lists = api.lists()
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            log_api_failure(_log, "could not load lists")
            if latest["token"] is token:
                _show_load_error(page, content, _("Could not load lists"), load=load)
            return
        if latest["token"] is not token:
            return
        shown[:] = lists
        paging["pages"] = OffsetPages(
            lambda offset: api.lists(offset=offset),
            LIST_PAGE_SIZE,
            len(lists),
            on_failure=lambda err: isinstance(err, ApiError) and handle_401(page, api, err),
        )
        render_lists()

    view = themed_view(
        page,
        route="/lists",
        appbar=ft.AppBar(
            leading=back_button(page, "/profile"),
            title=ft.Text(_("My Lists")),
            actions=[ft.IconButton(ft.Icons.ADD, tooltip=_("New list"), on_click=open_create_dialog)],
        ),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view


# Size reason: over the limits until BACKLOG B38 splits it.
def list_detail_view(page: ft.Page, api: ApiClient) -> ft.View:  # noqa: C901, PLR0915 until BACKLOG B38 splits it
    _ = tr(page)
    notify = make_notifier(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=4)
    list_id = page.session.store.get("list_id")
    state: dict = {"list": None}
    saving = SingleAction(page, api, lambda msg: notify(msg, error=True))

    # the moves are shown at once and sent one request at a time, always the
    # order as it is by then: rapid taps each build on the one before
    order = {"sending": False, "changed": False}

    def send_order():
        order["changed"] = True
        if order["sending"]:
            return
        order["sending"] = True

        def send():
            while order["changed"]:
                order["changed"] = False
                api.reorder_list_items(list_id, [it["id"] for it in state["list"]["items"]])

        def done():
            order["sending"] = False
            if order["changed"]:
                send_order()

        def failed(message: str):
            order["sending"] = False
            notify(message, error=True)
            load()  # back to the order the server has

        run_action(
            page,
            api,
            send,
            on_error=failed,
            unreachable_msg=_("Cannot reach server"),
            on_success=done,
        )

    # Size reason: over the limits until BACKLOG B38 splits it.
    def item_row(item: dict, index: int, total: int) -> ft.Container:
        def do_remove(e):
            saving.run(lambda: api.remove_list_item(list_id, item["id"]), load)

        def move(delta: int):
            items = state["list"]["items"]
            pos = next(i for i, it in enumerate(items) if it["id"] == item["id"])
            new_pos = pos + delta
            if not (0 <= new_pos < len(items)):
                return
            items[pos], items[new_pos] = items[new_pos], items[pos]
            paint()
            send_order()

        return ft.Container(
            content=ft.Row(
                [
                    poster_image(api, item.get("poster_url"), ft.Icons.MOVIE_OUTLINED),
                    ft.Text(item["title"], expand=True, size=14),
                    ft.Column(
                        [
                            ft.IconButton(
                                ft.Icons.KEYBOARD_ARROW_UP,
                                icon_size=16,
                                width=28,
                                height=22,
                                disabled=index == 0,
                                tooltip=_("Move up"),
                                on_click=lambda e: move(-1),
                            ),
                            ft.IconButton(
                                ft.Icons.KEYBOARD_ARROW_DOWN,
                                icon_size=16,
                                width=28,
                                height=22,
                                disabled=index == total - 1,
                                tooltip=_("Move down"),
                                on_click=lambda e: move(1),
                            ),
                        ],
                        spacing=0,
                    ),
                    ft.IconButton(ft.Icons.CLOSE, icon_size=18, tooltip=_("Remove"), on_click=do_remove),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
            ),
            padding=ft.Padding.symmetric(vertical=4),
        )

    latest: dict = {"token": None}  # the newest load of this list: an overtaken one must not paint over it

    def load():
        if list_id is None:
            content.controls = [ft.Text(_("Could not load list"), color=text_error())]
            page.update()
            return
        token = latest["token"] = object()
        try:
            lst = api.get_list(list_id)
        except Exception as err:
            if isinstance(err, ApiError) and handle_401(page, api, err):
                return
            log_api_failure(_log, "could not load list id=%r", list_id)
            if latest["token"] is token:
                _show_load_error(page, content, _("Could not load list"), load=load)
            return
        if latest["token"] is not token:
            return

        state["list"] = lst
        paint()

    def paint():
        items = state["list"]["items"]
        if not items:
            content.controls = [
                ft.Text(_("This list is empty"), color=ft.Colors.ON_SURFACE_VARIANT),
            ]
        else:
            content.controls = [item_row(item, i, len(items)) for i, item in enumerate(items)]
        page.update()

    view = themed_view(
        page,
        route="/list-detail",
        appbar=ft.AppBar(leading=back_button(page, "/lists"), title=ft.Text(_("List"))),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
