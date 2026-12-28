#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 02:50:48.331535
Revised: 2026/12/28 06:59:50.623015

Writes the licenses of every package in the app (crates/ui/about/src/licenses.json) for Profile, Third-party
licenses. The packages come from `cargo tree`, their texts from cargo's own copy of their sources; on Android also the
libraries Gradle adds for the barcode camera (packaging/android/activity.py). The list stays out of the repository
(other people's notices carry their email addresses): packaging the app writes it.

    python scripts/licenses.py [--system android|windows] [--check] [--whole-lock]

`--system` is the one the app is packaged for (Android unless said): each has packages the other doesn't.
`--check` writes nothing and fails when the list is out of date. `--whole-lock` lists every package of Cargo.lock
without running cargo, also the ones only other systems build.
"""

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "crates" / "ui" / "about" / "src" / "licenses.json"
APP = "renar-rust"
sys.path.insert(0, str(ROOT / "packaging" / "android"))
from activity import LIBRARIES  # noqa: E402 - the packaging scripts find each other by their own folder

# the app's feature and the compiler's target for each system
SYSTEMS = {"android": ("mobile", "aarch64-linux-android"), "windows": ("desktop", "x86_64-pc-windows-msvc")}
NAMES = ("license", "licence", "copying", "notice", "unlicense", "copyright")
ICONS = "Material Symbols (icons)"
FONT, FONT_LICENSE = "Poppins (font)", ROOT / "crates" / "platform" / "share" / "assets" / "fonts" / "OFL.txt"
# what each of Gradle's groups is called, who holds it and what its own NOTICE asks to be passed on. All are Apache-2.0
GRADLE = {
    "androidx.camera": ("CameraX", "The Android Open Source Project", ()),
    "com.google.zxing": (
        "ZXing",
        "ZXing authors",
        (
            "NOTICES FOR BARCODE4J\n\nBarcode4J\nCopyright 2002-2010 Jeremias Märki\n"
            "Copyright 2005-2006 Dietmar Bürkle\n\n"
            "Portions of this software were contributed under section 5 of the Apache License. Contributors are listed "
            "under:\nhttp://barcode4j.sourceforge.net/contributors.html",
        ),
    ),
}
MIT = """MIT License

Copyright (c) {holders}

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated \
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the \
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit \
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the \
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE \
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR \
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR \
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."""


def locked(lock: Path) -> set[tuple[str, str]]:
    """Every package of the lock file that comes from a registry."""
    packages = tomllib.loads(lock.read_text(encoding="utf-8"))["package"]
    return {(package["name"], package["version"]) for package in packages if "source" in package}


def built(system: str) -> set[tuple[str, str]]:
    """The packages cargo puts in the app for `system`."""
    feature, target = SYSTEMS[system]
    command = ["cargo", "tree", "--locked", "-p", APP, "--features", feature, "--target", target, "-e", "normal"]
    command += ["--prefix", "none", "--format", "{p}"]
    lines = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout.splitlines()
    named = {(name, version.removeprefix("v")) for name, version, *_ in (line.split() for line in lines if line)}
    return named & locked(ROOT / "Cargo.lock")


def sources(name: str, version: str) -> Path:
    for registry in (Path.home() / ".cargo" / "registry" / "src").iterdir():
        if (registry / f"{name}-{version}").is_dir():
            return registry / f"{name}-{version}"
    raise SystemExit(f"cargo has no copy of {name} {version}: run `cargo fetch` first")


def notices(folder: Path) -> list[str]:
    """Every license and notice file at the top of `folder`."""
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.name.lower().startswith(NAMES))
    files = [path for path in files if path.suffix not in {".html", ".rs", ".toml", ".hbs"}]
    texts = (path.read_text(encoding="utf-8", errors="replace") for path in files)
    texts = ("\n".join(line.rstrip() for line in text.splitlines()).strip("\n") for text in texts)
    return list(dict.fromkeys(text for text in texts if text))


def read(name: str, version: str) -> dict:
    folder = sources(name, version)
    about = tomllib.loads((folder / "Cargo.toml").read_text(encoding="utf-8"))["package"]
    holders = ", ".join(author.split(" <")[0] for author in about.get("authors", [])) or f"the {name} developers"
    license = about.get("license", "")
    return {"name": name, "version": version, "license": license, "texts": notices(folder), "holders": holders}


def from_gradle(library: str, apache: str) -> dict:
    """One of the Android libraries, named `group:name:version`, with the texts its license asks for."""
    group, name, version = library.split(":")
    if group not in GRADLE:
        raise SystemExit(f"{library} is new: say in GRADLE who holds it and what its NOTICE says")
    project, holders, notice = GRADLE[group]
    texts = [f"Copyright {holders}", *notice, apache]
    about = {"name": f"{project} ({name})", "version": version, "license": "Apache-2.0"}
    return about | {"texts": texts, "holders": holders}


def gradle(system: str, apache: str) -> list[dict]:
    """The libraries Gradle puts in the app for `system`, beside cargo's."""
    return [from_gradle(library, apache) for library in LIBRARIES] if system == "android" else []


def standard(packages: list[dict], title: str) -> str:
    """The text of a license that is the same for everybody, from a package that ships it."""
    return next(text for package in packages for text in package["texts"] if text.lstrip().startswith(title))


def complete(packages: list[dict]) -> None:
    """Gives a package that ships no license file the text its Cargo.toml names."""
    apache = standard(packages, "Apache License")
    packages.append({"name": ICONS, "version": "", "license": "Apache-2.0", "texts": [apache], "holders": "Google"})
    font = FONT_LICENSE.read_text(encoding="utf-8").strip()
    packages.append({"name": FONT, "version": "", "license": "OFL-1.1", "texts": [font], "holders": ""})
    for package in packages:
        if package["texts"]:
            continue
        if "MIT" in package["license"]:
            package["texts"] = [MIT.format(holders=package["holders"])]
        elif "Apache-2.0" in package["license"]:
            package["texts"] = [f"Copyright {package['holders']}", apache]
        elif "MPL-2.0" in package["license"]:
            package["texts"] = [standard(packages, "Mozilla Public License")]
        else:
            raise SystemExit(f"{package['name']} ({package['license'] or 'no license'}) has no license text")


def rendered(packages: list[dict]) -> str:
    """The list as the app reads it: each text once, as many packages share one."""
    texts: dict[str, int] = {}
    rows = []
    for package in sorted(packages, key=lambda package: (package["name"].lower(), package["version"])):
        shown = {key: package[key] for key in ("name", "version", "license")}
        rows.append(shown | {"texts": [texts.setdefault(text, len(texts)) for text in package["texts"]]})
    return json.dumps({"packages": rows, "texts": list(texts)}, ensure_ascii=False, separators=(",", ":")) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--system", choices=SYSTEMS, default="android")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--whole-lock", action="store_true")
    parser.add_argument("--lock", type=Path, default=ROOT / "Cargo.lock")
    options = parser.parse_args()
    names = locked(options.lock) if options.whole_lock else built(options.system)
    packages = [read(*package) for package in sorted(names)]
    packages += gradle(options.system, standard(packages, "Apache License"))
    complete(packages)
    new = rendered(packages)
    if not options.check:
        OUT.write_text(new, encoding="utf-8", newline="\n")
    elif not OUT.is_file() or OUT.read_text(encoding="utf-8") != new:
        sys.exit(f"{OUT} is out of date: run scripts/licenses.py")


if __name__ == "__main__":
    main()
