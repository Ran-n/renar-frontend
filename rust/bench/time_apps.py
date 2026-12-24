#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.682265
Revised: 2026/12/24 19:48:59.748701

Time both apps on the bench emulator or a plugged-in phone, in turns, from what the screen shows.

    python time_apps.py --out <dir> [--rounds 5] [--only-start] [--phone <serial> --requests <serve.py's log>]

A start runs from the first frame of the app's window opening, a title page from the tap, both to the screen reaching
its final look, so nothing is taken from either app's own word. The tap is the mark Android's pointer overlay draws
(turn it on first: `settings put system pointer_location 1`). The start command isn't timed: it takes half a second by
itself. A start is only counted if other programs left the processor alone beside it. Needs `phone_setup.py up`,
`serve.py`, ffmpeg, and both apps installed (and signed in, unless --only-start).

On a phone the PC only answers requests, so a start counts if every answer came within ANSWER_MS, however busy the PC
is. There the Flet app is a test build with its own id, never the one the phone's owner uses.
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
import phone_setup
import psutil
from phone_setup import adb, shell


@dataclass(frozen=True)
class Device:
    """What differs between the emulator and a phone: the apps, the screen, and where to touch it."""

    apps: dict[str, str]
    screen: tuple[int, int]
    tile_spot: tuple[int, int]  # the first title of the Library, in both apps


RUST_APP = "app.renar.rust/dev.dioxus.main.MainActivity"
FLET_START = "com.breren.icon_theme_switcher.IconAliasDark"
BENCH_EMULATOR = Device(
    apps={"flet": f"app.renar/{FLET_START}", "rust": RUST_APP},
    screen=(1080, 2400),
    tile_spot=(200, 1000),
)
REDMI_NOTE_8_PRO = Device(
    apps={"flet": f"app.renar.bench/{FLET_START}", "rust": RUST_APP},
    screen=(1080, 2340),
    tile_spot=(200, 1000),
)
ANSWER_MS = 150.0


@dataclass(frozen=True)
class Bench:
    """One timing: on what, where the films go, and what is timed."""

    device: Device
    out: Path
    title: bool  # the title page too, not the start alone
    requests: Path | None  # serve.py's log, on a phone


EMULATOR = "qemu-system"  # how the name of the emulator's own process begins
BUSY_PERCENT = 15.0  # of the whole processor, used by anything but the emulator
SAMPLE_S = 3
REPORT_S = 600  # how often a long wait says what it waits for
QUIET_WAIT_S = 6 * 3600  # this PC often builds for hours, with gaps of a minute or two
TRIES = 20
WIDTH, HEIGHT = 108, 240  # a tenth of the screen: enough to tell a picture from its placeholder
BLOCK = 12
TOP = 12  # the status bar's rows, whose clock changes by itself
SAME = 10.0  # mean grey levels two blocks may differ by and still count as the same
MARK_CHANGE = 6.0  # the overlay's mark is thin; the film's own noise stays under 3
PAGE_CHANGE = 2.0  # mean grey levels: a dot alone changes the screen far less, a new page far more
FIRST, SETTLED = 0.10, 0.97
START_S, TITLE_S = 14, 8  # how long each recording runs


@dataclass(frozen=True)
class Film:
    """A recording: when each frame was shown (s) and its grey pixels."""

    times: np.ndarray
    frames: np.ndarray


class NotMeasured(RuntimeError):
    """This recording can't be used: the dot was missed or other programs were busy beside it."""


@dataclass(frozen=True)
class Usage:
    """The processor seconds spent so far, by everything but the emulator, and when they were read."""

    at: float
    others: float

    @classmethod
    def now(cls) -> Usage:
        total = psutil.cpu_times()
        return cls(time.monotonic(), total.user + total.system - emulator_seconds())

    def percent_since(self) -> float:
        now = Usage.now()
        return 100 * (now.others - self.others) / (now.at - self.at) / psutil.cpu_count()


def emulator_seconds() -> float:
    used = 0.0
    for process in psutil.process_iter(["name", "cpu_times"]):
        if (process.info["name"] or "").startswith(EMULATOR) and process.info["cpu_times"]:
            used += process.info["cpu_times"].user + process.info["cpu_times"].system
    return used


def wait_for_quiet() -> None:
    began = reported = time.monotonic()
    while (busy := sample()) > BUSY_PERCENT:
        now = time.monotonic()
        if now - began > QUIET_WAIT_S:
            raise SystemExit(f"the PC was never quiet for {QUIET_WAIT_S} s (other programs use {busy:.0f} %)")
        if now - reported > REPORT_S:
            print(f"waiting: other programs use {busy:.0f} % of the processor", flush=True)
            reported = now


def sample() -> float:
    before = Usage.now()
    time.sleep(SAMPLE_S)
    return before.percent_since()


def record(name: str, seconds: int, action: str, out: Path) -> Path:
    """Film the screen while `action` runs on it one second in."""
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


def opening_frame(film: Film) -> int:
    """The first frame in which the app's window covers part of the home screen."""
    changed = np.abs(film.frames - film.frames[0]).mean(axis=(1, 2)) > PAGE_CHANGE
    if not changed.any():
        raise NotMeasured("no app opened in the recording")
    return int(changed.argmax())


def tap_frame(film: Film, spot: tuple[int, int], screen: tuple[int, int]) -> int:
    """The first frame that shows the tap's mark, which must come before anything else on the screen changes."""
    x, y = spot[0] * WIDTH // screen[0], spot[1] * HEIGHT // screen[1]
    patch = film.frames[:, y - 3 : y + 4, x - 3 : x + 4]
    marked = np.abs(patch - patch[0]).max(axis=(1, 2)) > MARK_CHANGE
    if not marked.any():
        raise NotMeasured("the tap's mark is not in the recording")
    tap = int(marked.argmax())
    if np.abs(film.frames[tap] - film.frames[0]).mean() > PAGE_CHANGE:
        raise NotMeasured("the screen changed before the tap's mark was seen")
    return tap


def blocks(frames: np.ndarray) -> np.ndarray:
    body = frames[:, TOP:]
    return body.reshape(len(body), body.shape[1] // BLOCK, BLOCK, WIDTH // BLOCK, BLOCK).mean(axis=(2, 4))


def progress(film: Film, start: int) -> np.ndarray:
    """For every frame from the touch on, the share of the final screen's drawn blocks already in place."""
    seen = blocks(film.frames[start:])
    return share(seen, drawn(seen[-1]))


def drawn(final: np.ndarray) -> np.ndarray:
    return np.abs(final - np.median(final)) > SAME / 2


def share(seen: np.ndarray, counted: np.ndarray) -> np.ndarray:
    return (np.abs(seen - seen[-1]) <= SAME)[:, counted].mean(axis=1)


def first_content(film: Film, start: int) -> int:
    """How many frames after the touch the new screen begins to show, leaving out what the old one already had."""
    seen = blocks(film.frames[start:])
    new = drawn(seen[-1]) & (np.abs(seen[0] - seen[-1]) > SAME)
    before = np.flatnonzero(share(seen, new) < FIRST)
    return int(before[-1]) + 1 if len(before) else 0


def measure(film: Film, start: int) -> dict[str, float]:
    done = progress(film, start)
    times = film.times[start:] - film.times[start]
    unsettled = np.flatnonzero(done < SETTLED)
    settled = int(unsettled[-1]) + 1 if len(unsettled) else 0
    first = first_content(film, start)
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


def slowest_answer(requests: Path, since: float) -> float:
    """The longest the server took over one request since then (ms); its open event stream doesn't count."""
    rows = [json.loads(line) for line in requests.read_text(encoding="utf-8").splitlines()[-200:]]
    return max((row["ms"] for row in rows if row["at"] >= since and row["path"] != "/events"), default=0.0)


def check_undisturbed(bench: Bench, before: Usage, since: float) -> dict[str, float]:
    """How busy the PC was beside the films; refuses them if that can have slowed the app."""
    found = {"others_percent": round(before.percent_since(), 1)}
    if bench.requests:
        found["slowest_answer_ms"] = slowest_answer(bench.requests, since)
        if found["slowest_answer_ms"] > ANSWER_MS:
            raise NotMeasured(f"the server took {found['slowest_answer_ms']:.0f} ms over an answer")
    elif found["others_percent"] > BUSY_PERCENT:
        raise NotMeasured(f"other programs used {found['others_percent']:.0f} % of the processor beside it")
    return found


def film_app(bench: Bench, app: str, number: int) -> dict[str, Path]:
    films = {
        "start": record(f"{number}-{app}-start", START_S, f"am start -n {bench.device.apps[app]} >/dev/null", bench.out)
    }
    if bench.title:
        x, y = bench.device.tile_spot
        films["title"] = record(f"{number}-{app}-title", TITLE_S, f"input swipe {x} {y} {x} {y} 80", bench.out)
    return films


def one_app(bench: Bench, app: str, number: int) -> dict:
    stop = "; ".join(f"am force-stop {part.split('/')[0]}" for part in bench.device.apps.values())
    shell(f"{stop}; input keyevent KEYCODE_HOME")
    time.sleep(2)
    if not bench.requests:
        wait_for_quiet()
    before, since = Usage.now(), time.time()
    films = film_app(bench, app, number)
    result = check_undisturbed(bench, before, since)
    shell(stop)
    for what, path in films.items():
        film = read(path)
        check_end(film, bench.out / f"{app}-{what}.npy")
        began = opening_frame(film) if what == "start" else tap_frame(film, bench.device.tile_spot, bench.device.screen)
        result[what] = measure(film, began)
    return result


def until_measured(bench: Bench, app: str, number: int) -> dict:
    for _ in range(TRIES):
        try:
            return one_app(bench, app, number)
        except NotMeasured as why:
            print(f"{number} {app}: again, {why}", flush=True)
    raise SystemExit(f"{app} could not be measured in {TRIES} tries")


def run(bench: Bench, rounds: int) -> list[dict]:
    """Every start is saved as it is measured, so a run that stopped goes on from there when given the same folder."""
    saved = bench.out / "times.json"
    rows = json.loads(saved.read_text()) if saved.exists() else []
    done = {(row["round"], row["app"]) for row in rows}
    apps = list(bench.device.apps)
    for number in range(rounds):
        order = apps if number % 2 == 0 else apps[::-1]
        for app in (app for app in order if (number, app) not in done):
            rows.append({"round": number, "app": app, **until_measured(bench, app, number)})
            saved.write_text(json.dumps(rows, indent=1))
            print(json.dumps(rows[-1]), flush=True)
    return rows


def summary(rows: list[dict]) -> None:
    for what, app, point in itertools.product(("start", "title"), ("flet", "rust"), ("first", "settled")):
        got = [row[what][point] for row in rows if row["app"] == app and what in row]
        if got:
            print(f"{what:6}{app:6}{point:9}median {statistics.median(got):.2f}  {sorted(got)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--only-start", action="store_true", help="time the start alone (for the signed-out screen)")
    parser.add_argument("--phone", help="the serial of a plugged-in Redmi Note 8 Pro, instead of the emulator")
    parser.add_argument("--requests", type=Path, help="serve.py's log, needed with --phone")
    args = parser.parse_args()
    if bool(args.phone) != bool(args.requests):
        parser.error("--phone and --requests go together")
    if args.phone:
        phone_setup.SERIAL = args.phone
    args.out.mkdir(parents=True, exist_ok=True)
    device = REDMI_NOTE_8_PRO if args.phone else BENCH_EMULATOR
    summary(run(Bench(device, args.out, not args.only_start, args.requests), args.rounds))


if __name__ == "__main__":
    main()
