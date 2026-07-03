"""Stats view: watch time and library statistics, TV Time style."""
import flet as ft

from api_client import ApiClient, ApiError
from views.nav import build_navbar


def format_watch_time(minutes: int) -> str:
    days, rem = divmod(minutes, 60 * 24)
    hours, mins = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    parts.append(f"{mins}m")
    return " ".join(parts)


def stat_card(value: str, label: str, icon: str, color: str) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            [
                ft.Icon(icon, color=color, size=28),
                ft.Text(value, size=22, weight=ft.FontWeight.BOLD),
                ft.Text(label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=12,
        padding=16,
        expand=True,
    )


def stats_view(page: ft.Page, api: ApiClient) -> ft.View:
    content = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=12)

    def load():
        try:
            s = api.stats()
        except ApiError as err:
            if err.status_code == 401:
                api.logout()
                page.go("/login")
                return
            s = None
        except Exception:
            s = None
        content.controls.clear()
        fill(s)
        page.update()

    def fill(s: dict | None):
        if s is None:
            content.controls.append(
                ft.Text("Could not load stats", color=ft.Colors.RED_400))
            return
        content.controls.extend(
            [
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("TOTAL WATCH TIME", size=12,
                                    color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(format_watch_time(s["total_watch_minutes"]),
                                    size=40, weight=ft.FontWeight.BOLD),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=4,
                    ),
                    bgcolor=ft.Colors.PRIMARY_CONTAINER,
                    border_radius=16,
                    padding=24,
                    alignment=ft.alignment.center,
                ),
                ft.Row(
                    [
                        stat_card(str(s["films_watched"]), "Films watched",
                                  ft.Icons.MOVIE, ft.Colors.BLUE_400),
                        stat_card(str(s["episodes_watched"]), "Episodes watched",
                                  ft.Icons.TV, ft.Colors.GREEN_400),
                    ],
                    spacing=12,
                ),
                ft.Row(
                    [
                        stat_card(str(s["shows_completed"]), "Shows completed",
                                  ft.Icons.DONE_ALL, ft.Colors.PURPLE_300),
                        stat_card(str(s["shows_watching"]), "Watching now",
                                  ft.Icons.PLAY_ARROW, ft.Colors.ORANGE_400),
                    ],
                    spacing=12,
                ),
                ft.Row(
                    [
                        stat_card(str(s["youtube_watched"]), "YouTube watched",
                                  ft.Icons.PLAY_CIRCLE, ft.Colors.RED_400),
                        stat_card(str(s["avg_rating"]) if s["avg_rating"] else "—",
                                  "Avg rating", ft.Icons.STAR, ft.Colors.AMBER_400),
                    ],
                    spacing=12,
                ),
                ft.Row(
                    [
                        stat_card(str(s.get("favorites", 0)), "Favorites",
                                  ft.Icons.FAVORITE, ft.Colors.PINK_300),
                        stat_card(str(s["total_items"]), "Total saved",
                                  ft.Icons.BOOKMARK, ft.Colors.CYAN_400),
                    ],
                    spacing=12,
                ),
            ]
        )
        if s["top_genres"]:
            content.controls.append(ft.Text("Top genres", size=16, weight=ft.FontWeight.W_600))
            content.controls.append(
                ft.Row(
                    [
                        ft.Chip(label=ft.Text(f"{g['genre']} · {g['count']}"))
                        for g in s["top_genres"]
                    ],
                    wrap=True,
                )
            )

    view = ft.View(
        route="/stats",
        appbar=ft.AppBar(title=ft.Text("Stats")),
        navigation_bar=build_navbar(page, 2),
        controls=[content],
        padding=16,
    )
    content.controls = [ft.Row([ft.ProgressRing()],
                               alignment=ft.MainAxisAlignment.CENTER)]
    page.run_thread(load)
    return view
