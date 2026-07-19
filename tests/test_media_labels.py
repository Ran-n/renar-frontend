#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/12 03:02:58.101951
Revised: 2026/07/18 19:41:56.204670

media_labels: status labels, per-type feed verbs and show production status.
"""

from i18n.translations import TRANSLATIONS
from media_labels import (
    SHOW_ENDED_STATUSES,
    STATUS_VALUES,
    show_status_label,
    status_label,
    status_options,
    status_verb,
)


def test_status_label_known_values():
    assert status_label("film", "want_to_watch") == "Planned"
    assert status_label("tv_show", "completed") == "Finished"


def test_status_label_unknown_value_falls_through():
    assert status_label("film", "mystery_status") == "mystery_status"


def test_status_options_cover_all_statuses():
    values = [v for v, _label in status_options("film")]
    assert values == STATUS_VALUES


def test_status_options_can_exclude_dropped():
    values = [v for v, _label in status_options("film", include_dropped=False)]
    assert "dropped" not in values
    assert values == [v for v in STATUS_VALUES if v != "dropped"]


def test_status_verb_reads_per_type():
    assert status_verb({"media_type": "film", "status": "watching"}) == "is watching"
    assert status_verb({"media_type": "tv_show", "status": "watching"}) == "is watching"
    assert status_verb({"media_type": "tv_show", "status": "paused"}) == "paused"


def test_status_verb_unknown_status_falls_through():
    assert status_verb({"media_type": "film", "status": "later"}) == "later"


def test_show_status_label():
    assert show_status_label(None) is None
    assert show_status_label("Returning Series") == "Airing"
    assert show_status_label("Some New TMDB State") == "Some New TMDB State"
    for ended in SHOW_ENDED_STATUSES:
        assert show_status_label(ended) == ended


def test_labels_and_verbs_are_translated_everywhere():
    """The dynamic strings (labels/verbs resolved at runtime, invisible to the
    AST scan in test_translations) must still exist in every locale table."""
    dynamic = {status_label(None, v) for v in STATUS_VALUES}
    dynamic |= {status_verb({"media_type": t, "status": v}) for v in STATUS_VALUES for t in ("film", "tv_show")}
    dynamic |= {"Airing", "Ended", "Canceled", "In production"}
    for lang, table in TRANSLATIONS.items():
        missing = dynamic - set(table)
        assert not missing, f"[{lang}] missing keys: {sorted(missing)}"
