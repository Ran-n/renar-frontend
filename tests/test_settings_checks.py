#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/29 22:29:47.984299
Revised: 2026/11/30 01:17:55.727255

The account-settings check: when a check may run, and when a refresh calls for reloading
the screen.
"""

import main


def test_a_forced_check_runs_at_once():
    assert main._settings_check_due(main.CheckTrigger.FORCED, 1.0, {"last": 0.5}) is True


def test_an_unforced_check_waits_out_the_minimum_interval():
    state = {"last": 100.0}
    assert main._settings_check_due(main.CheckTrigger.SCHEDULED, 110.0, state) is False
    assert main._settings_check_due(main.CheckTrigger.SCHEDULED, 115.0, state) is True


def test_the_first_check_has_nothing_to_compare_with_and_does_not_reload():
    state = {"seen": None}
    assert main._settings_changed(state, ("en", "dark"), main.ReminderChange.UNCHANGED) is False
    assert state["seen"] == ("en", "dark")


def test_a_rendering_setting_that_changed_reloads_the_screen():
    state = {"seen": ("en", "dark")}
    assert main._settings_changed(state, ("pt", "dark"), main.ReminderChange.UNCHANGED) is True
    assert state["seen"] == ("pt", "dark")


def test_an_unchanged_snapshot_without_a_reminder_change_does_not_reload():
    state = {"seen": ("en", "dark")}
    assert main._settings_changed(state, ("en", "dark"), main.ReminderChange.UNCHANGED) is False


def test_a_reminder_change_on_a_screen_that_shows_it_reloads_even_when_nothing_else_changed():
    state = {"seen": ("en", "dark")}
    assert main._settings_changed(state, ("en", "dark"), main.ReminderChange.CHANGED) is True
