#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/25 13:52:31.569133
Revised: 2026/12/28 05:34:29.275571

Uploads the release's per-CPU APKs to a Renar server, which is where every installed Flet copy (and any app asking
`GET /app-releases/latest`) looks for its update: `POST <ADMIN_PATH>/app-releases` with the platform
(`android-<abi>`), the version, the APK and the text of its `.minisig`, the statement the app checks before it offers
the update.

    python packaging/publish_backend.py [--dist <folder>] [--notes <text>]

The files are dist/renar-<version>-<abi>.apk with their .minisig, as packaging/android/release.py wrote them; nothing
is built or signed here, but every signature is checked again before anything is sent. The server is
RENAR_BUILD_API_URL, https only (plain http only to this computer).

The server's ADMIN_API_TOKEN and ADMIN_PATH differ per server and are secret, so they come from the system's
credential store, service `renar-backend-admin`, keyed by the server's host: `<host>:api_token`, `<host>:admin_path`,
and for a server behind Cloudflare Access `<host>:cf_access_client_id` and `<host>:cf_access_client_secret` (both or
neither). The admin path has no default: on a server that renamed it, `/admin` bans the caller.

The last step of a release: the server's own release is live by then, and the forges have this one. Phones install the
new app at once.
"""

import argparse
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx
import keyring
import stamps
from release_files import beside, verify

SERVICE = "renar-backend-admin"
ABIS = tuple(stamps.OFFSET)
TIMEOUT_SECONDS = 300
LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
# what Cloudflare Access answers a request it doesn't let through
ACCESS_BLOCKED = frozenset({302, 403})
APK_TYPE = "application/vnd.android.package-archive"
_log = logging.getLogger("packaging.publish_backend")


def server() -> str:
    """The server to publish to. Checked before any secret is read: the token only travels over https."""
    url = os.environ.get(stamps.API_URL_ENV, "").strip().rstrip("/")
    parts = urlparse(url)
    safe = parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in LOOPBACK)
    if not (safe and parts.hostname):
        raise SystemExit(
            f"{stamps.API_URL_ENV}={url!r} is not an https:// address; the admin token is only sent over https "
            "(plain http is allowed to 127.0.0.1, ::1 or localhost)"
        )
    return url


@dataclass(frozen=True)
class Admin:
    """How to reach a server's admin routes."""

    path: str
    token: str
    access_id: str | None = None
    access_secret: str | None = None

    @classmethod
    def of(cls, host: str) -> Admin:
        """The credentials kept for `host`; stops saying how to store what is missing."""
        token, path, access_id, access_secret = (
            (keyring.get_password(SERVICE, f"{host}:{name}") or "").strip()
            for name in ("api_token", "admin_path", "cf_access_client_id", "cf_access_client_secret")
        )
        path = "/" + path.strip("/")
        if not token or path == "/":
            raise SystemExit(
                f"publishing to {host} needs '{host}:api_token' and '{host}:admin_path' under the '{SERVICE}' "
                "service of the system's credential store (docs/development.md, 'Publish to the server')"
            )
        if bool(access_id) != bool(access_secret):
            raise SystemExit(f"store both cf_access_client_id and cf_access_client_secret for {host}, or neither")
        return cls(path, token, access_id or None, access_secret or None)

    def headers(self) -> dict[str, str]:
        """One upload's headers. Never logged."""
        headers = {"Authorization": f"Bearer {self.token}"}
        if self.access_id and self.access_secret:
            headers["CF-Access-Client-Id"] = self.access_id
            headers["CF-Access-Client-Secret"] = self.access_secret
        return headers


def release_files(dist: Path, version: str) -> dict[str, Path]:
    """Each ABI's APK in `dist`; stops when one or its signature is missing or wrong, before anything is uploaded."""
    files = {abi: dist / f"renar-{version}-{abi}.apk" for abi in ABIS}
    missing = [p.name for apk in files.values() for p in (apk, beside(apk, ".minisig")) if not p.is_file()]
    if missing:
        raise SystemExit(f"{dist} lacks {', '.join(missing)}: build and sign the release first")
    verify(list(files.values()))
    return files


def refusal(status: int, body: str) -> str | None:
    """Why the server's answer means the upload didn't go in; None when it did (201 new, 200 the same file again)."""
    if status in {200, 201}:
        return None
    if status == 401:
        return "the server refused the admin API token (HTTP 401)"
    if status == 409:
        return "this version is already published with other content: raise the version"
    if status in ACCESS_BLOCKED:
        return f"Cloudflare Access blocked the upload (HTTP {status}): store its service token"
    return f"the server answered HTTP {status}: {body}"


def upload(client: httpx.Client, url: str, admin: Admin, fields: dict[str, str], apk: Path) -> None:
    """One APK to the server; stops with the reason when it doesn't go in."""
    try:
        with apk.open("rb") as file:
            files = {"file": (apk.name, file, APK_TYPE)}
            response = client.post(url, data=fields, files=files, headers=admin.headers())
    except httpx.HTTPError as error:
        raise SystemExit(f"uploading {apk.name} failed: {error}") from error
    problem = refusal(response.status_code, response.text)
    if problem:
        raise SystemExit(f"{apk.name}: {problem}")
    _log.info("%s %s", "published" if response.status_code == 201 else "already published", apk.name)


def publish(dist: Path, notes: str | None) -> None:
    """Every ABI's APK of the workspace version to the server. Safe to run again: the same file is taken as done."""
    base = server()
    version = stamps.workspace_version()
    files = release_files(dist, version)
    admin = Admin.of(urlparse(base).netloc)
    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        for abi, apk in files.items():
            fields = {
                "platform": f"android-{abi}",
                "version": version,
                "signature": beside(apk, ".minisig").read_text(encoding="utf-8"),
            }
            if notes:
                fields["notes"] = notes
            upload(client, f"{base}{admin.path}/app-releases", admin, fields, apk)


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload the release's APKs to the Renar server.")
    parser.add_argument("--dist", type=Path, default=stamps.ROOT / "dist")
    parser.add_argument("--notes", help="the release notes the app shows")
    args = parser.parse_args()
    publish(args.dist, args.notes)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs every request's address
    main()
