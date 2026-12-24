#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:14.792735
Revised: 2026/12/24 09:41:14.792735

Runs the NDK's clang for dx on Windows.

dx passes the linker's arguments in a file with Windows paths, and clang drops their backslashes; this rewrites the
file with forward slashes first. Called by the link-*.cmd wrappers that .cargo/config.toml names.
"""

import os
import subprocess
import sys
from pathlib import Path


def newest_ndk() -> Path:
    named = os.environ.get("NDK_HOME") or os.environ.get("ANDROID_NDK_HOME")
    if named:
        return Path(named)
    sdk = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android" / "sdk")
    found = sorted((sdk / "ndk").iterdir(), key=lambda p: [int(n) for n in p.name.split(".")])
    if not found:
        raise SystemExit(f"no NDK under {sdk / 'ndk'}")
    return found[-1]


def rewritten(args_file: Path) -> Path:
    lines = [line for line in args_file.read_text(encoding="utf-8").splitlines() if line]
    out = args_file.with_suffix(args_file.suffix + ".fixed")
    quoted = ('"' + line.replace("\\", "/").replace('"', '\\"') + '"' for line in lines)
    out.write_text("\n".join(quoted), encoding="utf-8")
    return out


def main() -> int:
    target, *rest = sys.argv[1:]
    clang = newest_ndk() / "toolchains" / "llvm" / "prebuilt" / "windows-x86_64" / "bin" / "clang.exe"
    args = [f"@{rewritten(Path(a[1:]))}" if a.startswith("@") else a.replace("\\", "/") for a in rest]
    try:
        return subprocess.run([str(clang), f"--target={target}", *args], check=False).returncode
    finally:
        for arg in args:
            if arg.endswith(".fixed"):
                Path(arg[1:]).unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
