#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/10 13:05:00.000000
Revised: 2026/12/10 12:53:27.905506

Shipping the desktop updater's helper interpreter (`renar_frontend/helper_interpreter.py`) into a Windows build: it is
copied when missing or different, left alone when identical and on the same runtime (idempotent), replaced when its
runtime reports another version, and the build stops when there is no build Python or no single runtime DLL.
"""

from pathlib import Path

import pytest

from renar_frontend import helper_interpreter
from renar_frontend.helper_interpreter import HELPER_INTERPRETER, ship_helper_interpreter


def _layout(tmp_path: Path) -> tuple[Path, Path]:
    """A flet-style build folder with its runtime DLL, and a build-Python root holding the interpreter."""
    output = tmp_path / "windows"
    output.mkdir()
    (output / "python314.dll").write_bytes(b"packaged runtime")
    root = tmp_path / "flutter-build"
    python_dir = root / "build_python_3.14.10" / "python"
    python_dir.mkdir(parents=True)
    (python_dir / HELPER_INTERPRETER).write_bytes(b"interpreter")
    return output, root


@pytest.fixture
def versions(monkeypatch):
    """The version each interpreter reports: the build Python is 3.14.10, a copy reports `copy` (set per test)."""
    reported = {"copy": "3.14.10"}

    def fake(exe: Path) -> str:
        return "3.14.10" if "build_python" in str(exe) else reported["copy"]

    monkeypatch.setattr(helper_interpreter, "interpreter_version", fake)
    return reported


def test_the_interpreter_is_copied_beside_the_app(tmp_path, versions):
    output, root = _layout(tmp_path)
    assert ship_helper_interpreter(output, root) is True
    assert (output / HELPER_INTERPRETER).read_bytes() == b"interpreter"


def test_a_second_ship_changes_nothing(tmp_path, versions):
    output, root = _layout(tmp_path)
    ship_helper_interpreter(output, root)
    assert ship_helper_interpreter(output, root) is False


def test_a_different_interpreter_in_the_output_is_replaced(tmp_path, versions):
    output, root = _layout(tmp_path)
    (output / HELPER_INTERPRETER).write_bytes(b"stale")
    assert ship_helper_interpreter(output, root) is True
    assert (output / HELPER_INTERPRETER).read_bytes() == b"interpreter"


def test_a_copy_that_runs_another_python_is_removed_and_the_build_stops(tmp_path, versions):
    output, root = _layout(tmp_path)
    versions["copy"] = "3.14.9"
    with pytest.raises(SystemExit, match="reports Python 3.14.9"):
        ship_helper_interpreter(output, root)
    assert not (output / HELPER_INTERPRETER).exists()


def test_no_build_python_stops_the_build(tmp_path, versions):
    output, _root = _layout(tmp_path)
    with pytest.raises(SystemExit, match="no build Python"):
        ship_helper_interpreter(output, tmp_path / "missing")


def test_a_folder_without_one_runtime_stops_the_build(tmp_path, versions):
    output, root = _layout(tmp_path)
    (output / "python313.dll").write_bytes(b"another runtime")
    with pytest.raises(SystemExit, match="no single runtime DLL"):
        ship_helper_interpreter(output, root)


def test_a_missing_output_folder_stops_the_build(tmp_path, versions):
    _output, root = _layout(tmp_path)
    with pytest.raises(SystemExit, match="is missing"):
        ship_helper_interpreter(tmp_path / "nowhere", root)
