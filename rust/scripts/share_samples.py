#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:33.496010
Revised: 2026/12/25 13:52:33.496010

Draws the old app's share cards from invented words and no pictures, to look at beside the new app's.

The same cards as `sample_cards_are_written` in rust/crates/platform/share/src/pictures.rs. Run it with the old
app's own environment, from the repository's root:

    uv run python rust/scripts/share_samples.py <folder>

It writes title.png, episode.png, season.png, grid.png and comment.png into the folder, and asks no server.
"""

import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "src" / "renar_frontend"


class NoPictures:
    """Stands in for the server: no picture has an address, so every card draws its stand-in."""

    def poster_src(self, url, size=None):
        """No address for any picture."""
        return None


def grades() -> list[tuple[int, list[int | None]]]:
    """Five seasons of nine to thirteen episodes, with every band, a 100 and some gaps."""
    seasons = []
    for number in range(1, 6):
        marks = [(number * 7 + episode * 13) % 110 for episode in range(1, 9 + number)]
        seasons.append((number, [None if mark > 100 else mark for mark in marks]))
    seasons[0][1][0] = 75
    seasons[0][1][1] = 100
    return seasons


def hero_cards(api) -> dict:
    """The title's, the episode's and the season's card."""
    from share_title_cards import (
        SeasonCard,
        TitleCard,
        build_season_card,
        build_title_card,
    )

    title = TitleCard(
        title="Winter Meridian", poster_url=None, year=2021, rating=87, rating_source="renar", kind="TV Show",
        extra_meta=["3 seasons · 24 episodes", "Ended (2023)"], show_ended=True,
    )  # fmt: skip
    episode = TitleCard(
        title="The Long Night of the Harbour", poster_url=None, air_date="05 Jan 2022", rating=100,
        rating_source="tmdb", kind="TV Show · Episode", show_name="Winter Meridian", show_status=("Airing", False),
        episode_label="3×01", extra_meta=["Aired"], episode_status_kind="aired",
    )  # fmt: skip
    season = SeasonCard(
        season_label="TV Show · Season", show_title="Winter Meridian", season_title="Season 2", meta="8 episodes",
        extra_meta=["05 Jan 2022 – 23 Feb 2022", "Aired"], season_status_kind="aired",
        show_status=("Ended (2023)", True), rating=99,
    )  # fmt: skip
    return {
        "title": build_title_card(api, title),
        "episode": build_title_card(api, episode),
        "season": build_season_card(api, season),
    }


def other_cards(api) -> dict:
    """The grid of grades and the comment's card."""
    from share_comment import build_comment_card
    from share_comment_layout import CommentCard
    from share_grid_card import GridCard, build_episode_grid_card

    grid = GridCard(
        show_title="Winter Meridian",
        kind="TV Show · Episode grades",
        source_label="Renar average",
    )
    comment = CommentCard(
        title="The Long Night of the Harbour", poster_url=None,
        comment_text="Slow, cold and worth every minute. The last scene on the pier is the best of the season.",
        author_name="reader", author_ring_color="#83a598", author_name_color="#101010", author_badge="verified",
        author_seen=True, author_rating=92, created_at="05 Jan 2022", likes=12, dislikes=1,
        kind="TV Show · Episode", show_title="Winter Meridian", episode_label="3×01",
    )  # fmt: skip
    return {
        "grid": build_episode_grid_card(api, grid, grades()),
        "comment": build_comment_card(api, comment),
    }


def main() -> None:
    """Draws every card into the folder named on the command line."""
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(SOURCE))
    import share_files

    share_files.init(str(folder / "drawn"))
    api = NoPictures()
    for name, drawn in {**hero_cards(api), **other_cards(api)}.items():
        shutil.copyfile(drawn, folder / f"{name}.png")
    shutil.rmtree(folder / "drawn")


if __name__ == "__main__":
    main()
