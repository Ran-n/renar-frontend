#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.509394
Revised: 2026/12/24 19:47:29.100152

A throwaway emulator to time both apps on: own AVD and port, no internet, the bench server as api.renar.app.

    python phone_setup.py up --ca <ca.pem>      makes the AVD, boots it and points api.renar.app at this PC
    python phone_setup.py down                  shuts it down and deletes the AVD

Every adb call names this emulator, so no other phone or emulator is ever touched. The trust and the address are
mounted over the system's files for this boot only.
"""

import argparse
import hashlib
import os
import subprocess
import time
from pathlib import Path

PORT = 5620
SERIAL = f"emulator-{PORT}"
AVD = "renar_bench"
IMAGE = "system-images;android-34;google_apis;x86_64"
SDK = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android" / "sdk")
ADB = SDK / "platform-tools" / "adb.exe"
BOOT_S = 240


def adb(*args: str, binary: bool = False, check: bool = True):
    env = {**os.environ, "MSYS_NO_PATHCONV": "1"}
    done = subprocess.run([str(ADB), "-s", SERIAL, *args], capture_output=True, check=False, env=env, timeout=180)
    if check and done.returncode:
        raise SystemExit(f"adb {' '.join(args)[:120]}: {(done.stderr or done.stdout).decode(errors='replace').strip()}")
    return done.stdout if binary else done.stdout.decode(errors="replace")


def shell(command: str, *, check: bool = True) -> str:
    return adb("shell", command, check=check)


def make_avd() -> None:
    manager = next((SDK / "cmdline-tools").glob("*/bin/avdmanager.bat"))
    listed = subprocess.run([str(SDK / "emulator" / "emulator.exe"), "-list-avds"], capture_output=True, text=True)
    if AVD in listed.stdout.split():
        return
    subprocess.run(
        [str(manager), "create", "avd", "-n", AVD, "-k", IMAGE, "-d", "pixel_7"],
        input="no\n",
        text=True,
        check=True,
        capture_output=True,
    )
    config = Path.home() / ".android" / "avd" / f"{AVD}.avd" / "config.ini"
    lines = [ln for ln in config.read_text().splitlines() if not ln.startswith(("hw.ramSize", "hw.cpu.ncore"))]
    config.write_text("\n".join([*lines, "hw.ramSize=2048", "hw.cpu.ncore=4"]) + "\n")


def boot(log: Path) -> None:
    flags = ("-no-window", "-no-audio", "-no-boot-anim", "-no-snapshot", "-gpu", "swiftshader_indirect")
    with log.open("w") as out:
        subprocess.Popen(
            [str(SDK / "emulator" / "emulator.exe"), "-avd", AVD, "-port", str(PORT), *flags],
            stdout=out,
            stderr=subprocess.STDOUT,
        )
    deadline = time.monotonic() + BOOT_S
    while shell("getprop sys.boot_completed", check=False).strip() != "1":
        if time.monotonic() > deadline:
            raise SystemExit(f"{AVD} did not boot in {BOOT_S} s; see {log}")
        time.sleep(3)


def subject_hash(pem: Path) -> str:
    """The name Android looks an authority up by: OpenSSL's old subject hash (MD5 of the subject's DER)."""
    from cryptography import x509

    subject = x509.load_pem_x509_certificate(pem.read_bytes()).subject.public_bytes()
    return f"{int.from_bytes(hashlib.md5(subject, usedforsecurity=False).digest()[:4], 'little'):08x}"


def trust(ca: Path) -> None:
    """The bench authority beside the system's own, for the system and for every app started from now on."""
    name = f"/data/local/tmp/cacerts/{subject_hash(ca)}.0"
    shell("rm -rf /data/local/tmp/cacerts; cp -r /apex/com.android.conscrypt/cacerts /data/local/tmp/cacerts")
    adb("push", str(ca), name)
    shell(
        "chown -R root:root /data/local/tmp/cacerts; chmod 755 /data/local/tmp/cacerts;"
        " chmod 644 /data/local/tmp/cacerts/*; chcon -R u:object_r:system_file:s0 /data/local/tmp/cacerts"
    )
    for place in ("/apex/com.android.conscrypt/cacerts", "/system/etc/security/cacerts"):
        shell(
            f"for p in 1 $(pidof zygote64) $(pidof zygote); do nsenter --mount=/proc/$p/ns/mnt --"
            f" mount --bind /data/local/tmp/cacerts {place}; done"
        )


def point_here(port: int) -> None:
    """api.renar.app is this PC, through adb; every other way out is closed."""
    shell(
        "printf '127.0.0.1 localhost\\n127.0.0.1 api.renar.app\\n' > /data/local/tmp/hosts;"
        " chcon u:object_r:system_file:s0 /data/local/tmp/hosts; chmod 644 /data/local/tmp/hosts"
    )
    shell("nsenter --mount=/proc/1/ns/mnt -- mount --bind /data/local/tmp/hosts /system/etc/hosts")
    adb("reverse", "tcp:443", f"tcp:{port}")
    for table in ("iptables", "ip6tables"):
        shell(f"{table} -I OUTPUT ! -o lo -j REJECT")


def up(ca: Path, port: int, log: Path) -> None:
    make_avd()
    boot(log)
    adb("root")
    time.sleep(3)
    adb("wait-for-device")
    point_here(port)
    trust(ca)
    shell(
        "settings put global hide_error_dialogs 1; svc power stayon true; settings put system pointer_location 1;"
        " settings put secure show_ime_with_hard_keyboard 0; wm dismiss-keyguard; cmd uimode night yes"
    )
    print(SERIAL, "ready;", shell("ping -c1 -W2 api.renar.app | head -1").strip())


def down() -> None:
    adb("emu", "kill", check=False)
    time.sleep(8)
    manager = next((SDK / "cmdline-tools").glob("*/bin/avdmanager.bat"))
    subprocess.run([str(manager), "delete", "avd", "-n", AVD], check=False, capture_output=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("up", "down"))
    parser.add_argument("--ca", type=Path)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--log", type=Path, default=Path("emulator.log"))
    args = parser.parse_args()
    up(args.ca, args.port, args.log) if args.action == "up" else down()


if __name__ == "__main__":
    main()
