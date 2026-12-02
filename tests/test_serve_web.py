#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 21:50:46.332339
Revised: 2026/12/02 14:40:43.810289

serve_web.run() hands uvicorn no logging config of its own while the app's
log is written on its own thread, so uvicorn's records (a closed tab's
traceback) never get written on the event loop that serves every visitor.
"""

import os
from unittest.mock import MagicMock, patch

import pytest


def _run_with(running: bool) -> dict:
    """serve_web.run() with uvicorn, Flet and the prewarm thread replaced; the
    keyword arguments uvicorn.run got."""
    import serve_web  # noqa: PLC0415 -- importing it loads main, as the real entry point does

    with (
        patch.object(serve_web.ft, "run", return_value=MagicMock()),
        patch.object(serve_web.uvicorn, "run") as uvicorn_run,
        patch.object(serve_web.threading, "Thread"),
        patch.object(serve_web.async_logging, "is_running", return_value=running),
    ):
        serve_web.run()
    return uvicorn_run.call_args.kwargs


def test_uvicorn_gets_no_log_config_while_async_logging_runs():
    kwargs = _run_with(running=True)
    assert "log_config" in kwargs
    assert kwargs["log_config"] is None


def test_uvicorn_keeps_its_own_logging_without_async_logging():
    assert "log_config" not in _run_with(running=False)


@pytest.mark.parametrize("running", [True, False])
def test_the_graceful_shutdown_timeout_stays(running):
    assert _run_with(running)["timeout_graceful_shutdown"] == 5


def test_a_closed_tab_session_is_kept_five_minutes_by_default(monkeypatch):
    monkeypatch.delenv("FLET_SESSION_TIMEOUT", raising=False)
    try:
        _run_with(running=False)
        assert os.environ["FLET_SESSION_TIMEOUT"] == "300"
    finally:
        os.environ.pop("FLET_SESSION_TIMEOUT", None)


def test_an_empty_session_timeout_gets_the_default(monkeypatch):
    monkeypatch.setenv("FLET_SESSION_TIMEOUT", "")
    _run_with(running=False)
    assert os.environ["FLET_SESSION_TIMEOUT"] == "300"


def test_an_operator_session_timeout_is_kept(monkeypatch):
    monkeypatch.setenv("FLET_SESSION_TIMEOUT", "60")
    _run_with(running=False)
    assert os.environ["FLET_SESSION_TIMEOUT"] == "60"
