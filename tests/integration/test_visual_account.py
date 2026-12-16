#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/11 16:55:42.393820
Revised: 2026/12/11 16:55:42.393820

Visual baselines of the account and settings screens reached from Profile: Import, Export your data, Edit profile,
Legal, Licence and the Themes builder, each in dark and light (import_{look}, export_data_{look}, edit_profile_{look},
legal_{look}, license_{look}, custom_theme_builder_{look}). Premium accounts on the fake catalog, signed in; the
Themes builder is a premium screen, so every account here is premium.
"""

import pytest

from .visual_support import Screen, Site, shot_screen

pytestmark = [pytest.mark.ui, pytest.mark.visual]

LOOKS = ["dark", "light"]

IMPORT = Screen("/import", "import")
EXPORT = Screen("/export-data", "export_data")
EDIT_PROFILE = Screen("/edit-profile", "edit_profile")
LEGAL = Screen("/legal", "legal")
LICENSE = Screen("/license", "license")
THEME_BUILDER = Screen("/custom-theme-builder", "custom_theme_builder")


@pytest.fixture(params=LOOKS)
def site(request, live_web_fake_catalog, live_backend_fake_catalog, fake_catalog_client) -> Site:
    return Site(live_web_fake_catalog, live_backend_fake_catalog, fake_catalog_client, request.param)


def test_import_matches_baseline(page, site: Site):
    """Import with no file picked: the source choices and the file button."""
    shot_screen(page, site, IMPORT)


def test_export_data_matches_baseline(page, site: Site):
    """Export your data before any export is requested."""
    shot_screen(page, site, EXPORT)


def test_edit_profile_matches_baseline(page, site: Site):
    """Edit profile: the test account's username and e-mail, and the photo."""
    shot_screen(page, site, EDIT_PROFILE)


def test_legal_matches_baseline(page, site: Site):
    """Legal: the content-data notices (TMDB, TheTVDB) and the policy links."""
    shot_screen(page, site, LEGAL)


def test_license_matches_baseline(page, site: Site):
    """The licence text at its top."""
    shot_screen(page, site, LICENSE)


def test_theme_builder_matches_baseline(page, site: Site):
    """The new custom theme screen, before any colour is picked."""
    shot_screen(page, site, THEME_BUILDER)
