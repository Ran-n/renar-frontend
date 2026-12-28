#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 01:51:31.848358
Revised: 2026/12/28 04:18:28.245488

Every write the app can send and every screen it can show, read from its own code, so a new one without a window test
fails the check.
"""

import re
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
_API = RUST / "crates" / "platform" / "api" / "src"
_NAV = RUST / "crates" / "ui" / "shared" / "src" / "nav.rs"
_EVENT = "/media/*/rewatch-events/*"
_EPISODE = "/media/*/episodes/*/*"
_WRITTEN = ("/comments/*", "/media/reviews/*")

# a path that a function puts together: what the call says, and what comes out of it
_PUT_TOGETHER = {
    ("library", "&of.path()"): ["/media/*/poster", "/media/*/backdrop"],
    ("library", "&of.still()"): [f"{_EPISODE}/still"],
    ("watching", "&of.path()"): [_EPISODE],
    ("watching", "&event_path(entry, event)"): [_EVENT],
    ("people", "&follow(user)"): ["/users/*/follow"],
    ("people", "&block(user)"): ["/users/*/block"],
    ("talk", "&post.mark(mark)"): [
        *(f"{place}/{mark}" for place in _WRITTEN for mark in ("like", "dislike", "report")),
        "/users/*/report",
    ],
}
# calls that take their path or their method from who asks
_BY_ANOTHER = {("sign_in", "with_code"), ("watching", "rewatches")}
_CALL = re.compile(
    r"\.call\(\s*(Method::(?P<method>POST|PUT|PATCH|DELETE)|method),\s*(?P<path>.+?)\s*,?\s*\)(?=[\s;.])", re.S
)
_WITH_CODE = re.compile(r"\.with_code\(\s*\"([^\"]+)\"")
_REWATCHES = re.compile(r"\.rewatches\(\s*Method::(\w+)")
_TEXT = re.compile(r"\"(/[^\"]*)\"")


def _code(file: Path) -> str:
    """Without its tests."""
    return file.read_text(encoding="utf-8").split("#[cfg(test)]")[0]


def _general(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "*", path)


def _named(area: str, code: str, at: int) -> list[str]:
    """The paths a name stands for: a constant of the file, or what was last given to `path` before the call."""
    name = area.lstrip("&")
    if name.isupper():
        return [re.search(rf"const {name}: &str = \"([^\"]+)\"", code)[1]]
    before = code[code.rfind("pub async fn", 0, at) : at]
    found = _TEXT.findall(before)
    if "event_path(" in before:
        found = [f"{_EVENT}{after}" for after in re.findall(r"\"\{\}(/[^\"]*)\"", before)][-1:]
    elif name == "path" and "(path, body)" not in before:
        found = found[-1:]
    return [_general(path) for path in found]


def _paths(area: str, call: re.Match, code: str) -> list[str]:
    """What the path of one call can be."""
    said = " ".join(call["path"].split())
    if text := _TEXT.search(said):
        return [_general(text[1])]
    if known := _PUT_TOGETHER.get((area, said)):
        return known
    if said in {"path", "&path"} or said.isupper():
        return _named(said, code, call.start())
    raise AssertionError(f"{area}.rs sends a write to {said}: say in window_writes.py which paths that is")


def _writes_of(file: Path) -> set[str]:
    code, area = _code(file), file.stem
    found = {f"POST {path}" for path in _WITH_CODE.findall(code)}
    found |= {f"{method} /media/*/rewatch" for method in _REWATCHES.findall(code)}
    for call in _CALL.finditer(code):
        around = code[code.rfind("fn ", 0, call.start()) :].split("(")[0].removeprefix("fn ")
        if (area, around) not in _BY_ANOTHER:
            found |= {f"{call['method']} {path}" for path in _paths(area, call, code)}
    return found


def writes() -> set[str]:
    """Every write of the app, as `METHOD /path` with `*` for what changes."""
    files = [*sorted((_API / "calls").glob("*.rs")), _API / "human.rs"]
    return set().union(*map(_writes_of, files))


def screens() -> set[str]:
    """Every screen of the app, by its name in `Screen`."""
    body = _NAV.read_text(encoding="utf-8").split("pub enum Screen {")[1].split("\n}\n")[0]
    return set(re.findall(r"^    ([A-Z]\w+)", body, re.M))
