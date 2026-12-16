#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:50.024339
Revised: 2026/12/10 12:41:07.615415

Rendered Windows tests for the notice after a failed replacement: the app starts with the marker a helper left
(`last-install.json`, update/last_install.py), so the banner says the update was not installed, and Settings › Updates
shows the same app with no update in progress. Light and dark, against reviewed baselines.

The notice is read once at start, so this module starts its own app process (test_update_screens.py has another).
"""

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]  # the driver, and tests_support_* shared with the unit tests

from baselines import compare_to_baseline  # noqa: E402 - needs the path above
from driver import RenderedApp  # noqa: E402 - the driver, once the path is set

NOT_INSTALLED_VERSION = "9.9.9"  # the release whose replacement the helper could not finish
SCHEMES = (("light", "light"), ("dark", "gruvbox"))  # (name in the baseline, the app's theme key)


@pytest.fixture(scope="module")
def failed_install_app(tmp_path_factory):
    """One app process, started with the marker in place, on a Windows desktop; quit when the module ends."""
    if sys.platform != "win32":
        pytest.skip("the rendered desktop tests drive a Windows window")
    app = RenderedApp(
        tmp_path_factory.mktemp("renar-rendered-notice"), "windows-x64", last_install=NOT_INSTALLED_VERSION
    )
    try:
        app.start()
        app.send("open_profile")
        yield app
    finally:
        app.close()


@pytest.mark.desktop
@pytest.mark.parametrize("view", ["banner", "settings"])
def test_not_installed_notice_matches_baseline(failed_install_app, view):
    banner = view == "banner"
    for scheme, theme in SCHEMES:
        failed_install_app.send("theme", name=theme)  # a theme switch rebuilds the Profile at its top
        failed_install_app.send("scroll_top" if banner else "reveal")
        compare_to_baseline(f"not_installed_{view}_{scheme}", failed_install_app.frame(banner=banner))
