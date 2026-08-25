#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/24 12:40:01.902083
Revised: 2026/08/24 12:40:01.902083

Custom lists: "My Lists" overview (create/rename/delete) and a single
list's browse screen (remove item, reorder via up/down). Independent of
LibraryEntry's own tracking status — a title can sit in any number of a
user's lists regardless of whether/how they're tracking it.
"""

import logging

import flet as ft

from api_client import ApiClient, ApiError, log_api_failure
from i18n import tr
from views.ui import back_button, handle_401, loading_row, make_notifier, poster_image, run_action

_log = logging.getLogger(__name__)


def _name_dialog(page: ft.Page, _, title: str, initial: str, on_submit) -> None:
    name_field = ft.TextField(label=_("Name"), value=initial, autofocus=True, max_length=100)
    err_text = ft.Text(color=ft.Colors.ERROR, visible=False, size=12)
    save_btn = ft.TextButton(_("Save"))

    def do_submit(e):
        name = (name_field.value or "").strip()
        if not name:
            err_text.value = _("Name is required")
            err_text.visible = True
            page.update()
            return
        on_submit(name)

    save_btn.on_click = do_submit
    name_field.on_submit = do_submit
    page.show_dialog(
        ft.AlertDialog(
            title=ft.Row(
                [ft.Text(title), ft.IconButton(ft.Icons.CLOSE, on_click=lambda e: page.pop_dialog())],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            content=ft.Column([name_field, err_text], tight=True, width=320),
            actions=[save_btn],
        )
    )


def open_add_to_list_dialog(
    page: ft.Page,
    api: ApiClient,
    notify,
    media_type: str,
    tmdb_id: int | None,
    title: str,
) -> None:
    """Shared "Add to list…" picker — a checkbox per existing list plus an
    inline "new list" option — called from both the library grid's per-item
    menu and the title page's action row."""
    _ = tr(page)

    def add_to(list_id: int, list_name: str):
        def action():
            return api.add_list_item(list_id, media_type, tmdb_id, title)

        run_action(
            page,
            api,
            action,
            on_error=lambda msg: notify(msg, error=True),
            unreachable_msg=_("Cannot reach server"),
            on_success=lambda: (
                page.pop_dialog(),
                notify(_('Added to "{name}"').format(name=list_name)),
            ),
        )

    def open_new_list(e):
        page.pop_dialog()

        def submit(name):
            def action():
                lst = api.create_list(name)
                api.add_list_item(lst["id"], media_type, tmdb_id, title)
                return lst

            run_action(
                page,
                api,
                action,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=lambda: (
                    page.pop_dialog(),
                    notify(_('Added to "{name}"').format(name=name)),
                ),
            )

        _name_dialog(page, _, _("New list"), "", submit)

    body = ft.Column([loading_row(page)], tight=True, width=320, height=80)
    dialog = ft.AlertDialog(
        title=ft.Row(
            [ft.Text(_("Add to list")), ft.IconButton(ft.Icons.CLOSE, on_click=lambda e: page.pop_dialog())],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        content=body,
    )
    page.show_dialog(dialog)

    def load():
        try:
            lists = api.lists()
        except Exception:
            log_api_failure(_log, "could not load lists for add-to-list picker")
            body.controls = [ft.Text(_("Could not load lists"), color=ft.Colors.ERROR)]
            page.update()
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
        body.height = None
        page.update()

    page.run_thread(load)


def lists_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    notify = make_notifier(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=8)

    def open_list(lst: dict):
        page.session.store.set("list_id", lst["id"])
        page.navigate("/list-detail")

    def list_tile(lst: dict) -> ft.Container:
        def do_rename(e):
            def submit(name):
                def action():
                    return api.rename_list(lst["id"], name)

                run_action(
                    page,
                    api,
                    action,
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=lambda: (page.pop_dialog(), load()),
                )

            _name_dialog(page, _, _("Rename list"), lst["name"], submit)

        def do_delete(e):
            def confirm(e):
                run_action(
                    page,
                    api,
                    lambda: api.delete_list(lst["id"]),
                    on_error=lambda msg: notify(msg, error=True),
                    unreachable_msg=_("Cannot reach server"),
                    on_success=lambda: (page.pop_dialog(), load()),
                )

            page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text(_("Delete list?")),
                    content=ft.Text(
                        _('This removes "{name}" — the titles in it stay in your library.').format(name=lst["name"])
                    ),
                    actions=[
                        ft.TextButton(_("Cancel"), on_click=lambda e: page.pop_dialog()),
                        ft.TextButton(_("Delete"), style=ft.ButtonStyle(color=ft.Colors.ERROR), on_click=confirm),
                    ],
                )
            )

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
        def submit(name):
            run_action(
                page,
                api,
                lambda: api.create_list(name),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=lambda: (page.pop_dialog(), load()),
            )

        _name_dialog(page, _, _("New list"), "", submit)

    def load():
        try:
            lists = api.lists()
        except ApiError as err:
            if handle_401(page, api, err):
                return
            log_api_failure(_log, "could not load lists")
            content.controls = [ft.Text(_("Could not load lists"), color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            log_api_failure(_log, "could not load lists")
            content.controls = [ft.Text(_("Could not load lists"), color=ft.Colors.ERROR)]
            page.update()
            return

        if not lists:
            content.controls = [
                ft.Container(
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
            ]
        else:
            content.controls = [list_tile(lst) for lst in lists]
        page.update()

    view = ft.View(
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


def list_detail_view(page: ft.Page, api: ApiClient) -> ft.View:
    _ = tr(page)
    notify = make_notifier(page)
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=4)
    list_id = page.session.store.get("list_id")
    state: dict = {"list": None}

    def item_row(item: dict, index: int, total: int) -> ft.Container:
        def do_remove(e):
            run_action(
                page,
                api,
                lambda: api.remove_list_item(list_id, item["id"]),
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
            )

        def move(delta: int):
            items = state["list"]["items"]
            order = [i["id"] for i in items]
            pos = order.index(item["id"])
            new_pos = pos + delta
            if not (0 <= new_pos < len(order)):
                return
            order[pos], order[new_pos] = order[new_pos], order[pos]

            def action():
                return api.reorder_list_items(list_id, order)

            run_action(
                page,
                api,
                action,
                on_error=lambda msg: notify(msg, error=True),
                unreachable_msg=_("Cannot reach server"),
                on_success=load,
            )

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
                                on_click=lambda e: move(-1),
                            ),
                            ft.IconButton(
                                ft.Icons.KEYBOARD_ARROW_DOWN,
                                icon_size=16,
                                width=28,
                                height=22,
                                disabled=index == total - 1,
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

    def load():
        if list_id is None:
            content.controls = [ft.Text(_("Could not load list"), color=ft.Colors.ERROR)]
            page.update()
            return
        try:
            lst = api.get_list(list_id)
        except ApiError as err:
            if handle_401(page, api, err):
                return
            log_api_failure(_log, "could not load list id=%r", list_id)
            content.controls = [ft.Text(_("Could not load list"), color=ft.Colors.ERROR)]
            page.update()
            return
        except Exception:
            log_api_failure(_log, "could not load list id=%r", list_id)
            content.controls = [ft.Text(_("Could not load list"), color=ft.Colors.ERROR)]
            page.update()
            return

        state["list"] = lst
        items = lst["items"]
        if not items:
            content.controls = [
                ft.Text(_("This list is empty"), color=ft.Colors.ON_SURFACE_VARIANT),
            ]
        else:
            content.controls = [item_row(item, i, len(items)) for i, item in enumerate(items)]
        page.update()

    view = ft.View(
        route="/list-detail",
        appbar=ft.AppBar(leading=back_button(page, "/lists"), title=ft.Text(_("List"))),
        controls=[content],
        padding=16,
    )
    content.controls = [loading_row(page)]
    page.run_thread(load)
    return view
