#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 01:35:38.796539
Revised: 2026/12/14 01:35:38.796539

RENAR_FRONTEND_PORT: a blank value counts as unset, so every entry point starts on the default port.
"""

import sys
from unittest.mock import MagicMock, patch

import pytest

import renar_frontend.launcher as launcher_mod
from renar_frontend.local_port import DEFAULT_PORT, configured_port


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, DEFAULT_PORT), ("", DEFAULT_PORT), ("   ", DEFAULT_PORT), ("9500", "9500")],
)
def test_configured_port(value, expected, monkeypatch):
    if value is None:
        monkeypatch.delenv("RENAR_FRONTEND_PORT", raising=False)
    else:
        monkeypatch.setenv("RENAR_FRONTEND_PORT", value)
    assert configured_port() == expected


def test_a_blank_port_starts_flet_run_on_the_default(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["app"])
    monkeypatch.setenv("RENAR_FRONTEND_PORT", "")

    with (
        patch.object(launcher_mod, "load_dotenv"),
        patch.object(launcher_mod, "_clear_stale_build_output"),
        patch.object(launcher_mod, "_kill_stale_dev_processes"),
        patch("flet.cli.main") as flet_main,
    ):
        launcher_mod.main()

    assert sys.argv == ["flet", "run", "--port", DEFAULT_PORT]
    flet_main.assert_called_once()


def test_a_blank_port_serves_the_web_on_the_default(monkeypatch):
    import serve_web

    monkeypatch.setenv("RENAR_FRONTEND_PORT", "")
    with (
        patch.object(serve_web.ft, "run", return_value=MagicMock()),
        patch.object(serve_web.uvicorn, "run") as uvicorn_run,
        patch.object(serve_web.threading, "Thread"),
        patch.object(serve_web.async_logging, "is_running", return_value=False),
    ):
        serve_web.run()

    assert uvicorn_run.call_args.kwargs["port"] == int(DEFAULT_PORT)
