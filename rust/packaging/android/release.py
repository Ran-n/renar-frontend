#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.332015
Revised: 2026/12/29 01:20:03.420373

Builds every Android release file in one command: an APK per CPU, the universal APK and the Google Play bundle, each
signed with the upload key, searched for build-machine paths, and given a BLAKE3 checksum; the APKs also get the
release signature.

    python packaging/android/release.py [--keystore <file>] [--key-alias <alias>] [--release-key <file.gpg>]
                                        [--expect-certificate <sha256>] [--trial]

Writes dist/renar-<version>-<abi>.apk and renar-<version>-universal.apk, each with its .b3 and .minisig, and
renar-<version>.aab with its .b3 only: the bundle goes to Google Play, never to a release page or an installed app.
The version is the workspace's (stamps.py), and the server is the production one. `--trial` is for trying the build: no
release signature, any https server in RENAR_BUILD_API_URL, any keystore, and a build number that can't update the
released app.

They install over the released app: the same id (`app.renar`), the upload key (signing.py) and build numbers that go
on from its own, major x 10000 + minor x 100 + patch, plus 2000 (arm64-v8a) or 4000 (x86_64) as
Flutter's split builds added them; the universal APK and the bundle take no offset, as its unsplit builds did.
The build stops when an APK comes out signed with a certificate that landing/.well-known/assetlinks.json doesn't name.
`--expect-certificate` (or RENAR_ANDROID_CERT_SHA256) takes the place of that file, and checks a trial too.

dx builds one CPU at a time into one Gradle project, writes build number 1 and signs nothing. So dx runs once per CPU
and channel, each `libmain.so` is kept aside, and Gradle then runs once per file with the libraries and the number it
needs. The bundle's libraries are built apart, for the channel `aab`: Google Play forbids an app to update itself, so
that copy must know it came from there, and its manifest must not ask to install apps.
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_env  # packaging/, found through the path above
import stamps
from activity import MANIFEST, clear_activity, install_activity
from build import ROOT, theme_window
from libraries import packed, refuse_unlisted
from links import plain, published_certificates
from ndk_link import newest_ndk
from play import asks_to_install, without_installs
from project import TRIPLES, Build, gradle, keep_library, set_version, stop_gradle, use_libraries
from release_files import finish, release_key, write_checksum
from signing import UploadKey, certificate, sign_apk, sign_bundle

APP = ROOT / "crates" / "app" / "renar"
DIST = ROOT / "dist"
APK, PLAY = "apk", "aab"  # the two channels the libraries are built for
CERTIFICATE_ENV = "RENAR_ANDROID_CERT_SHA256"
_log = logging.getLogger("packaging.android.release")


@dataclass(frozen=True)
class Artifact:
    """One release file: the CPUs it carries, and how Gradle makes it."""

    label: str  # an ABI, "universal" or "bundle"
    abis: tuple[str, ...]
    task: str  # assembleRelease or bundleRelease

    @property
    def channel(self) -> str:
        return PLAY if self.label == "bundle" else APK

    def name(self, version: str) -> str:
        if self.label == "bundle":
            return f"renar-{version}.aab"
        return f"renar-{version}-{self.label}.apk"

    def number(self, version: str) -> int:
        return stamps.build_number(version, self.label if self.label in stamps.OFFSET else None)


ARTIFACTS = (
    *(Artifact(abi, (abi,), "assembleRelease") for abi in TRIPLES),
    Artifact("universal", tuple(TRIPLES), "assembleRelease"),
    Artifact("bundle", tuple(TRIPLES), "bundleRelease"),
)


def build_libraries(build: Build, server: str) -> None:
    """dx's release build for each CPU and channel, each `libmain.so` kept in the stage (the next dx build writes the
    project again). The project's assets are emptied first: dx adds each build's files beside the last's."""
    shutil.rmtree(build.stage, ignore_errors=True)
    shutil.rmtree(build.project / "app" / "src" / "main" / "assets", ignore_errors=True)
    clear_activity(build.project)
    # the app shows every package's license; the list isn't in the repository
    subprocess.run([sys.executable, ROOT / "scripts" / "app_licenses.py"], check=True)
    for abi, triple in TRIPLES.items():
        command = ["dx", "build", "--platform", "android", "--release", "--target", triple]
        for channel, target in ((APK, f"android-{abi}"), (PLAY, "android-aab")):
            _log.info("+ %s (%s)", " ".join(command), channel)
            subprocess.run(command, cwd=APP, check=True, env=stamps.stamped(build.env, server, channel, target))
            keep_library(build, abi, channel)


def unsigned_file(build: Build, artifact: Artifact) -> Path:
    """Gradle's file for `artifact`. The bundle's manifest goes without the permission to install apps for that one
    run: the APKs built before and after it keep whatever the manifest says."""
    manifest = build.project / MANIFEST
    kept = manifest.read_text(encoding="utf-8")
    try:
        if artifact.channel == PLAY:
            manifest.write_text(without_installs(kept), encoding="utf-8")
        built = gradle(build, artifact.task)
    finally:
        manifest.write_text(kept, encoding="utf-8")
    if artifact.channel == PLAY and asks_to_install(built):
        raise SystemExit(f"{built}: the Google Play bundle asks to install apps, which Play refuses")
    return built


def make(build: Build, artifact: Artifact, key: UploadKey, server: str) -> Path:
    """One signed release file in dist/, for `server`."""
    use_libraries(build, artifact.abis, artifact.channel)
    number = artifact.number(build.version)
    set_version(build.project, number, build.version)
    unsigned = unsigned_file(build, artifact)
    release_env.check(unsigned)  # before it is signed: a leaked path never gets a signature
    release_env.check_server(unsigned, server)
    out = DIST / artifact.name(build.version)
    (sign_bundle if artifact.task == "bundleRelease" else sign_apk)(unsigned, out, key)
    _log.info("%s (build number %d)", out, number)
    return out


def expected_certificates(named: str | None, *, trial: bool) -> frozenset[str]:
    """What an APK may be signed with: the certificate that was named, else for a release the website's. None for a
    trial, which has a key of its own."""
    if named:
        return frozenset({plain(named)})
    return frozenset() if trial else published_certificates()


def check_certificate(apks: list[Path], expected: frozenset[str]) -> None:
    """Stops when an APK isn't signed with one of the `expected` certificates; without any, says which it is."""
    for apk in apks:
        found = certificate(apk)
        if expected and found not in expected:
            raise SystemExit(f"{apk.name} is signed with {found}, not the released app's {' or '.join(expected)}")
        _log.info("%s: certificate %s", apk.name, found)


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Android release files.")
    parser.add_argument("--keystore", type=Path, help="the upload keystore (default: RENAR_ANDROID_KEYSTORE_PATH)")
    parser.add_argument("--key-alias", help="the key's alias (default: RENAR_ANDROID_KEY_ALIAS)")
    parser.add_argument("--release-key", type=Path, help="the GPG-encrypted signing key (default: RENAR_RELEASE_KEY)")
    parser.add_argument("--expect-certificate", default=os.environ.get(CERTIFICATE_ENV), metavar="SHA256")
    parser.add_argument("--trial", action="store_true", help="no release signature, any server, key and build number")
    return parser.parse_args()


def main() -> None:
    args = arguments()
    build = Build.here()
    # everything that can stop the release is asked for before the long build
    server = (stamps.trial_url if args.trial else stamps.release_url)(build.env)
    if not args.trial:
        stamps.refuse_no_update(build.version)
    certificates = expected_certificates(args.expect_certificate, trial=args.trial)
    key = UploadKey.named(args.keystore, args.key_alias)
    signing_key = None if args.trial else release_key(args.release_key)
    newest_ndk()
    DIST.mkdir(exist_ok=True)
    try:
        build_libraries(build, server)
        theme_window(build.project)
        install_activity(build.project)
        refuse_unlisted(packed(build.project, build.env))
        made = [make(build, artifact, key, server) for artifact in ARTIFACTS]
    finally:
        stop_gradle(build)
        shutil.rmtree(build.stage, ignore_errors=True)  # a failed build leaves no half-filled stage behind
    apks = [path for path in made if path.suffix == ".apk"]
    check_certificate(apks, certificates)
    finish(apks, signing_key)
    for bundle in set(made) - set(apks):
        write_checksum(bundle)  # Google Play's file: it signs what it hands out, and no installed app fetches it
    for path in made:
        sys.stdout.write(f"{path}\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main()
