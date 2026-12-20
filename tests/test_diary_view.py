#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/14 00:22:44.925444
Revised: 2026/12/20 17:57:09.287456

Unit tests for views/stats/diary_view.py — the watch log: day headers, row
content, opening an entry, the type and date filters with their
persistence, paging on scroll, and the empty and error states. Fake Page
(synchronous run_thread/run_task, lazy_list's _commit applied inline) and a
MagicMock ApiClient; SharedPreferences is an in-memory stand-in.
"""

# File-size reason: over 500 lines until the split planned in BACKLOG.md B63 lands.

import asyncio
from datetime import UTC, date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft
import httpx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from api_client import ApiClient, ApiError
from api_params import DiaryQuery, StreamingPlatforms
from client_clock import local_utc_offset_minutes
from media_labels import format_date
from views.stats import diary_view as diary_module
from views.stats.diary_view import (
    PAGE_SIZE,
    diary_view,
    entry_day,
    load_diary_filters,
    mark_day_starts,
    range_utc_offsets,
    save_diary_filters,
)


def _id(s):
    """Identity translator — returns the English source string unchanged."""
    return s


class _MemoryPrefs:
    store: dict = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value):
        self.store[key] = value


@pytest.fixture(autouse=True)
def memory_prefs(monkeypatch):
    _MemoryPrefs.store = {}
    monkeypatch.setattr(diary_module.ft, "SharedPreferences", _MemoryPrefs)
    # fill_chunked commits through the page's event loop; apply inline here
    monkeypatch.setattr("views.lazy_list._commit", lambda page, mutate: mutate())
    return _MemoryPrefs.store


def fake_page() -> SimpleNamespace:
    session: dict = {}
    page = SimpleNamespace()
    page._renar_lang = "en"
    page.theme_mode = ft.ThemeMode.DARK
    page.width = 480
    page.height = 850
    page.update = lambda: None
    page.run_thread = lambda fn, *a, **k: fn(*a, **k)
    page.run_task = lambda fn, *a, **k: asyncio.run(fn(*a, **k))
    page.session = SimpleNamespace(store=SimpleNamespace(set=session.__setitem__, get=session.get))
    page._session = session
    page.navigated = []
    page.navigate = page.navigated.append
    page.views = []
    page.dialogs = []
    page.show_dialog = page.dialogs.append
    return page


def make_entry(**overrides) -> dict:
    base = {
        "type": "episode",
        "item_id": 3,
        "title_id": 70523,
        "media_type": "tv_show",
        "title": "Dark",
        "poster_url": None,
        "watched_at": "2026-05-10T12:00:00+00:00",
        "rating": None,
        "season": 1,
        "episode": 2,
        "episode_name": "Lies",
    }
    base.update(overrides)
    return base


def make_film(**overrides) -> dict:
    return make_entry(
        **{
            "type": "film",
            "item_id": 4,
            "title_id": 949,
            "media_type": "film",
            "title": "Heat",
            "season": None,
            "episode": None,
            "episode_name": None,
        }
        | overrides
    )


def build(pages: list[list[dict]] | None = None, user: dict | None = None, user_id: int = 7):
    """Build the view; `pages` are the successive GET /diary results."""
    api = MagicMock(spec=ApiClient)
    api.user_id = user_id
    api.image_src.return_value = None
    api.poster_src.return_value = None
    api.me.return_value = user or {"is_premium": False}
    api.diary.side_effect = list(pages if pages is not None else [[]])
    page = fake_page()
    view = diary_view(page, api)
    return view, api, page


def chips(view: ft.View) -> list[ft.Container]:
    return view.controls[0].content.controls[:3]


def date_controls(view: ft.View):
    return view.controls[1].controls


def rows(view: ft.View) -> list[ft.Control]:
    return view.controls[2].controls


def texts(control) -> list[str]:
    """Every Text value under `control`, depth first."""
    found = []
    if isinstance(control, ft.Text):
        found.append(control.value)
    content = getattr(control, "content", None)
    if content is not None:
        found += texts(content)
    for child in getattr(control, "controls", None) or []:
        found += texts(child)
    return found


class TestPureHelpers:
    def test_entry_day_is_the_local_day_of_the_utc_stamp(self):
        stamp = "2026-05-10T12:00:00+00:00"
        assert entry_day({"watched_at": stamp}) == datetime.fromisoformat(stamp).astimezone().date()

    def test_local_utc_offset_matches_the_offset_entry_day_uses(self):
        """The filter and the day headers must cut days at the same local
        midnight (regression: the filter used UTC days, the headers local
        ones, so a watch just after local midnight fell out of its day)."""
        now = datetime.now().astimezone()
        assert local_utc_offset_minutes() == round(now.utcoffset().total_seconds() / 60)

    @pytest.mark.parametrize(("offset", "day"), [(120, date(2026, 5, 11)), (-300, date(2026, 5, 10))])
    def test_a_row_with_its_own_offset_is_listed_on_that_clock_s_day(self, offset, day):
        """23:00 UTC on 10 May is the 11th at +120 and still the 10th at -300."""
        entry = {"watched_at": "2026-05-10T23:00:00+00:00", "utc_offset_minutes": offset}
        assert entry_day(entry) == day

    def test_a_row_without_an_offset_uses_this_device_s_clock(self):
        stamp = "2026-05-10T23:00:00+00:00"
        for entry in ({"watched_at": stamp}, {"watched_at": stamp, "utc_offset_minutes": None}):
            assert entry_day(entry) == datetime.fromisoformat(stamp).astimezone().date()

    @pytest.mark.regression
    def test_a_watch_at_half_past_midnight_stays_on_its_own_day(self, monkeypatch):
        """Regression (item 51): an episode marked at 00:30 on a +120 phone was
        grouped by the clock of the device showing the diary (here UTC), so it
        was listed on the day before."""

        class UtcDevice(datetime):
            def astimezone(self, tz=None):
                return super().astimezone(tz or UTC)

        monkeypatch.setattr("views.stats.diary_view.datetime", UtcDevice)
        entry = {"watched_at": "2026-05-09T22:30:00+00:00", "utc_offset_minutes": 120}
        assert entry_day(entry) == date(2026, 5, 10)
        assert entry_day({"watched_at": "2026-05-09T22:30:00+00:00"}) == date(2026, 5, 9)

    def test_range_offsets_are_none_where_the_device_can_t_tell(self, monkeypatch):
        monkeypatch.setattr("views.stats.diary_view.local_utc_offset_minutes", lambda day=None: None)
        assert range_utc_offsets(date(2026, 5, 1), date(2026, 5, 2)) == (None, None)

    def test_range_offsets_follow_a_clock_change_inside_the_range(self, monkeypatch):
        """Regression: one offset (today's) was sent for both ends, so a
        range crossing a daylight-saving change was cut an hour off at its
        far end. Here the device is on UTC+2 until 25 Oct 2026, UTC+1 after."""
        change = datetime(2026, 10, 25, 3, 0)

        class FakeDatetime(datetime):
            def astimezone(self, tz=None):
                hours = 2 if self.replace(tzinfo=None) < change else 1
                return self.replace(tzinfo=timezone(timedelta(hours=hours)))

            @classmethod
            def now(cls, tz=None):
                return cls(2026, 11, 14, 12, 0)

            @classmethod
            def combine(cls, day, at):
                return cls(day.year, day.month, day.day, at.hour, at.minute)

        monkeypatch.setattr("client_clock.datetime", FakeDatetime)
        # 24 Oct opens at UTC+2; 26 Oct closes (midnight of the 27th) at UTC+1
        assert range_utc_offsets(date(2026, 10, 24), date(2026, 10, 26)) == (120, 60)
        assert range_utc_offsets(date(2026, 10, 24), date(2026, 10, 24)) == (120, 120)
        assert range_utc_offsets(date(2026, 10, 25), date(2026, 10, 25)) == (120, 60)  # the 25-hour day itself
        # a missing bound falls back to the offset in force now
        assert range_utc_offsets(None, None) == (60, 60)
        assert range_utc_offsets(date(2026, 10, 1), None) == (120, 60)

    def test_mark_day_starts_flags_only_the_first_entry_of_each_day(self):
        entries = [
            make_entry(watched_at="2026-05-10T12:00:00+00:00"),
            make_entry(watched_at="2026-05-10T11:00:00+00:00"),
            make_entry(watched_at="2026-05-08T12:00:00+00:00"),
        ]
        last = mark_day_starts(entries, None)
        assert [e["_day"] is not None for e in entries] == [True, False, True]
        assert last == entry_day(entries[-1])

    def test_mark_day_starts_continues_a_day_across_pages(self):
        """The first entry of a page gets no header when the previous page
        ended on the same day."""
        first = [make_entry(watched_at="2026-05-10T12:00:00+00:00")]
        second = [make_entry(watched_at="2026-05-10T11:00:00+00:00")]
        last = mark_day_starts(first, None)
        mark_day_starts(second, last)
        assert second[0]["_day"] is None

    @pytest.mark.property
    @given(days=st.lists(st.integers(min_value=1, max_value=28), max_size=30), split=st.integers(0, 30))
    def test_headers_equal_distinct_day_runs_however_pages_split(self, days, split):
        """One header per run of same-day entries, wherever the page breaks."""
        entries = [make_entry(watched_at=f"2026-05-{d:02d}T12:00:00+00:00") for d in sorted(days, reverse=True)]
        split = min(split, len(entries))
        last = mark_day_starts(entries[:split], None)
        mark_day_starts(entries[split:], last)
        assert sum(e["_day"] is not None for e in entries) == len(set(days))


class TestRendering:
    def test_route_and_title(self):
        view, *_ = build()
        assert view.route == "/stats/diary"
        assert view.appbar.title.value == "Diary"

    def test_empty_diary_shows_empty_state(self):
        view, *_ = build([[]])
        assert texts(rows(view)[0]) == ["Nothing watched yet"]

    def test_episode_row_shows_show_label_name_and_day_header(self):
        view, *_ = build([[make_entry()]])
        assert texts(rows(view)[0])[:3] == [format_date(entry_day(make_entry()), _id), "Dark", "1×02 · Lies"]

    def test_episode_without_a_name_shows_only_its_label(self):
        view, *_ = build([[make_entry(episode_name=None)]])
        assert "1×02" in texts(rows(view)[0])

    def test_film_row_says_film(self):
        view, *_ = build([[make_film()]])
        assert texts(rows(view)[0])[1:3] == ["Heat", "Film"]

    def test_second_entry_of_a_day_has_no_header(self):
        view, *_ = build([[make_entry(), make_film(watched_at="2026-05-10T11:00:00+00:00")]])
        assert isinstance(rows(view)[0], ft.Column)  # header + row
        assert isinstance(rows(view)[1], ft.Container)  # bare row

    def test_rating_chip_only_when_rated(self):
        view, *_ = build([[make_entry(rating=87), make_entry(watched_at="2026-05-09T12:00:00+00:00")]])
        assert "87" in texts(rows(view)[0])
        assert not any(t.isdigit() for t in texts(rows(view)[1])[1:])

    def test_premium_episode_label_style_is_used(self):
        view, *_ = build([[make_entry()]], user={"is_premium": True, "episode_label_style": "literal"})
        assert "S01E02 · Lies" in texts(rows(view)[0])

    def test_me_failure_falls_back_to_the_default_label_style(self, caplog):
        api = MagicMock(spec=ApiClient)
        api.user_id = 7
        api.poster_src.return_value = None
        api.me.side_effect = OSError("down")
        api.diary.side_effect = [[make_entry()]]
        with caplog.at_level("WARNING"):
            view = diary_view(fake_page(), api)
        assert "1×02 · Lies" in texts(rows(view)[0])
        assert "could not load the episode label style" in caplog.text


class TestOpening:
    def _row_container(self, control):
        return control.controls[1] if isinstance(control, ft.Column) else control

    def test_episode_opens_the_episode_page_with_a_way_back(self):
        view, _api, page = build([[make_entry()]])
        self._row_container(rows(view)[0]).on_click(None)
        assert page.navigated == ["/episode"]
        assert page._session["episode_ctx"] == {
            "title_id": 70523,
            "item_id": 3,
            "show_title": "Dark",
            "show_poster_url": None,
            "season": 1,
            "episode": 2,
            "back": "/stats/diary",
        }

    def test_film_opens_the_title_page(self):
        view, _api, page = build([[make_film()]])
        self._row_container(rows(view)[0]).on_click(None)
        assert page.navigated == ["/title"]
        assert page._session["title_ctx"] == {"item_id": 4, "back": "/stats/diary", "media_type": "film"}

    def test_episode_of_a_show_without_catalog_id_opens_the_title_page(self):
        """The episode page needs a TMDB id; without one the show's own
        page is the closest thing."""
        view, _api, page = build([[make_entry(title_id=None)]])
        self._row_container(rows(view)[0]).on_click(None)
        assert page.navigated == ["/title"]


class TestFilters:
    def test_first_fetch_is_unfiltered_page_one(self):
        _view, api, _page = build()
        api.diary.assert_called_once_with(
            DiaryQuery(
                page=1,
                page_size=PAGE_SIZE,
                kind=None,
                since=None,
                until=None,
                lang="en",
                utc_offset=local_utc_offset_minutes(),
                utc_offset_to=local_utc_offset_minutes(),
            )
        )

    def test_type_chip_refetches_and_persists(self, memory_prefs):
        view, api, _page = build([[], []])
        chips(view)[1].on_click(None)  # Films
        assert api.diary.call_args.args[0].kind == "film"
        assert memory_prefs["renar.diary.filter_type.7"] == "film"
        assert texts(rows(view)[0]) == ["Nothing watched matches these filters"]

    def test_saved_filters_apply_to_the_first_fetch(self, memory_prefs):
        memory_prefs.update({
            "renar.diary.filter_type.7": "episode",
            "renar.diary.filter_from.7": "2026-05-01",
            "renar.diary.filter_to.7": "2026-05-31",
        })
        view, api, _page = build()
        api.diary.assert_called_once_with(
            DiaryQuery(
                page=1,
                page_size=PAGE_SIZE,
                kind="episode",
                since=date(2026, 5, 1),
                until=date(2026, 5, 31),
                lang="en",
                utc_offset=local_utc_offset_minutes(date(2026, 5, 1)),
                utc_offset_to=local_utc_offset_minutes(date(2026, 6, 1)),
            )
        )
        from_button, to_button, clear_button = date_controls(view)
        assert from_button.content.value == "01 May 2026"
        assert to_button.content.value == "31 May 2026"
        assert clear_button.visible is True

    def test_saved_filters_are_per_account(self, memory_prefs):
        memory_prefs["renar.diary.filter_type.8"] = "film"
        _view, api, _page = build(user_id=7)
        assert api.diary.call_args.args[0].kind is None

    def test_junk_saved_values_are_ignored(self, memory_prefs):
        memory_prefs.update({"renar.diary.filter_type.7": "show", "renar.diary.filter_from.7": "soon"})
        _view, api, _page = build()
        assert (api.diary.call_args.args[0].kind, api.diary.call_args.args[0].since) == (None, None)

    # Size reason: over the limits until BACKLOG B63 splits it.
    def _pick(self, view, page, index: int, day):
        date_controls(view)[index].on_click(None)
        picker = page.dialogs[-1]
        picker.value = day
        picker.on_change(SimpleNamespace(control=picker))

    def test_picking_dates_refetches_persists_and_labels_the_buttons(self, memory_prefs):
        view, api, page = build([[], [], []])
        from_button, to_button, clear_button = date_controls(view)
        assert (from_button.content.value, to_button.content.value) == ("From", "To")
        assert clear_button.visible is False
        self._pick(view, page, 0, datetime(2026, 5, 1))  # the picker hands back a datetime
        assert api.diary.call_args.args[0].since == date(2026, 5, 1)
        self._pick(view, page, 1, date(2026, 5, 31))
        assert api.diary.call_args.args[0].until == date(2026, 5, 31)
        assert memory_prefs["renar.diary.filter_from.7"] == "2026-05-01"
        assert memory_prefs["renar.diary.filter_to.7"] == "2026-05-31"
        assert from_button.content.value == "01 May 2026"
        assert clear_button.visible is True

    @pytest.mark.regression
    def test_a_picked_day_east_of_utc_is_that_day(self, monkeypatch):
        """Regression: the picker sends the local midnight of the day picked as a
        UTC instant; on a +01:00 clock, 2 Mar arrived as 1 Mar 23:00 UTC and the
        filter started a day early."""
        plus_one = timezone(timedelta(hours=1))

        class PlusOneDevice(datetime):
            def astimezone(self, tz=None):
                return super().astimezone(tz or plus_one)

        monkeypatch.setattr("client_clock.datetime", PlusOneDevice)
        view, api, page = build([[], []])
        self._pick(view, page, 0, PlusOneDevice(2026, 3, 1, 23, 0, tzinfo=UTC))
        assert api.diary.call_args.args[0].since == date(2026, 3, 2)

    def test_picker_cannot_go_past_today(self):
        view, _api, page = build()
        date_controls(view)[0].on_click(None)
        assert page.dialogs[-1].last_date == date.today()

    def test_start_after_end_moves_the_end(self):
        """An inverted range is never sent: the other bound follows."""
        view, api, page = build([[], [], []])
        self._pick(view, page, 1, date(2026, 5, 10))
        self._pick(view, page, 0, date(2026, 5, 20))
        kwargs = api.diary.call_args.args[0]
        assert (kwargs.since, kwargs.until) == (date(2026, 5, 20), date(2026, 5, 20))

    def test_end_before_start_moves_the_start(self):
        view, api, page = build([[], [], []])
        self._pick(view, page, 0, date(2026, 5, 20))
        self._pick(view, page, 1, date(2026, 5, 10))
        kwargs = api.diary.call_args.args[0]
        assert (kwargs.since, kwargs.until) == (date(2026, 5, 10), date(2026, 5, 10))

    def test_clear_dates_resets_both_and_refetches(self, memory_prefs):
        memory_prefs.update({"renar.diary.filter_from.7": "2026-05-01", "renar.diary.filter_to.7": "2026-05-31"})
        view, api, _page = build([[], []])
        from_button, to_button, clear_button = date_controls(view)
        clear_button.on_click(None)
        kwargs = api.diary.call_args.args[0]
        assert (kwargs.since, kwargs.until) == (None, None)
        assert memory_prefs["renar.diary.filter_from.7"] == ""
        assert (from_button.content.value, clear_button.visible) == ("From", False)

    def test_prefs_failure_is_logged_and_shows_everything(self, monkeypatch, caplog):
        class _Broken:
            async def get(self, key):
                raise RuntimeError("no prefs")

            async def set(self, key, value):
                raise RuntimeError("no prefs")

        monkeypatch.setattr(diary_module.ft, "SharedPreferences", _Broken)
        api = MagicMock(spec=ApiClient)
        api.user_id = None
        with caplog.at_level("WARNING"):
            assert asyncio.run(load_diary_filters(api)) == (None, None, None)
            asyncio.run(save_diary_filters(api, "film", None, None))
        assert "could not read saved diary filters" in caplog.text
        assert "could not save diary filters" in caplog.text


class TestPagingAndErrors:
    def test_short_first_page_never_asks_for_more(self):
        view, api, _page = build([[make_entry()]])
        column = view.controls[2]
        if column.on_scroll is not None:
            column.on_scroll(SimpleNamespace(pixels=10**6, max_scroll_extent=10**6, viewport_dimension=800))
        assert api.diary.call_count == 1

    def test_full_first_page_loads_the_next_on_demand(self):
        """A full page means there may be more: the list keeps fetching as
        it fills, and stops at the first short page."""
        first = [make_entry(episode=n, watched_at="2026-05-10T12:00:00+00:00") for n in range(PAGE_SIZE)]
        second = [make_entry(episode=99, watched_at="2026-05-09T12:00:00+00:00")]
        view, api, _page = build([first, second, []])
        column = view.controls[2]
        for _ in range(6):  # scroll to the end repeatedly
            if column.on_scroll is None:
                break
            column.on_scroll(SimpleNamespace(pixels=10**6, max_scroll_extent=10**6, viewport_dimension=800))
        pages_asked = [c.args[0].page for c in api.diary.call_args_list]
        assert pages_asked[:2] == [1, 2]
        assert any("1×99 · Lies" in texts(r) for r in rows(view))

    def test_api_error_shows_its_message(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 7
        api.me.return_value = {"is_premium": False}
        api.diary.side_effect = ApiError(500, "The server is busy, please try again")
        view = diary_view(fake_page(), api)
        assert texts(rows(view)[0]) == ["The server is busy, please try again"]

    def test_unreachable_server_shows_generic_message(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 7
        api.me.return_value = {"is_premium": False}
        api.diary.side_effect = httpx.ConnectError("down")
        view = diary_view(fake_page(), api)
        assert texts(rows(view)[0]) == ["Cannot reach server"]

    def test_expired_session_goes_to_login(self):
        api = MagicMock(spec=ApiClient)
        api.user_id = 7
        api.me.return_value = {"is_premium": False}
        api.diary.side_effect = ApiError(401, "expired")
        page = fake_page()
        with patch("views.stats.diary_view.handle_401", return_value=True) as handled:
            diary_view(page, api)
        handled.assert_called_once()


class TestPlaces:
    """Item 53: a row shows where it was watched, the service's name as tooltip."""

    @staticmethod
    def _tooltips(control) -> list:
        found = [getattr(control, "tooltip", None)] if isinstance(control, ft.Container) else []
        for child in getattr(control, "controls", None) or []:
            found += TestPlaces._tooltips(child)
        content = getattr(control, "content", None)
        if isinstance(content, ft.Control):
            found += TestPlaces._tooltips(content)
        return [t for t in found if t]

    def _build(self, entries, providers):
        api = MagicMock(spec=ApiClient)
        api.user_id = 7
        api.poster_src.return_value = None
        api.me.return_value = {"is_premium": False}
        api.diary.side_effect = [entries]
        if isinstance(providers, Exception):
            api.streaming_providers.side_effect = providers
        else:
            api.streaming_providers.return_value = StreamingPlatforms(providers)
        return diary_view(fake_page(), api), api

    def test_a_service_shows_with_its_name(self):
        view, _api = self._build(
            [make_entry(screen=None, provider_id=8)], [{"id": 8, "name": "Netflix", "logo_url": None}]
        )
        assert "Netflix" in self._tooltips(rows(view)[0])

    def test_a_place_shows_its_name(self):
        view, _api = self._build([make_film(screen="cinema", provider_id=None)], [])
        assert "Cinema" in self._tooltips(rows(view)[0])

    def test_no_mark_when_not_said(self):
        view, _api = self._build([make_entry(screen=None, provider_id=None)], [])
        assert not {"Cinema", "Streaming", "Netflix"} & set(self._tooltips(rows(view)[0]))

    def test_without_the_services_a_streaming_row_still_shows_a_mark(self, caplog):
        with caplog.at_level("WARNING"):
            view, _api = self._build([make_entry(screen=None, provider_id=8)], httpx.ConnectError("down"))
        assert "Streaming" in self._tooltips(rows(view)[0])
        assert "could not load the streaming services" in caplog.text


def make_book(**overrides) -> dict:
    """A finished book in the diary (TODO 64): its own type, the book icon and no season."""
    return make_entry(
        **{
            "type": "book",
            "item_id": 9,
            "title_id": 3,
            "media_type": "book",
            "title": "Minotaur",
            "season": None,
            "episode": None,
            "episode_name": None,
        }
        | overrides
    )


class TestBooksInTheDiary:
    def test_a_book_opens_its_book_page_with_a_way_back(self):
        view, _api, page = build([[make_book()]])
        TestOpening()._row_container(rows(view)[0]).on_click(None)
        assert page.navigated == ["/title"]
        assert page._session["title_ctx"] == {"item_id": 9, "back": "/stats/diary", "media_type": "book"}

    def test_a_book_row_is_labelled_book(self):
        view, _api, _page = build([[make_book()]])
        assert "Book" in texts(rows(view)[0])


class TestRefreshDropsTheOldFill:
    def test_a_refresh_cancels_the_fill_of_the_list_it_replaces(self):
        with patch.object(diary_module, "cancel_fill") as cancel:
            view, _api, _page = build([[make_entry()]])
        assert any(call.args[0] is view.controls[2] for call in cancel.call_args_list)
