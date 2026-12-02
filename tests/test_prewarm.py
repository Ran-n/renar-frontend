#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/23 15:00:22.729539
Revised: 2026/11/30 08:44:10.830470

prewarm.py: the background load of every screen and of the Flet controls the
screens use, so no first visit holds the UI loop on an import.
"""

import importlib.machinery
import subprocess
import sys
import threading
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pytest

import prewarm

_SRC = Path(prewarm.__file__).resolve().parent


@pytest.fixture(autouse=True)
def fresh():
    """Each test is a new process as far as the once-only guard goes."""
    with (
        patch.object(prewarm, "_started", threading.Lock()),
        patch.object(prewarm, "_stop", threading.Event()),
        patch.object(prewarm, "_PAUSE_S", 0),
    ):
        yield


def _app_module(tmp_path, source: str) -> ModuleType:
    path = tmp_path / "fake_view.py"
    path.write_text(source, encoding="utf-8")
    loader = importlib.machinery.SourceFileLoader("fake_view", str(path))
    module = ModuleType("fake_view")
    module.__file__ = str(path)
    module.__spec__ = importlib.machinery.ModuleSpec("fake_view", loader)
    return module


def test_imports_every_module_once_and_says_when_done(caplog):
    with (
        patch.object(prewarm.importlib, "import_module") as import_module,
        patch.object(prewarm, "_warm_new_modules"),
        caplog.at_level("INFO"),
    ):
        prewarm.load_screens(["views.a", "views.b", "views.a"], ())
    assert [c.args[0] for c in import_module.call_args_list] == ["views.a", "views.b"]
    # tests/integration/conftest.py waits for this text
    assert "screens pre-loaded" in caplog.text


def test_the_loading_screens_frames_come_before_the_screens():
    order = []
    with (
        patch.object(prewarm.branding, "load_frame_sets", side_effect=order.append),
        patch.object(prewarm.importlib, "import_module", side_effect=order.append),
        patch.object(prewarm, "_warm_new_modules"),
    ):
        prewarm.load_screens(["views.a"], ("PULSE_LOGO_FRAMES",))
    assert order == [("PULSE_LOGO_FRAMES",), "views.a"]


def test_runs_once_per_process():
    with patch.object(prewarm.importlib, "import_module") as import_module, patch.object(prewarm, "_warm_new_modules"):
        prewarm.load_screens(["views.a"], ())
        prewarm.load_screens(["views.a"], ())
    import_module.assert_called_once_with("views.a")


def test_a_module_that_fails_to_import_does_not_stop_the_rest(caplog):
    def fake_import(name):
        if name == "views.bad":
            raise ImportError("boom")

    with (
        patch.object(prewarm.importlib, "import_module", side_effect=fake_import) as import_module,
        patch.object(prewarm, "_warm_new_modules"),
        caplog.at_level("INFO"),
    ):
        prewarm.load_screens(["views.bad", "views.good"], ())
    assert import_module.call_count == 2
    assert "could not pre-import views.bad" in caplog.text
    assert "screens pre-loaded" in caplog.text


def test_loads_flet_names_used_in_nested_code(tmp_path):
    module = _app_module(
        tmp_path,
        "class V:\n    def build(self):\n        return [(lambda: ft.Slider())() for _ in (1,)]\n",
    )
    with patch.object(prewarm, "ft") as ft:
        prewarm._warm_flet_names("fake_view", module)
    assert "Slider" in prewarm._FLET_NAMES
    assert ft.mock_calls == [] and "Slider" in ft._mock_children


def test_names_flet_does_not_export_are_left_alone(tmp_path):
    module = _app_module(tmp_path, "def build():\n    return thing.not_a_flet_name\n")
    with patch.object(prewarm, "ft") as ft:
        prewarm._warm_flet_names("fake_view", module)
    assert "not_a_flet_name" not in ft._mock_children


def test_a_module_whose_code_cannot_be_read_is_logged(caplog):
    module = ModuleType("no_spec")
    with caplog.at_level("WARNING"):
        prewarm._warm_flet_names("no_spec", module)
    assert "could not pre-load the Flet controls of no_spec" in caplog.text


def test_each_app_module_is_warmed_once_and_others_never():
    ours, theirs, builtin = ModuleType("ours"), ModuleType("theirs"), ModuleType("builtin")
    script = ModuleType("script")
    ours.__file__ = script.__file__ = str(_SRC / "views" / "ours.py")
    theirs.__file__ = str(_SRC.parent / "elsewhere.py")
    ours.__spec__ = theirs.__spec__ = importlib.machinery.ModuleSpec("any", None)
    modules = {"script": script, "ours": ours, "theirs": theirs, "builtin": builtin}
    warmed: set[str] = set()
    with patch.object(prewarm.sys, "modules", modules), patch.object(prewarm, "_warm_flet_names") as warm:
        prewarm._warm_new_modules(warmed)
        prewarm._warm_new_modules(warmed)
    warm.assert_called_once_with("ours", ours)
    assert warmed == {"ours"}


def test_the_app_is_recognised_when_it_runs_from_a_linked_folder(tmp_path):
    """Android: /data/user/0 is a link to /data/data. Modules carry the path
    they were imported from, not the one it resolves to."""
    real, link = tmp_path / "real", tmp_path / "link"
    real.mkdir()
    (real / "prewarm.py").write_text(Path(prewarm.__file__).read_text(encoding="utf-8"), encoding="utf-8")
    (real / "some_view.py").write_text("", encoding="utf-8")
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        import _winapi  # a junction needs no privilege

        _winapi.CreateJunction(str(real), str(link))
    script = f"""
import sys
sys.path[:0] = [{str(link)!r}, {str(_SRC)!r}]
import prewarm, some_view
print(prewarm._is_app_module(some_view))
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120, check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "True"


def test_after_it_no_screen_has_a_flet_module_left_to_import():
    """The real thing, in a fresh process: every `ft.<Name>` in the app's
    sources is already loaded once the screens are."""
    script = f"""
import ast, logging, pathlib, sys
src = pathlib.Path({str(_SRC)!r})
sys.path.insert(0, str(src))
import branding, main, prewarm
import flet as ft
prewarm._PAUSE_S = 0
prewarm.load_screens(main.VIEW_MODULES, branding.FRAME_SETS)
left = set()
for path in (src / "views").rglob("*.py"):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "ft":
            if node.attr not in vars(ft):
                left.add(node.attr)
left |= set(branding.FRAME_SETS) - set(vars(branding))
print("LEFT", sorted(left))
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=240, check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "LEFT []"
