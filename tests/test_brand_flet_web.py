#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/08/29
Revised: 2026/11/29 16:25:47.043922

Tests for branding/brand_flet_web.py.

brand() mutates the installed flet_web package's web/ directory in-place,
so tests here redirect it at a tmpdir that mirrors the structure brand()
expects (manifest.json, index.html, icons/). File copies are tested with
real asset-sized dummies so _same_bytes' own logic is exercised;
shutil.copyfile is only mocked for the "src file is the real app asset"
case to avoid touching the real flet_web installation.
"""

import json
import logging
import os
import tempfile
from unittest.mock import patch

import flet_web

from branding import brand_flet_web


def _make_web_dir(
    tmpdir: str, *, manifest: dict | None = None, html: str | None = None, icon_bytes: bytes = b"x"
) -> str:
    """Create a minimal flet_web/web/ structure under tmpdir."""
    web = os.path.join(tmpdir, "web")
    os.makedirs(os.path.join(web, "icons"))

    default_manifest = {"name": "Flet", "short_name": "Flet", "icons": []}
    with open(os.path.join(web, "manifest.json"), "w") as f:
        json.dump(manifest if manifest is not None else default_manifest, f, indent=2)

    default_html = '<!-- Favicon -->\n  <link rel="icon" href="old.png" />\n\n  <title>App</title>\n'
    with open(os.path.join(web, "index.html"), "w", encoding="utf-8") as f:
        f.write(html if html is not None else default_html)

    for _, dst_rel in brand_flet_web.COPIES:
        dst = os.path.join(web, dst_rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(icon_bytes)

    return web


def _patch_flet_web(tmpdir: str):
    """Patch flet_web.__file__ so brand() operates on tmpdir/web/."""
    return patch.object(flet_web, "__file__", os.path.join(tmpdir, "__init__.py"))


class TestSameBytes:
    def test_identical_files_return_true(self):
        with tempfile.NamedTemporaryFile(delete=False) as a, tempfile.NamedTemporaryFile(delete=False) as b:
            a.write(b"abc")
            b.write(b"abc")
            a_path, b_path = a.name, b.name
        try:
            assert brand_flet_web._same_bytes(a_path, b_path) is True
        finally:
            os.unlink(a_path)
            os.unlink(b_path)

    def test_different_files_return_false(self):
        with tempfile.NamedTemporaryFile(delete=False) as a, tempfile.NamedTemporaryFile(delete=False) as b:
            a.write(b"abc")
            b.write(b"xyz")
            a_path, b_path = a.name, b.name
        try:
            assert brand_flet_web._same_bytes(a_path, b_path) is False
        finally:
            os.unlink(a_path)
            os.unlink(b_path)

    def test_missing_file_returns_false(self):
        assert brand_flet_web._same_bytes("/no/such/file", "/also/missing") is False


class TestBrand:
    def test_brand_updates_manifest_name_and_colors(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir)
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=False),
                patch("shutil.copyfile"),
            ):
                brand_flet_web.brand()
            manifest_path = os.path.join(tmpdir, "web", "manifest.json")
            with open(manifest_path) as f:
                saved = json.load(f)
        assert saved["name"] == "Renar"
        assert saved["theme_color"] == brand_flet_web.MANIFEST["theme_color"]

    def test_brand_injects_monochrome_icon_into_manifest(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir)
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=False),
                patch("shutil.copyfile"),
            ):
                brand_flet_web.brand()
            with open(os.path.join(tmpdir, "web", "manifest.json")) as f:
                saved = json.load(f)
        assert brand_flet_web.MONOCHROME_ICON in saved["icons"]

    def test_brand_patches_favicon_block_in_index_html(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir)
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=False),
                patch("shutil.copyfile"),
            ):
                brand_flet_web.brand()
            with open(os.path.join(tmpdir, "web", "index.html"), encoding="utf-8") as f:
                html = f.read()
        assert "favicon-light.png" in html
        assert "prefers-color-scheme" in html

    def test_brand_returns_true_when_files_differ(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir)
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=False),
                patch("shutil.copyfile"),
            ):
                changed = brand_flet_web.brand()
        assert changed is True

    def test_brand_returns_false_when_already_branded(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            branded_manifest = {
                **brand_flet_web.MANIFEST,
                "icons": [brand_flet_web.MONOCHROME_ICON],
            }
            branded_html = brand_flet_web._FAVICON_BLOCK + "\n\n  <title>App</title>\n"
            _make_web_dir(tmpdir, manifest=branded_manifest, html=branded_html)
            with _patch_flet_web(tmpdir), patch.object(brand_flet_web, "_same_bytes", return_value=True):
                changed = brand_flet_web.brand()
        assert changed is False

    def test_brand_calls_copyfile_for_differing_icons(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir)
            copy_calls = []
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=False),
                patch("shutil.copyfile", side_effect=lambda s, d: copy_calls.append((s, d))),
            ):
                brand_flet_web.brand()
        assert len(copy_calls) == len(brand_flet_web.COPIES)

    def test_brand_skips_copyfile_when_icons_already_match(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            branded_manifest = {
                **brand_flet_web.MANIFEST,
                "icons": [brand_flet_web.MONOCHROME_ICON],
            }
            branded_html = brand_flet_web._FAVICON_BLOCK + "\n\n  <title>App</title>\n"
            _make_web_dir(tmpdir, manifest=branded_manifest, html=branded_html)
            copy_calls = []
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=True),
                patch("shutil.copyfile", side_effect=lambda s, d: copy_calls.append((s, d))),
            ):
                brand_flet_web.brand()
        assert copy_calls == []

    def test_brand_idempotent_on_already_branded_index_html(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            branded_html = brand_flet_web._FAVICON_BLOCK + "\n\n  <title>App</title>\n"
            branded_manifest = {**brand_flet_web.MANIFEST, "icons": [brand_flet_web.MONOCHROME_ICON]}
            _make_web_dir(tmpdir, manifest=branded_manifest, html=branded_html)
            with _patch_flet_web(tmpdir), patch.object(brand_flet_web, "_same_bytes", return_value=True):
                brand_flet_web.brand()
            with open(os.path.join(tmpdir, "web", "index.html"), encoding="utf-8") as f:
                html_after = f.read()
        assert html_after == branded_html


class TestFaviconBlockMissing:
    def test_an_index_without_a_favicon_block_warns_that_the_default_stays(self, caplog):
        html = "<html>\n  <head></head>\n  <title>App</title>\n</html>\n"
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir, html=html)
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=True),
                caplog.at_level(logging.WARNING, logger="branding.brand_flet_web"),
            ):
                brand_flet_web.brand()
        assert "has no favicon block to replace" in caplog.text

    def test_an_already_branded_index_does_not_warn(self, caplog):
        branded_html = brand_flet_web._FAVICON_BLOCK + "\n\n  <title>App</title>\n"
        branded_manifest = {**brand_flet_web.MANIFEST, "icons": [brand_flet_web.MONOCHROME_ICON]}
        with tempfile.TemporaryDirectory() as tmpdir:
            _make_web_dir(tmpdir, manifest=branded_manifest, html=branded_html)
            with (
                _patch_flet_web(tmpdir),
                patch.object(brand_flet_web, "_same_bytes", return_value=True),
                caplog.at_level(logging.WARNING, logger="branding.brand_flet_web"),
            ):
                brand_flet_web.brand()
        assert "has no favicon block" not in caplog.text
