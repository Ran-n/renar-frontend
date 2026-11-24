#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/24 08:38:24.603740
Revised: 2026/11/24 09:15:50.548817

A page that stops answering must fail its test, not hang the whole run.
"""

import subprocess
import time

import pytest
from playwright.sync_api import Error

pytestmark = [pytest.mark.ui, pytest.mark.regression]


def _running(pid: int) -> bool:
    listing = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=True)
    return "chrome" in listing.stdout


def test_a_page_in_an_endless_loop_is_ended_and_the_next_test_gets_a_browser(browser):
    page = browser.new_context().new_page()
    page.evaluate("setTimeout(() => { while (true) {} }, 100)")
    page.wait_for_timeout(500)

    pids = [process["id"] for process in browser.processes()]
    assert all(_running(pid) for pid in pids)

    started = time.monotonic()
    with browser.deadline(3) as ended, pytest.raises(Error):
        page.mouse.move(10, 10)
    assert ended.is_set()
    assert time.monotonic() - started < 30
    # the looping page too, which outlives a browser ended on its own
    give_up = time.monotonic() + 10
    while any(_running(pid) for pid in pids) and time.monotonic() < give_up:
        time.sleep(0.2)
    assert not [pid for pid in pids if _running(pid)]

    context = browser.new_context()
    page = context.new_page()
    assert page.evaluate("1 + 1") == 2
    context.close()


def test_a_block_within_its_deadline_keeps_its_browser(browser):
    context = browser.new_context()
    with browser.deadline(30) as ended:
        assert context.new_page().evaluate("1 + 1") == 2
    assert not ended.is_set()
    assert context.new_page().evaluate("1 + 1") == 2
    context.close()
