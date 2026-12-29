#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/29 21:37:29.521904
Revised: 2026/12/29 21:51:38.574682

What the web version's folder holds, and what its pages may do.
"""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "web" / "build.py"


def _load():
    # by its path: Android's build.py has the same name
    spec = importlib.util.spec_from_file_location("web_build", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


web = _load()


@pytest.fixture
def site(tmp_path: Path) -> Path:
    built = tmp_path / "built"
    built.mkdir()
    (built / "index.html").write_text("<title>Renar</title>", encoding="utf-8")
    out = tmp_path / "site"
    out.mkdir()
    (out / "from-an-earlier-build").touch()
    web.assemble(built, out, "https://api.example.test")
    return out


def test_the_site_holds_the_app_and_the_pages_that_stay(site: Path) -> None:
    for name in ("index.html", "404.html", "privacy/index.html", "es/terms/index.html", ".well-known/assetlinks.json"):
        assert (site / name).is_file(), name
    assert not (site / "from-an-earlier-build").exists()


def test_the_root_is_the_app_and_a_title_still_opens(site: Path) -> None:
    redirects = (site / "_redirects").read_text(encoding="utf-8").split("\n")
    assert [line.split()[0] for line in redirects if line] == ["/t/*"]


def test_the_app_runs_only_itself_and_no_page_is_framed(site: Path) -> None:
    headers = (site / "_headers").read_text(encoding="utf-8")
    app, every = headers.split("/*\n")
    assert app.startswith("/\n  Content-Security-Policy: default-src 'none';")
    assert "X-Frame-Options: DENY" in every


def test_only_a_trial_may_ask_this_computer() -> None:
    assert "127.0.0.1" not in web.policy("https://api.example.test")
    assert "connect-src 'self' http://127.0.0.1:* https:" in web.policy("http://127.0.0.1:8000")
