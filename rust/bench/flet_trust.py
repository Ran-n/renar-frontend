#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.453754
Revised: 2026/12/24 09:41:10.453754

Makes the published Flet app on the throwaway emulator trust the bench certificate.

Flet's Python checks certificates against the list packed in its own `sitepackages.zip`; this adds the bench authority
to that list, in the app's private copy on the emulator (which must be rooted, as phone_setup.py leaves it). Every
other member keeps its bytes, order and compression, so the start is timed on the same archive.

    python flet_trust.py --ca <ca.pem> --work <folder>
"""

import argparse
import zipfile
from pathlib import Path

from phone_setup import adb, shell

ARCHIVE = "/data/data/app.renar/files/flet/sitepackages.zip"
BUNDLE = "certifi/cacert.pem"


def add_authority(source: Path, out: Path, ca: bytes) -> int:
    """`source` copied to `out` with `ca` in every certificate list; returns how many lists there were."""
    lists = 0
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(out, "w") as new:
        for member in old.infolist():
            data = old.read(member)
            if member.filename.endswith(BUNDLE):
                lists += 1
                data += b"\n" + ca
            new.writestr(member, data, compress_type=member.compress_type)
    return lists


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ca", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    shell("am force-stop app.renar")
    old, new = args.work / "site.zip", args.work / "site-new.zip"
    adb("pull", ARCHIVE, str(old))
    lists = add_authority(old, new, args.ca.read_bytes())
    if not lists:
        raise SystemExit(f"{ARCHIVE} holds no {BUNDLE}")
    adb("push", str(new), "/data/local/tmp/site.zip")
    # written into the existing file, so its owner and label stay
    shell(f"cat /data/local/tmp/site.zip > {ARCHIVE}; rm /data/local/tmp/site.zip")
    print(f"{lists} certificate list(s) extended; {old.stat().st_size} -> {new.stat().st_size} bytes")
    old.unlink()
    new.unlink()


if __name__ == "__main__":
    main()
