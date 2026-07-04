"""Upcoming view: countdowns to next episodes and film releases (TV Time style)."""
import flet as ft

from api_client import ApiClient, ApiError
from views.nav import build_navbar


def _countdown(days: int) -> tuple[str, str]:
    """(big label, color) for the countdown badge."""
    if days == 0:
        return "TODAY", ft.Colors.PRIMARY
    if days == 1:
        return "1 DAY", ft.Colors.PRIMARY
    if days < 7:
        return f"{days} DAYS", ft.Colors.SECONDARY
    if days < 30:
        weeks = round(days / 7)
        return f"{weeks} WK" + ("S" if weeks > 1 else ""), ft.Colors.ON_SURFACE_VARIANT
    months = round(days / 30)
    return f"{months} MO", ft.Colors.ON_SURFACE_VARIANT


def upcoming_view(page: ft.Page, api: ApiClient) -> ft.View:
    items_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    def tile(entry: dict) -> ft.Card:
        b64 = api.poster_b64(entry.get("poster_url"))
        leading = (
            ft.Image(src_base64=b64, width=44, height=66,
                     fit=ft.ImageFit.COVER, border_radius=6)
            if b64 else ft.Container(
                width=44, height=66, border_radius=6,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Icon(ft.Icons.MOVIE, size=20),
                alignment=ft.alignment.center)
        )
        if entry["media_type"] == "tv_show":
            what = (f"S{entry['season']:02d}E{entry['episode']:02d}"
                    + (f" · {entry['episode_name']}" if entry.get("episode_name") else ""))
        else:
            what = "Film release"
        label, color = _countdown(entry["days_until"])

        def open_title(e, item_id=entry["item_id"]):
            page.session.set("title_ctx", {"item_id": item_id, "back": "/upcoming"})
            page.go("/title")

        return ft.Card(
            content=ft.ListTile(
                leading=leading,
                title=ft.Text(entry["title"], weight=ft.FontWeight.W_500,
                              max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                subtitle=ft.Text(f"{what}\n{entry['date']}", size=12,
                                 color=ft.Colors.ON_SURFACE_VARIANT),
                trailing=ft.Column(
                    [ft.Text(label, size=14, weight=ft.FontWeight.BOLD, color=color)],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                on_click=open_title,
            )
        )

    def load():
        try:
            entries = api.upcoming()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            items_column.controls = [ft.Text(err.detail, color=ft.Colors.RED_400)]
            page.update()
            return
        except Exception:
            items_column.controls = [ft.Text("Cannot reach server",
                                             color=ft.Colors.RED_400)]
            page.update()
            return
        api.prefetch_posters([e.get("poster_url") for e in entries])
        items_column.controls = (
            [tile(e) for e in entries]
            if entries
            else [ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(ft.Icons.EVENT_AVAILABLE, size=48,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text("Nothing upcoming.\nShows you track will appear here "
                                "when new episodes are scheduled.",
                                text_align=ft.TextAlign.CENTER,
                                color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=40, alignment=ft.alignment.center,
            )]
        )
        page.update()

    view = ft.View(
        route="/upcoming",
        appbar=ft.AppBar(title=ft.Text("Upcoming")),
        navigation_bar=build_navbar(page, 2),
        controls=[items_column],
        padding=8,
    )
    items_column.controls = [ft.Row([ft.ProgressRing()],
                                    alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
