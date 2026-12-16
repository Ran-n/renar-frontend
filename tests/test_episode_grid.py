#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:45.077410
Revised: 2026/12/11 14:14:26.601477

Tests for the whole-show episode-grade share card: gathering the grades
(views/title/episode_grid.py), drawing the grid (share_grid_card), sharing it
(share.share_episode_grid_card) and the title page's source menu.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
from hypothesis import given
from hypothesis import strategies as st

import share
import share_canvas
import share_files
import share_grid
import share_grid_card
import share_palette
from api_client import ApiClient
from views.title.episode_grid import SOURCE_OWN, SOURCE_RENAR, SOURCE_TMDB, grades_grid, load_episode_grid


def _ep(season: int, episode: int, vote: float | None = None) -> dict:
    return {"season": season, "episode": episode, "name": f"E{episode}", "vote_average": vote}


def _api() -> MagicMock:
    api = MagicMock(spec=ApiClient)
    api.poster_src.return_value = None
    catalog = {1: [_ep(1, 2, 70), _ep(1, 1, 90)], 2: [_ep(2, 1, 0)], 3: []}
    api.catalog_season.side_effect = lambda title_id, number, lang: catalog[number]
    api.show_episode_ratings.return_value = [{"season": 1, "episode": 2, "average": 64, "count": 3}]
    api.list_episodes.return_value = {
        "watched": [
            {"season": 1, "episode": 1, "rating": 88, "rewatch_count": 0},
            {"season": 2, "episode": 1, "rating": None, "rewatch_count": 0},
        ]
    }
    return api


def _load(api, source, item_id=5):
    return load_episode_grid(api, title_id=202, item_id=item_id, season_numbers=[1, 2, 3], source=source, lang="gl")


class TestGradesGrid:
    def test_episodes_are_ordered_and_missing_grades_are_none(self):
        grid = grades_grid([(1, [_ep(1, 2), _ep(1, 1)])], {(1, 2): 70})
        assert grid == [(1, [None, 70])]

    def test_empty_seasons_are_left_out(self):
        assert grades_grid([(1, []), (2, [_ep(2, 1)])], {}) == [(2, [None])]


class TestLoadEpisodeGrid:
    def test_own_grades(self):
        """Own source: the viewer's episode ratings; watched-but-unrated
        and unwatched episodes are both None. Empty season 3 is dropped."""
        api = _api()
        assert _load(api, SOURCE_OWN) == [(1, [88, None]), (2, [None])]
        api.list_episodes.assert_called_once_with(5)
        api.show_episode_ratings.assert_not_called()

    def test_renar_average(self):
        api = _api()
        assert _load(api, SOURCE_RENAR) == [(1, [None, 64]), (2, [None])]
        api.show_episode_ratings.assert_called_once_with(202)  # one request for the whole show
        api.list_episodes.assert_not_called()

    def test_tmdb_average_treats_zero_as_no_grade(self):
        api = _api()
        assert _load(api, SOURCE_TMDB) == [(1, [90, 70]), (2, [None])]
        api.show_episode_ratings.assert_not_called()
        api.list_episodes.assert_not_called()

    def test_every_season_is_fetched_in_the_viewers_language(self):
        api = _api()
        _load(api, SOURCE_TMDB)
        assert sorted(c.args for c in api.catalog_season.call_args_list) == [
            (202, 1, "gl"),
            (202, 2, "gl"),
            (202, 3, "gl"),
        ]

    def test_own_grades_need_a_library_entry(self):
        with pytest.raises(ValueError, match="library entry"):
            _load(_api(), SOURCE_OWN, item_id=None)

    def test_unknown_source_rejected(self):
        with pytest.raises(ValueError, match="unknown grade source"):
            _load(_api(), "imdb")

    def test_a_failed_season_fetch_fails_the_whole_grid(self):
        """Never a grid with a season silently missing."""
        api = _api()
        api.catalog_season.side_effect = OSError("down")
        with pytest.raises(OSError):
            _load(api, SOURCE_TMDB)


class TestCellSize:
    def test_small_show_is_capped(self):
        cell, gap = share_grid.grid_cell_size(3, 4, 1400, area_h=800)
        assert cell == share_grid._GRID_CELL_MAX
        assert gap == 12

    def test_tall_show_is_limited_by_its_rows(self):
        cell, gap = share_grid.grid_cell_size(3, 8, 1400, area_h=800)
        assert (cell, gap) == (90, 11)

    def test_empty_grid(self):
        assert share_grid.grid_cell_size(0, 0, 1400, area_h=800) == (0, 0)

    @pytest.mark.property
    @given(columns=st.integers(1, 60), rows=st.integers(1, 60))
    def test_grid_always_fits_its_area(self, columns, rows):
        """Whatever the show's shape, the whole grid stays inside the area."""
        cell, gap = share_grid.grid_cell_size(columns, rows, 1400, area_h=800)
        assert 1 <= cell <= share_grid._GRID_CELL_MAX
        assert columns * cell + (columns - 1) * gap <= 1400
        assert rows * cell + (rows - 1) * gap <= 800


def _dominant(cell) -> tuple[int, int, int]:
    """The cell's most common opaque color (its fill, not the digits)."""
    colors = cell.convert("RGBA").getcolors(maxcolors=1 << 20)
    return max((c for c in colors if c[1][3] == 255), key=lambda c: c[0])[1][:3]


class TestGridCell:
    @pytest.mark.parametrize("grade", [10, 37, 55, 64, 72, 85, 95, 99])
    def test_cell_fill_is_the_score_band_color(self, grade):
        assert _dominant(share_grid._grid_cell(80, grade)) == share_palette._score_color(grade)

    def test_ungraded_cell_is_grey_and_carries_no_number(self):
        cell = share_grid._grid_cell(80, None)
        assert _dominant(cell) == share_grid._GRID_EMPTY
        # away from the anti-aliased rounded edge, the cell is one flat grey
        inner = cell.crop((8, 8, 72, 72))
        assert {c[1][:3] for c in inner.getcolors(maxcolors=1 << 20)} == {share_grid._GRID_EMPTY}

    def test_100_is_a_rainbow_not_a_flat_color(self):
        cell = share_grid._grid_cell(80, 100).convert("RGB")
        left, right = cell.getpixel((8, 40)), cell.getpixel((72, 40))
        assert left != right

    def test_graded_cell_carries_its_number(self):
        """The digits add a second color to an otherwise flat cell."""
        cell = share_grid._grid_cell(80, 72)
        opaque = {c[1][:3] for c in cell.getcolors(maxcolors=1 << 20) if c[1][3] == 255}
        assert len(opaque) > 1

    def test_tiny_cell_drops_the_number(self):
        size = share_grid._GRID_NUMBER_MIN_CELL - 1
        inner = share_grid._grid_cell(size, 72).crop((6, 6, size - 6, size - 6))
        assert {c[1][:3] for c in inner.getcolors(maxcolors=1 << 20)} == {share_palette._score_color(72)}

    def test_corners_are_rounded(self):
        assert share_grid._grid_cell(80, 72).getpixel((0, 0))[3] == 0


class TestBuildGridCard:
    def _card(self, tmp_path, seasons, **kwargs):
        api = MagicMock()
        api.poster_src.return_value = None
        share_files.init(str(tmp_path))
        try:
            path = share_grid_card.build_episode_grid_card(
                api, share_grid_card.GridCard(show_title="Dark", **kwargs), seasons
            )
        finally:
            share_files._cache_dir = None
        Image, _, _, _ = share_canvas._pil()
        return path, Image.open(path).convert("RGB")

    def test_card_is_a_full_size_png(self, tmp_path):
        path, img = self._card(
            tmp_path, [(1, [80, None, 100])], kind="TV Show · Episode grades", source_label="My grades"
        )
        assert path.name.startswith("grid-")
        assert img.size == (share_palette._CARD_W, share_palette._CARD_H)

    def test_each_grade_lands_in_its_own_column_and_row(self, tmp_path):  # noqa: PLR0914 until BACKLOG B63 splits it
        """Season 1 is the first column, its episodes go down it; the cell
        of each (season, episode) has that grade's color."""
        seasons = [(1, [10, 72]), (2, [95])]
        _path, img = self._card(tmp_path, seasons)
        margin, side_w, header_h = 80, 520, 54
        area_x, area_y = margin + side_w + 60, margin + header_h
        area_w = share_palette._CARD_W - margin - area_x
        cell, gap = share_grid.grid_cell_size(2, 2, area_w, area_h=share_palette._CARD_H - margin - 150 - area_y)
        x0 = area_x + (area_w - (2 * cell + gap)) // 2

        def at(column: int, row: int):
            # near the cell's top-left corner, inside the rounding, clear of the digits
            return img.getpixel((x0 + column * (cell + gap) + cell // 2, area_y + row * (cell + gap) + 6))

        assert at(0, 0) == share_palette._score_color(10)
        assert at(0, 1) == share_palette._score_color(72)
        assert at(1, 0) == share_palette._score_color(95)
        assert at(1, 1) not in {share_palette._score_color(v) for v in (10, 72, 95)}  # no episode there

    def test_a_30_season_show_still_renders(self, tmp_path):
        _path, img = self._card(tmp_path, [(n, [70] * 24) for n in range(1, 31)])
        assert img.size == (share_palette._CARD_W, share_palette._CARD_H)

    def test_no_seasons_renders_an_empty_card(self, tmp_path):
        _path, img = self._card(tmp_path, [])
        assert img.size == (share_palette._CARD_W, share_palette._CARD_H)


def _page() -> MagicMock:
    page = MagicMock()
    page.run_thread.side_effect = lambda fn: fn()
    page.run_task.side_effect = lambda fn: asyncio.run(fn())
    return page


class TestShareEpisodeGridCard:
    def _share(self, tmp_path, load_seasons, build=None):
        card = tmp_path / "grid.png"
        card.write_bytes(b"png")
        notify = MagicMock()
        sheet = MagicMock()
        sheet.share_files = AsyncMock(return_value=None)
        with (
            patch.object(share, "tr", side_effect=lambda page: lambda s: s),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(
                share.share_grid_card, "build_episode_grid_card", build or MagicMock(return_value=card)
            ) as built,
            patch.object(share.ft, "Share", return_value=sheet),
            patch.object(share, "log_api_failure"),
        ):
            share.share_episode_grid_card(
                _page(),
                MagicMock(),
                share_grid_card.GridCard(
                    show_title="Dark",
                    kind="TV Show · Episode grades",
                    source_label="My grades",
                    poster_url="/p.jpg",
                    backdrop_url="/b.jpg",
                ),
                load_seasons=load_seasons,
            )
        return built, notify, sheet

    def test_loads_builds_and_shares(self, tmp_path):
        built, notify, sheet = self._share(tmp_path, lambda: [(1, [80, None])])
        card = built.call_args.args[1]
        assert card == share_grid_card.GridCard(
            show_title="Dark",
            kind="TV Show · Episode grades",
            source_label="My grades",
            poster_url="/p.jpg",
            backdrop_url="/b.jpg",
        )
        assert built.call_args.args[2] == [(1, [80, None])]
        sheet.share_files.assert_called_once()
        notify.assert_not_called()

    def test_load_failure_is_reported_and_nothing_is_built(self, tmp_path):
        def boom():
            raise OSError("down")

        built, notify, sheet = self._share(tmp_path, boom)
        built.assert_not_called()
        sheet.share_files.assert_not_called()
        notify.assert_called_once_with("Could not load episode grades", error=True)

    def test_show_without_episodes_is_reported(self, tmp_path):
        built, notify, _sheet = self._share(tmp_path, lambda: [])
        built.assert_not_called()
        notify.assert_called_once_with("No episodes to show yet", error=True)

    def test_build_failure_is_reported(self, tmp_path):
        _built, notify, sheet = self._share(tmp_path, lambda: [(1, [80])], build=MagicMock(side_effect=OSError("disk")))
        sheet.share_files.assert_not_called()
        assert notify.call_args.kwargs == {"error": True}
        assert notify.call_args.args[0] == "Could not create share image"  # the type name goes to the log


def _grid_button(view) -> ft.PopupMenuButton:
    from test_title_view import _season_header

    return next(c for c in _season_header(view).controls if isinstance(c, ft.PopupMenuButton))


class TestTitlePageMenu:
    def test_library_show_offers_all_three_sources(self):
        from test_title_view import build_show_view

        view, _page_, _api_ = build_show_view()
        button = _grid_button(view)
        assert button.icon == ft.Icons.GRID_ON
        assert button.tooltip == "Share episode grades"
        assert [i.content for i in button.items] == ["My grades", "Renar average", "TMDB average"]
        assert len({i.icon for i in button.items}) == 3

    def test_catalog_show_has_no_my_grades(self):
        """Not in the library: there are no own grades to share."""
        from test_title_view import fake_page, make_api, make_show_details

        from views.title.title_view import title_view

        ctx = {
            "catalog": {"title_id": 202, "title": "Dark", "year": 2017, "poster_url": None, "vote_average": None},
            "media_type": "tv_show",
            "back": "/explore",
        }
        api = make_api()
        api.get_media_by_title.return_value = None
        api.catalog_details.return_value = make_show_details()
        api.catalog_season.return_value = []
        view = title_view(fake_page(ctx), api)
        assert [i.content for i in _grid_button(view).items] == ["Renar average", "TMDB average"]

    def test_picking_a_source_shares_the_grid_from_it(self):
        from test_title_view import build_show_view

        view, _page_, api = build_show_view()
        with patch("views.title.title_view.share_episode_grid_card") as share_card:
            _grid_button(view).items[1].on_click(None)  # Renar average
        card = share_card.call_args.args[2]
        assert card.source_label == "Renar average"
        assert card.kind == "TV Show · Episode grades"
        api.show_episode_ratings.return_value = [{"season": 1, "episode": 1, "average": 64, "count": 2}]
        assert share_card.call_args.kwargs["load_seasons"]() == [(1, [64])]
        api.show_episode_ratings.assert_called_once_with(202)

    def test_my_grades_reads_the_library_entry(self):
        from test_title_view import build_show_view

        view, _page_, api = build_show_view()
        with patch("views.title.title_view.share_episode_grid_card") as share_card:
            _grid_button(view).items[0].on_click(None)
        api.list_episodes.return_value = {"watched": [{"season": 1, "episode": 1, "rating": 91, "rewatch_count": 0}]}
        assert share_card.call_args.kwargs["load_seasons"]() == [(1, [91])]
