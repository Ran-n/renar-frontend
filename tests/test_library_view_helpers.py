#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/18 18:06:30.344052
Revised: 2026/11/30 01:17:53.153453

Tests for the pure helpers in views/library/library_view.py: per-account
shared-preferences key scoping, original-vs-display title selection, and
the current-position season/episode label.
"""

from types import SimpleNamespace

from i18n import TitleNames
from views.library.library_view import _FAV_KEY, _STATUS_KEY, _TYPE_KEY, _filter_keys, season_episode_label, shown_title


class TestFilterKeys:
    def test_no_user_id_uses_the_bare_unsuffixed_keys(self):
        assert _filter_keys(None) == (_TYPE_KEY, _STATUS_KEY, _FAV_KEY)

    def test_user_id_scopes_every_key(self):
        type_key, status_key, fav_key = _filter_keys(42)
        assert type_key.endswith(".42")
        assert status_key.endswith(".42")
        assert fav_key.endswith(".42")

    def test_different_users_get_different_keys(self):
        assert _filter_keys(1) != _filter_keys(2)

    def test_keys_stay_distinct_from_each_other(self):
        type_key, status_key, fav_key = _filter_keys(7)
        assert len({type_key, status_key, fav_key}) == 3


class TestShownTitle:
    def test_defaults_to_display_title(self):
        page = SimpleNamespace()
        item = {"title": "Raw", "display_title": "Display", "original_title": "Original"}
        assert shown_title(page, item) == "Display"

    def test_falls_back_to_title_when_no_display_title(self):
        page = SimpleNamespace()
        item = {"title": "Raw"}
        assert shown_title(page, item) == "Raw"

    def test_original_titles_setting_prefers_original_when_present(self):
        page = SimpleNamespace(_renar_title_names=TitleNames.ORIGINAL)
        item = {"title": "Raw", "display_title": "Display", "original_title": "Original"}
        assert shown_title(page, item) == "Original"

    def test_original_titles_setting_falls_back_when_original_missing(self):
        page = SimpleNamespace(_renar_title_names=TitleNames.ORIGINAL)
        item = {"title": "Raw", "display_title": "Display"}
        assert shown_title(page, item) == "Display"


class TestSeasonEpisodeLabel:
    def test_missing_season_returns_none(self):
        assert season_episode_label({"current_episode": 5}, "literal", page=None) is None

    def test_missing_episode_returns_none(self):
        assert season_episode_label({"current_season": 2}, "literal", page=None) is None

    def test_present_season_and_episode_formats_the_label(self):
        item = {"current_season": 3, "current_episode": 9}
        assert season_episode_label(item, "literal", page=None) == "S03E09"
