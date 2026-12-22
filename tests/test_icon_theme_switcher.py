#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/24 10:11:55.626512
Revised: 2026/12/22 11:34:19.441095

The launcher icons of flutter_packages/icon_theme_switcher: swapping them
must never close the app, nor keep it out of the recent apps.
"""

import re
from pathlib import Path
from xml.etree import ElementTree

_ANDROID = Path(__file__).resolve().parents[1] / "flutter_packages" / "icon_theme_switcher" / "android" / "src" / "main"
_KOTLIN = _ANDROID / "kotlin" / "com" / "breren" / "icon_theme_switcher"
_NS = "{http://schemas.android.com/apk/res/android}"
_PACKAGE = "com.breren.icon_theme_switcher."


def _application() -> ElementTree.Element:
    application = ElementTree.parse(_ANDROID / "AndroidManifest.xml").getroot().find("application")
    assert application is not None
    return application


def _aliases() -> dict[str, ElementTree.Element]:
    return {alias.get(f"{_NS}name", ""): alias for alias in _application().iter("activity-alias")}


def _swapped() -> set[str]:
    plugin = (_KOTLIN / "IconThemeSwitcherPlugin.kt").read_text(encoding="utf-8")
    return set(re.findall(r'ComponentName\(pkg, "([^"]+)"\)', plugin))


def test_the_icons_shown_by_a_launcher_are_exactly_the_swapped_aliases():
    icons = {name for name, alias in _aliases().items() if alias.find("intent-filter") is not None}
    assert icons == _swapped() == {f"{_PACKAGE}IconAliasLight", f"{_PACKAGE}IconAliasDark"}


def test_no_icon_opens_the_app_itself():
    """Android finishes what was opened through an alias being disabled."""
    for name in _swapped():
        assert _aliases()[name].get(f"{_NS}targetActivity") == f"{_PACKAGE}IconLaunchActivity"


def test_the_app_is_opened_through_an_entry_nothing_disables():
    launch = (_KOTLIN / "IconLaunchActivity.kt").read_text(encoding="utf-8")
    entry = re.search(r'setClassName\(packageName, "([^"]+)"\)', launch)
    assert entry is not None
    alias = _aliases()[entry.group(1)]
    assert entry.group(1) not in _swapped()
    assert alias.get(f"{_NS}targetActivity") == "${applicationId}.MainActivity"
    assert alias.get(f"{_NS}enabled") is None


def test_the_launch_step_is_never_seen():
    activity = next(
        a for a in _application().iter("activity") if a.get(f"{_NS}name") == f"{_PACKAGE}IconLaunchActivity"
    )
    assert activity.get(f"{_NS}theme") == "@android:style/Theme.NoDisplay"
    assert activity.get(f"{_NS}excludeFromRecents") == "true"
    assert activity.get(f"{_NS}exported") == "false"


def test_the_app_is_not_opened_with_the_launch_steps_mark_to_stay_out_of_the_recent_apps():
    """Android puts the mark on the launch step's own intent, which the app is opened with a copy of."""
    launch = (_KOTLIN / "IconLaunchActivity.kt").read_text(encoding="utf-8")
    assert "val flags = intent.flags and Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS.inv()" in launch
    assert ".setFlags(flags or Intent.FLAG_ACTIVITY_NEW_TASK)" in launch
    assert "addFlags" not in launch  # would keep the mark


def test_only_the_launch_step_stays_out_of_the_recent_apps():
    hidden = [e.get(f"{_NS}name") for e in _application() if e.get(f"{_NS}excludeFromRecents") == "true"]
    assert hidden == [f"{_PACKAGE}IconLaunchActivity"]


_PLUGIN = (_KOTLIN / "IconThemeSwitcherPlugin.kt").read_text(encoding="utf-8")


def test_a_theme_switch_is_read_from_the_new_configuration():
    """In the background the activity's resources still hold the old mode (seen on a real phone)."""
    assert "syncIcon(activity, newConfig.uiMode)" in _PLUGIN


def test_every_resume_checks_the_icon_again():
    assert "registerActivityLifecycleCallbacks" in _PLUGIN
    assert "override fun onActivityResumed" in _PLUGIN
    assert "unregisterActivityLifecycleCallbacks" in _PLUGIN
