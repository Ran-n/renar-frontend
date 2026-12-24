#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.682265
Revised: 2026/12/24 09:56:44.564613

Time both apps on the bench emulator, in turns, from what the screen shows.

    python time_apps.py --out <dir> [--rounds 5] [--only-start]

Each time runs from the touch dot appearing in the recording to the screen reaching its final look, so nothing is taken
from either app's own word. A start is only counted if no compiler ran beside it. Needs `phone_setup.py up`, `serve.py`,
ffmpeg, and both apps installed (and signed in, unless --only-start).
"""

import argparse
import itertools
import json
import statistics
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import psutil
from phone_setup import adb, shell

APPS = {
    "flet": "app.renar/com.breren.icon_theme_switcher.IconAliasDark",
    "rust": "app.renar.rust/dev.dioxus.main.MainActivity",
}
BUILDERS = {"cargo.exe", "rustc.exe", "clippy-driver.exe", "dx.exe", "link.exe", "dart.exe", "cl.exe"}
JAVA_CPU_S = 3.0  # Java services and idle Gradle daemons are always there; only a working one uses this much
BUSY_PERCENT = 25.0
QUIET_WAIT_S = 3600
TRIES = 6
WIDTH, HEIGHT = 108, 240  # a tenth of the screen: enough to tell a picture from its placeholder
BLOCK = 12
TOP = 12  # the status bar's rows, whose clock changes by itself
SAME = 10.0  # mean grey levels two blocks may differ by and still count as the same
DOT_CHANGE = 25
FIRST, SETTLED = 0.10, 0.97
START_S, TITLE_S = 14, 8  # how long each recording runs
HOME_SPOT = (540, 1300)  # empty wallpaper
TILE_SPOT = (200, 1000)  # the first title of the Library, in both apps


@dataclass(frozen=True)
class Film:
    """A recording: when each frame was shown (s) and its grey pixels."""

    times: np.ndarray
    frames: np.ndarray


class NotMeasured(RuntimeError):
    """This recording can't be used: the dot was missed or a build ran beside it."""


def builders() -> set[str]:
    return {p.info["name"].lower() for p in psutil.process_iter(["name"]) if p.info["name"]} & BUILDERS


def java_cpu() -> float:
    """The CPU seconds every Java process has used so far."""
    used = 0.0
    for process in psutil.process_iter(["name", "cpu_times"]):
        if (process.info["name"] or "").lower() == "java.exe" and process.info["cpu_times"]:
            used += process.info["cpu_times"].user + process.info["cpu_times"].system
    return used


def wait_for_quiet() -> None:
    deadline = time.monotonic() + QUIET_WAIT_S
    while builders() or psutil.cpu_percent(interval=1.5) > BUSY_PERCENT:
        if time.monotonic() > deadline:
            raise SystemExit(f"the PC was never quiet for {QUIET_WAIT_S} s ({builders() or 'CPU'})")
        time.sleep(3)


def record(name: str, seconds: int, action: str, out: Path) -> Path:
    """Film the emulator while `action` runs on it one second in."""
    remote = "/sdcard/bench.mp4"
    shell(
        f"screenrecord --size 540x1200 --bit-rate 8000000 --time-limit {seconds} {remote} & sleep 1.5; {action}; wait"
    )
    film = out / f"{name}.mp4"
    adb("pull", remote, str(film))
    shell(f"rm {remote}")
    return film


def read(film: Path) -> Film:
    probe = ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time", "-of", "csv=p=0"]
    listed = subprocess.run([*probe, str(film)], capture_output=True, text=True, check=True).stdout.split()
    times = np.array(sorted(float(line.strip(",")) for line in listed))
    decode = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(film),
        "-vsync",
        "passthrough",
        "-vf",
        f"scale={WIDTH}:{HEIGHT}:flags=area",
    ]
    raw = subprocess.run([*decode, "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, HEIGHT, WIDTH).astype(np.float32)
    if len(frames) != len(times):
        raise NotMeasured(f"{film.name}: {len(frames)} frames but {len(times)} times")
    return Film(times, frames)


def touch_frame(film: Film, spot: tuple[int, int]) -> int:
    """The first frame that shows the touch dot."""
    x, y = spot[0] // 10, spot[1] // 10
    patch = film.frames[:, y - 3 : y + 4, x - 3 : x + 4]
    changed = np.abs(patch - patch[0]).max(axis=(1, 2)) > DOT_CHANGE
    if not changed.any():
        raise NotMeasured("the touch dot is not in the recording")
    return int(changed.argmax())


def blocks(frames: np.ndarray) -> np.ndarray:
    body = frames[:, TOP:]
    return body.reshape(len(body), body.shape[1] // BLOCK, BLOCK, WIDTH // BLOCK, BLOCK).mean(axis=(2, 4))


def progress(film: Film, start: int) -> np.ndarray:
    """For every frame from the touch on, the share of the final screen's drawn blocks already in place."""
    seen = blocks(film.frames[start:])
    final = seen[-1]
    drawn = np.abs(final - np.median(final)) > SAME / 2
    return (np.abs(seen - final) <= SAME)[:, drawn].mean(axis=1)


def measure(film: Film, spot: tuple[int, int]) -> dict[str, float]:
    start = touch_frame(film, spot)
    done = progress(film, start)
    times = film.times[start:] - film.times[start]
    unsettled = np.flatnonzero(done < SETTLED)
    settled = int(unsettled[-1]) + 1 if len(unsettled) else 0
    # The old screen can match a little by chance, so the first content is after the last frame below the mark.
    before = np.flatnonzero(done[: settled + 1] < FIRST)
    first = int(before[-1]) + 1 if len(before) else 0
    return {"first": round(float(times[first]), 3), "settled": round(float(times[settled]), 3)}


def check_end(film: Film, reference: Path) -> None:
    """Every recording of one screen ends on the same picture. The first is the reference: look at it yourself."""
    last = blocks(film.frames[-1:])[0]
    if not reference.exists():
        np.save(reference, last)
        return
    alike = float((np.abs(last - np.load(reference)) <= SAME).mean())
    if alike < SETTLED:
        raise NotMeasured(f"it ended on another screen ({alike:.0%} like the reference)")


def press(spot: tuple[int, int]) -> str:
    return f"input swipe {spot[0]} {spot[1]} {spot[0]} {spot[1]} 80"


def one_app(app: str, number: int, out: Path, *, title: bool) -> dict[str, dict[str, float]]:
    package = APPS[app].split("/")[0]
    for other in APPS.values():
        shell(f"am force-stop {other.split('/')[0]}")
    shell("input keyevent KEYCODE_HOME")
    time.sleep(2)
    wait_for_quiet()
    java = java_cpu()
    start = f"{press(HOME_SPOT)} & am start -n {APPS[app]} >/dev/null"
    films = {"start": (record(f"{number}-{app}-start", START_S, start, out), HOME_SPOT)}
    if title:
        films["title"] = (record(f"{number}-{app}-title", TITLE_S, press(TILE_SPOT), out), TILE_SPOT)
    if builders() or java_cpu() - java > JAVA_CPU_S:
        raise NotMeasured("a build ran beside it")
    shell(f"am force-stop {package}")
    result = {}
    for what, (path, spot) in films.items():
        film = read(path)
        check_end(film, out / f"{app}-{what}.npy")
        result[what] = measure(film, spot)
    return result


def until_measured(app: str, number: int, out: Path, *, title: bool) -> dict[str, dict[str, float]]:
    for _ in range(TRIES):
        try:
            return one_app(app, number, out, title=title)
        except NotMeasured as why:
            print(f"{number} {app}: again, {why}", flush=True)
    raise SystemExit(f"{app} could not be measured in {TRIES} tries")


def run(rounds: int, out: Path, *, title: bool) -> list[dict]:
    rows = []
    for number in range(rounds):
        order = list(APPS) if number % 2 == 0 else list(APPS)[::-1]
        for app in order:
            rows.append({"round": number, "app": app, **until_measured(app, number, out, title=title)})
            print(json.dumps(rows[-1]), flush=True)
    return rows


def summary(rows: list[dict]) -> None:
    for what, app, point in itertools.product(("start", "title"), APPS, ("first", "settled")):
        got = [row[what][point] for row in rows if row["app"] == app and what in row]
        if got:
            print(f"{what:6}{app:6}{point:9}median {statistics.median(got):.2f}  {sorted(got)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--only-start", action="store_true", help="time the start alone (for the signed-out screen)")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = run(args.rounds, args.out, title=not args.only_start)
    (args.out / "times.json").write_text(json.dumps(rows, indent=1))
    summary(rows)


if __name__ == "__main__":
    main()
