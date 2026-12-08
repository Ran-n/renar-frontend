#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29
Revised: 2026/12/08 21:31:51.437692

Tests for share.py: the Flet-facing half of the Share feature.
Network/PIL work is delegated to the share_*.py modules (tested separately);
here we verify that the right share_*.build_* function is called,
that _do_share dispatches to the platform correctly, and that every
error path notifies the user rather than silently failing.

Strategy: mock page.run_thread to invoke work() synchronously,
and page.run_task to run the async go() coroutine with asyncio.run(),
so all branches execute in-process without a real Flet event loop.
"""

import asyncio
import dataclasses
from unittest.mock import AsyncMock, MagicMock, patch

import share
import share_comment_layout
import share_title_cards


def _make_page():
    """Synchronous test double for ft.Page that runs threads and tasks inline."""
    page = MagicMock()
    page.run_thread.side_effect = lambda fn: fn()
    page.run_task.side_effect = lambda fn: asyncio.run(fn())
    return page


def _tr(page):
    return lambda x: x


def _fake_notify():
    return MagicMock()


def _fake_path(tmp_path, name="card.png"):
    p = tmp_path / name
    p.write_bytes(b"fake-image-bytes")
    return p


# ---------------------------------------------------------------------------
# _do_share
# ---------------------------------------------------------------------------


class TestDoShare:
    def test_native_share_succeeds_does_not_fallback(self, tmp_path):
        page = _make_page()
        path = _fake_path(tmp_path)
        notify = _fake_notify()

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share._do_share(page, path, "My Title")

        mock_share_inst.share_files.assert_awaited_once()
        notify.assert_not_called()

    def test_share_fails_falls_back_to_clipboard(self, tmp_path):
        page = _make_page()
        path = _fake_path(tmp_path)
        notify = _fake_notify()

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(side_effect=Exception("unsupported"))
        mock_clip_inst = MagicMock()
        mock_clip_inst.set_image = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.ft, "Share", return_value=mock_share_inst),
            patch.object(share.ft, "Clipboard", return_value=mock_clip_inst),
        ):
            share._do_share(page, path, "My Title")

        mock_clip_inst.set_image.assert_awaited_once()
        notify.assert_called_once()
        msg = notify.call_args[0][0]
        assert "clipboard" in msg.lower()

    def test_both_share_and_clipboard_fail_notifies_error(self, tmp_path):
        page = _make_page()
        path = _fake_path(tmp_path)
        notify = _fake_notify()

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(side_effect=Exception("no share"))
        mock_clip_inst = MagicMock()
        mock_clip_inst.set_image = AsyncMock(side_effect=Exception("no clipboard"))

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.ft, "Share", return_value=mock_share_inst),
            patch.object(share.ft, "Clipboard", return_value=mock_clip_inst),
        ):
            share._do_share(page, path, "My Title")

        notify.assert_called_once()
        kwargs = notify.call_args[1]
        assert kwargs.get("error") is True


# ---------------------------------------------------------------------------
# share_title_card
# ---------------------------------------------------------------------------


class TestShareTitleCard:
    def test_success_calls_build_and_do_share(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        notify = _fake_notify()
        fake_path = _fake_path(tmp_path)

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.share_title_cards, "build_title_card", return_value=fake_path) as mock_build,
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share.share_title_card(
                page,
                api,
                share_title_cards.TitleCard(
                    title="Blade Runner 2049",
                    poster_url=None,
                    backdrop_url=None,
                    year=2017,
                    rating=82,
                    rating_source="renar",
                    kind="Film",
                ),
            )

        mock_build.assert_called_once()
        call_kwargs = dataclasses.asdict(mock_build.call_args.args[1])
        assert call_kwargs["title"] == "Blade Runner 2049"
        assert call_kwargs["kind"] == "Film"
        notify.assert_not_called()

    def test_build_failure_notifies_error(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        notify = _fake_notify()

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.share_title_cards, "build_title_card", side_effect=RuntimeError("oom")),
            patch.object(share, "log_api_failure"),
        ):
            share.share_title_card(
                page,
                api,
                share_title_cards.TitleCard(
                    title="Bad Film",
                    poster_url=None,
                ),
            )

        notify.assert_called_once()
        args = notify.call_args[0]
        # a plain sentence: the exception's type goes to the log, never to the screen
        assert args[0] == "Could not create share image"
        kwargs = notify.call_args[1]
        assert kwargs.get("error") is True

    def test_all_kwargs_forwarded_to_build(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        fake_path = _fake_path(tmp_path)

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=_fake_notify()),
            patch.object(share.share_title_cards, "build_title_card", return_value=fake_path) as mock_build,
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share.share_title_card(
                page,
                api,
                share_title_cards.TitleCard(
                    title="Pilot",
                    poster_url="http://x.com/p.jpg",
                    backdrop_url="http://x.com/b.jpg",
                    year=2020,
                    air_date="2020-09-01",
                    rating=90,
                    rating_source="renar",
                    kind="Episode",
                    show_name="My Show",
                    show_status=("Airing", False),
                    episode_label="1×01",
                    extra_meta=["Aired"],
                    show_ended=None,
                    episode_status_kind="aired",
                ),
            )

        kw = dataclasses.asdict(mock_build.call_args.args[1])
        assert kw["poster_url"] == "http://x.com/p.jpg"
        assert kw["episode_label"] == "1×01"
        assert kw["show_name"] == "My Show"
        assert kw["episode_status_kind"] == "aired"


# ---------------------------------------------------------------------------
# share_season_card
# ---------------------------------------------------------------------------


class TestShareSeasonCard:
    def test_success_calls_build_and_do_share(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        notify = _fake_notify()
        fake_path = _fake_path(tmp_path)

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.share_title_cards, "build_season_card", return_value=fake_path) as mock_build,
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share.share_season_card(
                page,
                api,
                share_title_cards.SeasonCard(
                    season_label="Season",
                    show_title="Breaking Bad",
                    season_title="Season 3",
                    meta="13 episodes",
                ),
            )

        mock_build.assert_called_once()
        kw = dataclasses.asdict(mock_build.call_args.args[1])
        assert kw["season_title"] == "Season 3"
        notify.assert_not_called()

    def test_build_failure_notifies_error(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        notify = _fake_notify()

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.share_title_cards, "build_season_card", side_effect=OSError("disk full")),
            patch.object(share, "log_api_failure"),
        ):
            share.share_season_card(
                page,
                api,
                share_title_cards.SeasonCard(
                    season_label="Season",
                    show_title="Some Show",
                    season_title="Season 1",
                ),
            )

        notify.assert_called_once()
        assert notify.call_args[1].get("error") is True

    def test_all_kwargs_forwarded(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        fake_path = _fake_path(tmp_path)

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=_fake_notify()),
            patch.object(share.share_title_cards, "build_season_card", return_value=fake_path) as mock_build,
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share.share_season_card(
                page,
                api,
                share_title_cards.SeasonCard(
                    season_label="Temporada",
                    show_title="Mi Serie",
                    season_title="Temporada 2",
                    meta="10 episodios",
                    backdrop_url="http://x.com/bd.jpg",
                    poster_url="http://x.com/p.jpg",
                    extra_meta=["2024–2025"],
                    season_status_kind="aired",
                    rating=88,
                    show_status=("Ended", True),
                ),
            )

        kw = dataclasses.asdict(mock_build.call_args.args[1])
        assert kw["season_status_kind"] == "aired"
        assert kw["show_status"] == ("Ended", True)
        assert kw["poster_url"] == "http://x.com/p.jpg"


# ---------------------------------------------------------------------------
# share_comment_card
# ---------------------------------------------------------------------------


class TestShareCommentCard:
    def test_success_calls_build_and_do_share(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        notify = _fake_notify()
        fake_path = _fake_path(tmp_path)

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.share_comment, "build_comment_card", return_value=fake_path) as mock_build,
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share.share_comment_card(
                page,
                api,
                share_comment_layout.CommentCard(
                    title="Blade Runner 2049",
                    poster_url=None,
                    comment_text="Stunning film.",
                    author_name="alice",
                ),
            )

        mock_build.assert_called_once()
        card = mock_build.call_args.args[1]
        assert card.comment_text == "Stunning film."
        assert card.author_name == "alice"
        notify.assert_not_called()

    def test_build_failure_notifies_error(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        notify = _fake_notify()

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.share_comment, "build_comment_card", side_effect=ValueError("bad data")),
            patch.object(share, "log_api_failure"),
        ):
            share.share_comment_card(
                page,
                api,
                share_comment_layout.CommentCard(
                    title="Film",
                    poster_url=None,
                    comment_text="Text",
                    author_name="bob",
                ),
            )

        notify.assert_called_once()
        args = notify.call_args[0]
        assert args[0] == "Could not create share image"
        assert notify.call_args[1].get("error") is True

    def test_all_kwargs_forwarded(self, tmp_path):
        page = _make_page()
        api = MagicMock()
        fake_path = _fake_path(tmp_path)

        mock_share_inst = MagicMock()
        mock_share_inst.share_files = AsyncMock(return_value=None)

        with (
            patch.object(share, "tr", side_effect=_tr),
            patch.object(share, "make_notifier", return_value=_fake_notify()),
            patch.object(share.share_comment, "build_comment_card", return_value=fake_path) as mock_build,
            patch.object(share.ft, "Share", return_value=mock_share_inst),
        ):
            share.share_comment_card(
                page,
                api,
                share_comment_layout.CommentCard(
                    title="Episode Name",
                    poster_url="http://x.com/p.jpg",
                    comment_text="Great episode.",
                    author_name="carol",
                    author_avatar="http://x.com/av.jpg",
                    author_ring_color="#ff8019",
                    author_name_color="#88c070",
                    author_badge="premium",
                    author_seen=True,
                    author_rating=92,
                    created_at="Aug 28, 2026",
                    likes=100,
                    dislikes=2,
                    kind="Episode",
                    show_title="My Show",
                    episode_label="3×05",
                ),
            )

        card = mock_build.call_args.args[1]
        assert card.author_badge == "premium"
        assert card.author_rating == 92
        assert card.episode_label == "3×05"
        assert card.show_title == "My Show"
        assert card.likes == 100


class TestClipboardCopy:
    """The clipboard fallback reads the card off the UI loop, and reports a card it can't read."""

    def test_the_card_is_read_in_a_worker_thread(self, tmp_path):
        card = tmp_path / "card.png"
        card.write_bytes(b"PNGDATA")
        page, notify = _make_page(), _fake_notify()
        mock_share_inst = MagicMock(share_files=AsyncMock(side_effect=Exception("unsupported")))
        mock_clip_inst = MagicMock(set_image=AsyncMock(return_value=None))

        with (
            patch.object(share, "tr", side_effect=lambda page: lambda text: text),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.ft, "Share", return_value=mock_share_inst),
            patch.object(share.ft, "Clipboard", return_value=mock_clip_inst),
            patch.object(share.asyncio, "to_thread", wraps=asyncio.to_thread) as to_thread,
        ):
            share._do_share(page, card, "My Title")

        to_thread.assert_called_once_with(card.read_bytes)
        mock_clip_inst.set_image.assert_awaited_once_with(b"PNGDATA")

    def test_an_unreadable_card_is_reported_as_unsupported(self, tmp_path):
        page, notify = _make_page(), _fake_notify()
        mock_share_inst = MagicMock(share_files=AsyncMock(side_effect=Exception("unsupported")))
        mock_clip_inst = MagicMock(set_image=AsyncMock(return_value=None))

        with (
            patch.object(share, "tr", side_effect=lambda page: lambda text: text),
            patch.object(share, "make_notifier", return_value=notify),
            patch.object(share.ft, "Share", return_value=mock_share_inst),
            patch.object(share.ft, "Clipboard", return_value=mock_clip_inst),
        ):
            share._do_share(page, tmp_path / "missing.png", "My Title")

        mock_clip_inst.set_image.assert_not_awaited()
        assert notify.call_args.kwargs.get("error") is True
