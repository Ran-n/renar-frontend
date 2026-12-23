#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/23 16:19:57.752131
Revised: 2026/12/23 18:53:46.408460

When the card of an earned badge opens: once per badge and session, on a screen
that takes it, and again on the next start only when marking it seen failed.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

from badge_queue import CARD_ROUTE, BadgeQueue


def _queue(*unseen: int, route: str = "/library"):
    page = SimpleNamespace(route=route, run_thread=lambda work, *args: work(*args))
    api = MagicMock()
    api.unseen_badges.return_value = [{"id": n} for n in unseen]
    opened = MagicMock()
    return BadgeQueue(page, api, open_card=opened, may_show=lambda r: r != "/welcome"), api, opened


def test_the_first_signed_in_screen_asks_once_and_opens_the_card():
    queue, api, opened = _queue(1, 2)
    queue.on_screen("/library")
    queue.on_screen("/stats")
    assert api.unseen_badges.call_count == 1
    opened.assert_called_once_with()
    assert queue.current == {"id": 1}


def test_the_card_waits_for_a_screen_that_takes_it():
    queue, _api, opened = _queue(1, route="/welcome")
    queue.on_screen("/welcome")
    opened.assert_not_called()
    queue.on_screen("/home")
    opened.assert_called_once_with()


def test_nothing_to_show_opens_nothing():
    queue, _api, opened = _queue()
    queue.on_screen("/library")
    opened.assert_not_called()
    queue.finish()
    assert queue.current is None


def test_a_badge_earned_while_a_card_is_open_joins_the_queue():
    queue, api, opened = _queue(1)
    queue.on_screen("/library")
    queue._page.route = CARD_ROUTE
    queue.on_screen(CARD_ROUTE)
    api.unseen_badges.return_value = [{"id": 1}, {"id": 2}]
    queue.check()
    queue.finish()
    assert queue.current == {"id": 2}
    opened.assert_called_once_with()


def test_the_last_card_closed_opens_no_empty_one():
    """Regression: a badge that came while a card was open left a blank card behind the last one."""
    queue, api, opened = _queue(1)
    queue.on_screen("/library")
    queue.on_screen(CARD_ROUTE)
    api.unseen_badges.return_value = [{"id": 1}, {"id": 2}]
    queue.check()
    queue.finish()
    queue.finish()
    queue.leave()
    queue.on_screen("/library")
    opened.assert_called_once_with()


def test_a_card_left_with_back_is_seen_and_the_next_one_opens():
    queue, api, opened = _queue(1, 2)
    queue.on_screen("/library")
    queue.on_screen(CARD_ROUTE)
    queue.on_screen("/library")
    api.mark_badges_seen.assert_called_once_with([1])
    assert (queue.current, opened.call_count) == ({"id": 2}, 2)
    queue.on_screen(CARD_ROUTE)
    queue.on_screen("/library")
    assert (queue.current, opened.call_count) == (None, 2)


def test_a_closed_card_left_with_back_before_the_screen_changed_takes_nothing_more():
    queue, api, _opened = _queue(1)
    queue.on_screen("/library")
    queue.on_screen(CARD_ROUTE)
    queue.finish()
    queue.on_screen("/library")
    api.mark_badges_seen.assert_called_once_with([1])


def test_back_while_a_closed_card_is_being_marked_keeps_the_next_badge():
    queue, api, opened = _queue(1, 2)
    queue.on_screen("/library")
    queue.on_screen(CARD_ROUTE)
    api.mark_badges_seen.side_effect = lambda ids: queue.on_screen("/library")
    queue.finish()
    assert not queue.on_card
    api.mark_badges_seen.assert_called_once_with([1])
    assert (queue.current, opened.call_count) == ({"id": 2}, 2)


def test_a_closed_card_is_marked_seen_and_a_failed_mark_is_not_offered_again_now(caplog):
    queue, api, opened = _queue(7)
    queue.on_screen("/library")
    api.mark_badges_seen.side_effect = OSError("offline")
    queue.finish()
    api.mark_badges_seen.assert_called_once_with([7])
    assert "could not mark badge 7 seen" in caplog.text
    queue.check()
    opened.assert_called_once_with()

    queue.reset()  # the next start
    queue.on_screen("/library")
    assert opened.call_count == 2


def test_cards_left_behind_come_on_the_next_screen():
    queue, _api, opened = _queue(1, 2)
    queue.on_screen("/library")
    queue.finish()
    queue.leave()
    queue.on_screen("/badge")
    assert opened.call_count == 2


def test_a_server_that_does_not_answer_is_logged(caplog):
    queue, api, opened = _queue()
    api.unseen_badges.side_effect = OSError("offline")
    queue.on_screen("/library")
    opened.assert_not_called()
    assert "could not ask for new badges" in caplog.text
