#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/27 06:31:23.591635
Revised: 2026/12/27 06:31:23.591635

The links to renar.app that open the app, and the file that lets Android do it.
"""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import links
import pytest

ANDROID = "{http://schemas.android.com/apk/res/android}"
ROOT = Path(links.__file__).resolve().parents[2]
DX = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:hasCode="true">
    </application>
</manifest>
"""


@pytest.fixture
def manifest(tmp_path: Path) -> Path:
    path = tmp_path / links.MANIFEST
    path.parent.mkdir(parents=True)
    path.write_text(DX, encoding="utf-8")
    return path


def test_only_the_pages_of_titles_open_the_app(manifest: Path, tmp_path: Path) -> None:
    links.add_links(tmp_path)
    links.add_links(tmp_path)  # dx doesn't always write its project again
    (activity,) = ET.parse(manifest).getroot().iter("activity")
    (opened,) = activity.iter("data")
    assert {name.removeprefix(ANDROID): value for name, value in opened.attrib.items()} == {
        "scheme": "https",
        "host": "renar.app",
        "pathPrefix": "/t/",
    }
    (asked,) = activity.iter("intent-filter")
    assert asked.get(f"{ANDROID}autoVerify") == "true"


def test_the_app_writes_the_addresses_it_opens() -> None:
    source = (ROOT / "crates" / "platform" / "links" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert 'const PAGES: &str = "renar.app/t/";' in source


def test_a_manifest_dx_changed_stops_the_build(manifest: Path, tmp_path: Path) -> None:
    manifest.write_text("<manifest />", encoding="utf-8")
    with pytest.raises(SystemExit):
        links.add_links(tmp_path)


def test_renar_app_names_the_app_and_its_certificates() -> None:
    (statement,) = json.loads(links.asset_links(["ab" * 32, ":".join(["CD"] * 32)]))
    assert statement["target"]["package_name"] == "app.renar"
    assert statement["target"]["sha256_cert_fingerprints"] == [":".join(["AB"] * 32), ":".join(["CD"] * 32)]
    with pytest.raises(SystemExit):
        links.asset_links(["ab" * 20])


def test_the_website_s_file_is_the_one_written_here() -> None:
    site = ROOT.parent / "landing"
    published = (site / ".well-known" / "assetlinks.json").read_text(encoding="utf-8")
    (statement,) = json.loads(published)
    assert published.strip() == links.asset_links(statement["target"]["sha256_cert_fingerprints"])
    assert "/t/* https://api.renar.app/t/:splat 302" in (site / "_redirects").read_text(encoding="utf-8")
