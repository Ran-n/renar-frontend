#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/02 21:18:27.602744
Revised: 2026/12/02 21:18:27.602744

The packaged app (APK, Windows build) ships the files of src/renar_frontend
flat, as the app folder: there is no installed `renar_frontend` package on a
phone. A module the app imports that says `from renar_frontend.x import …`,
directly or through another module, stops the app at start with
ModuleNotFoundError (0.27.1 did, through main.py → launcher.py). This test
follows every import the app can reach, from main.py and every screen module
(screens are imported by name at run time), and fails on any that names the
`renar_frontend` package or the build-only launcher.
"""

import ast
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parents[1] / "src" / "renar_frontend"
_BUILD_ONLY = {"launcher", "renar_frontend"}


def _module_file(name: str) -> Path | None:
    """The app file a flat import of `name` loads, or None for a library."""
    base = _APP_DIR.joinpath(*name.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _module_name(path: Path) -> str:
    parts = path.relative_to(_APP_DIR).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imported_names(path: Path) -> set[str]:
    """Every module `path` imports, at the top or inside a function,
    relative imports resolved to flat names."""
    package = _module_name(path).split(".")
    if path.name != "__init__.py":
        package = package[:-1]
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            anchor = package[: len(package) - node.level + 1] if node.level else []
            stem = ".".join([*anchor, *([node.module] if node.module else [])])
            names.add(stem)
            names.update(f"{stem}.{alias.name}" if stem else alias.name for alias in node.names)
    return {name for name in names if name}


def _reachable_imports() -> dict[str, set[str]]:
    """Each app module the packaged app can load, with what it imports."""
    roots = [_APP_DIR / "main.py", *(_APP_DIR / "views").rglob("*.py")]
    seen: dict[str, set[str]] = {}
    queue = list(roots)
    while queue:
        path = queue.pop()
        name = _module_name(path)
        if name in seen:
            continue
        seen[name] = _imported_names(path)
        queue.extend(found for imported in seen[name] if (found := _module_file(imported)))
    return seen


def test_the_packaged_app_never_imports_the_installed_package_or_the_launcher():
    offenders = sorted(
        f"{module} imports {imported}"
        for module, imports in _reachable_imports().items()
        for imported in imports
        if imported.split(".")[0] in _BUILD_ONLY
    )
    assert offenders == []


def test_the_walk_reaches_the_modules_main_loads():
    # Guards the walk itself: if it stopped following imports, the test
    # above would pass on nothing.
    reached = _reachable_imports()
    assert {"main", "api_client", "local_port", "branding.themes", "views.nav"} <= reached.keys()
