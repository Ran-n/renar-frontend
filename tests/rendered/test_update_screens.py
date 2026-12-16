#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 12:40:50.505961
Revised: 2026/12/10 12:41:07.081865

Rendered Windows tests for the desktop updater's screens: Settings › Updates for each state, and the banner over a
screen with Update, with Update and restart, and with the restart waiting for the close, each in light and dark, plus
the Settings line for an older copy in the registry, against reviewed baselines.

The app runs once for the module. The states follow one another in the order of STAGES (an update can't go back to
"not checked"), so the tests run in file order; `Stages.reach` runs the missing steps when a test is reached. The
"not installed" notice needs a start that reads its marker, so it is in test_update_after_failed_install.py.

Run: `uv run pytest -m desktop tests/rendered`. Refresh the baselines (after looking at each PNG):
`UPDATE_SNAPSHOTS=1 uv run pytest -m desktop tests/rendered`.
"""

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]  # the driver, and tests_support_* shared with the unit tests

from baselines import compare_to_baseline  # noqa: E402 - needs the path above
from driver import RenderedApp  # noqa: E402 - the driver, once the path is set

NEWER_VERSION = "9.9.9"  # the release the fake forges offer: a version no real build has
DARK_THEME = "gruvbox"  # the app's default dark look
LIGHT_THEME = "light"  # the app's light look
SCHEMES = (("light", LIGHT_THEME), ("dark", DARK_THEME))
# (stage, the commands that bring the app into it from the stage before), in the order the states occur
STAGES = (
    ("not_checked", (("reveal", {}),)),
    ("failed", (("forge", {"down": True}), ("check", {}), ("reveal", {}))),
    ("up_to_date", (("forge", {"down": False, "offer": "running"}), ("check", {}), ("reveal", {}))),
    ("available", (("forge", {"offer": NEWER_VERSION}), ("check", {}), ("reveal", {}))),
    ("banner_available", (("scroll_top", {}),)),
    ("downloading", (("reveal", {}), ("download", {}))),
    ("ready", (("finish_download", {}), ("reveal", {}))),
    ("banner_ready", (("scroll_top", {}),)),
    ("restart_waiting", (("restart_later", {}), ("reveal", {}))),
    ("banner_restart_waiting", (("scroll_top", {}),)),
    ("old_copy", (("old_copy", {"on": True}), ("reload_profile", {}), ("reveal", {}))),
    ("build_from_source", (("build_from_source", {}), ("reveal", {}))),
)
STAGE_NAMES = [name for name, _ in STAGES]


class Stages:
    """Brings the one app process forward through STAGES; it never goes back."""

    def __init__(self, app):
        self.app = app
        self.reached = -1

    def reach(self, name: str) -> None:
        target = STAGE_NAMES.index(name)
        if target < self.reached:
            pytest.fail(f"stage {name!r} is behind the app's current stage; run the module from its start")
        while self.reached < target:
            self.reached += 1
            for command, fields in STAGES[self.reached][1]:
                self.app.send(command, **fields)


@pytest.fixture(scope="module")
def desktop_app(tmp_path_factory):
    """One app process for the module: started on a Windows desktop with throwaway data, quit when the module ends."""
    if sys.platform != "win32":
        pytest.skip("the rendered desktop tests drive a Windows window")
    app = RenderedApp(tmp_path_factory.mktemp("renar-rendered"), target="windows-x64")
    try:
        app.start()
        app.send("open_profile")
        yield app
    finally:
        app.close()


@pytest.fixture(scope="module")
def stages(desktop_app):
    return Stages(desktop_app)


@pytest.mark.desktop
@pytest.mark.parametrize("stage", STAGE_NAMES)
def test_update_screen_matches_baseline(desktop_app, stages, stage):
    stages.reach(stage)
    banner = stage.startswith("banner_")
    for scheme, theme in SCHEMES:
        desktop_app.send("theme", name=theme)  # a theme switch rebuilds the Profile at its top
        if not banner:
            desktop_app.send("reveal")
        compare_to_baseline(f"{stage}_{scheme}", desktop_app.frame(banner=banner))
