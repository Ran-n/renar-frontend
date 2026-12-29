#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.473469
Revised: 2026/12/29 02:11:30.575051

Signing Android release files with the upload key, the one every released APK carries, so Android installs a new one
as an update.

The key is named the way the Flet build named it, so the same setup signs both apps:

    RENAR_ANDROID_KEYSTORE_PATH       the keystore file (or --keystore)
    RENAR_ANDROID_KEY_ALIAS           the key's alias in it (or --key-alias)
    RENAR_ANDROID_KEYSTORE_PASSWORD   the keystore's password
    RENAR_ANDROID_KEY_PASSWORD        the key's password

The passwords come from the environment only and reach the signers through it, never a command line or a file.
"""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

STORE_ENV = "RENAR_ANDROID_KEYSTORE_PATH"
ALIAS_ENV = "RENAR_ANDROID_KEY_ALIAS"
STORE_PASSWORD_ENV = "RENAR_ANDROID_KEYSTORE_PASSWORD"  # the variable's name, not a password
KEY_PASSWORD_ENV = "RENAR_ANDROID_KEY_PASSWORD"  # the variable's name, not a password


def sdk() -> Path:
    """The Android SDK's folder."""
    return Path(os.environ.get("ANDROID_HOME") or Path.home() / "Android" / "sdk")


@dataclass(frozen=True)
class UploadKey:
    """Where the upload key is. The passwords stay in the environment."""

    store: Path
    alias: str

    @classmethod
    def named(cls, store: Path | None, alias: str | None) -> UploadKey:
        """The key from the arguments, else the environment; stops naming everything that is missing."""
        store = store or (Path(os.environ[STORE_ENV]) if os.environ.get(STORE_ENV) else None)
        alias = alias or os.environ.get(ALIAS_ENV)
        missing = [name for name, value in ((STORE_ENV, store), (ALIAS_ENV, alias)) if not value]
        missing += [name for name in (STORE_PASSWORD_ENV, KEY_PASSWORD_ENV) if not os.environ.get(name)]
        if missing:
            raise SystemExit(
                f"release signing needs {', '.join(missing)}: an APK signed with another key can't update "
                "an installed Renar"
            )
        if not store.is_file():
            raise SystemExit(f"{STORE_ENV}: {store} is not a file")
        return cls(store, alias)


def version_key(name: str) -> tuple[int, ...]:
    """A folder name's numbers in order, so 36.1.0 is newer than 9.0.8."""
    return tuple(int(number) for number in re.findall(r"\d+", name))


def build_tools() -> Path:
    """The newest build-tools folder."""
    root = sdk() / "build-tools"
    folders = [p for p in root.iterdir() if p.is_dir()] if root.is_dir() else []
    if not folders:
        raise SystemExit(f"no build-tools under {root}: install the Android SDK's build-tools")
    return max(folders, key=lambda p: version_key(p.name))


def tool(name: str, ending: str) -> str:
    """A build tool's file name: `ending` is only there on Windows."""
    return name + ending if os.name == "nt" else name


def sign_apk(unsigned: Path, out: Path, key: UploadKey) -> None:
    """`unsigned` aligned and signed into `out`."""
    tools = build_tools()
    aligned = unsigned.with_name("aligned.apk")
    command = [str(tools / tool("apksigner", ".bat")), "sign", "--ks", str(key.store), "--ks-key-alias", key.alias]
    command += ["--ks-pass", f"env:{STORE_PASSWORD_ENV}", "--key-pass", f"env:{KEY_PASSWORD_ENV}"]
    # no v4 signature: its .idsig file serves only incremental adb installs, and a release ships the APK alone
    command += ["--v4-signing-enabled", "false", "--out", str(out), str(aligned)]
    try:
        subprocess.run(
            [str(tools / tool("zipalign", ".exe")), "-f", "-p", "4", str(unsigned), str(aligned)], check=True
        )
        subprocess.run(command, check=True)
    finally:
        aligned.unlink(missing_ok=True)  # a failed align or signature leaves no stray file in the build folder


def sign_bundle(unsigned: Path, out: Path, key: UploadKey) -> None:
    """An AAB is JAR-signed (apksigner can't sign one), as Google Play expects of an upload. It gets its release name
    only once signed, so a failure leaves no unsigned file that looks like a release."""
    signed = unsigned.with_name("signed.aab")
    command = ["jarsigner", "-keystore", str(key.store), "-storepass:env", STORE_PASSWORD_ENV]
    command += ["-keypass:env", KEY_PASSWORD_ENV, "-sigalg", "SHA256withRSA", "-digestalg", "SHA-256"]
    command += [str(signed), key.alias]
    try:
        shutil.copyfile(unsigned, signed)  # a failed copy leaves no partial file either
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        shutil.move(signed, out)
    finally:
        signed.unlink(missing_ok=True)


def certificate(apk: Path) -> str:
    """The SHA-256 of the certificate `apk` is signed with, as apksigner prints it."""
    command = [str(build_tools() / tool("apksigner", ".bat")), "verify", "--print-certs", str(apk)]
    printed = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    return signer(printed, apk)


def signer(printed: str, apk: Path) -> str:
    """The one certificate in what apksigner `printed` of `apk`: "Signer #1 certificate …" up to build tools 36, and one
    line for each signature scheme ("V3.0 Signer: certificate …") since 37."""
    line = r"^(?:Signer #\d+|V\d\S* Signer(?: #\d+)?:?) certificate SHA-256 digest: ([0-9a-f]{64})\s*$"
    found = set(re.findall(line, printed, re.MULTILINE))
    if len(found) != 1:
        raise SystemExit(f"{apk}: apksigner named {'several signers' if found else 'no signer'}")
    return found.pop()
