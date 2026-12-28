#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/28 08:10:13.622254
Revised: 2026/12/28 08:18:32.811522

The libraries Gradle packs in the Android app, with their licenses: libraries.json, which the app's list of licenses is
made from (scripts/gradle_licenses.py). It is in the repository, so that list needs neither Gradle nor a network. Every
packaging asks Gradle again and stops when the two differ (build.py, release.py).

    python packaging/android/libraries.py [--project <Gradle project>]

Writes libraries.json anew from the project dx and activity.py last left, or from another one. Run it after a change of
`LIBRARIES` (activity.py) or of dx, and look at what changed.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
LISTED = HERE / "libraries.json"
TASK, SCRIPT = ":app:renarLibraries", HERE / "libraries.init.gradle"
WRITTEN = Path("app") / "build" / "renar-libraries.json"
# what a POM calls each license, and its SPDX name
SPDX = {
    "The Apache Software License, Version 2.0": "Apache-2.0",
    "The Apache License, Version 2.0": "Apache-2.0",
    "Apache 2.0": "Apache-2.0",
    "BSD License": "BSD-3-Clause",
}
# a POM without a license, not in its parents either, and the one its project's repository has
UNNAMED = {"com.google.auto.value:auto-value-annotations": "Apache-2.0"}


def listed() -> dict[str, str]:
    """Every library, `group:name:version`, and its license."""
    return json.loads(LISTED.read_text(encoding="utf-8"))


def license_of(library: str, named: list[str]) -> str:
    """The SPDX expression for the licenses `library`'s POM names."""
    if not named:
        named_elsewhere = UNNAMED.get(library.rpartition(":")[0])
        if named_elsewhere is None:
            raise SystemExit(f"{library} names no license: look it up in its repository and add it to UNNAMED")
        return named_elsewhere
    unknown = [name for name in named if name not in SPDX]
    if unknown:
        raise SystemExit(f"{library} has a license nobody looked up, {unknown}: add it to SPDX")
    return " AND ".join(dict.fromkeys(SPDX[name] for name in named))


def gradlew(project: Path) -> list[str]:
    """The project's Gradle wrapper; off Windows through `sh`: dx writes it without the execute permission."""
    if os.name == "nt":
        return [str(project / "gradlew.bat")]
    return ["sh", str(project / "gradlew")]


def packed(project: Path, env: dict[str, str]) -> dict[str, str]:
    """What Gradle resolves for the release app of `project`, as [`listed`] gives it. Its daemon is the caller's to
    stop."""
    (project / WRITTEN).unlink(missing_ok=True)
    subprocess.run([*gradlew(project), "--quiet", "--init-script", str(SCRIPT), TASK], cwd=project, check=True, env=env)
    found = json.loads((project / WRITTEN).read_text(encoding="utf-8"))
    return {library: license_of(library, found[library]) for library in sorted(found)}


def refuse_unlisted(found: dict[str, str]) -> None:
    """Stops the packaging when the app would hold other libraries than its readers are told of."""
    known = listed()
    if found == known:
        return
    differ = sorted({library for library, _ in found.items() ^ known.items()})
    raise SystemExit(f"{LISTED.name} is out of date ({', '.join(differ)}): run packaging/android/libraries.py")


def main() -> None:
    from build import ROOT, environment, stop_daemon  # here, because build.py imports this file

    parser = argparse.ArgumentParser(description="Write the Android app's libraries and their licenses.")
    target_dir = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    default = target_dir / "dx" / "renar-rust" / "release" / "android" / "app"
    parser.add_argument("--project", type=Path, default=default)
    project = parser.parse_args().project.resolve()
    env = environment(target_dir)
    try:
        found = packed(project, env)
    finally:
        stop_daemon(project, env)
    LISTED.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
