#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/29 20:32:59.653204
Revised: 2026/12/29 21:51:38.602144

Builds the web version and puts it beside the pages of renar.app, ready for Cloudflare Pages: a deploy replaces the
whole site, so the app and the pages always go out together.

    python packaging/web/build.py [--trial] [--out <folder>]

The site is dist/web/ (or `--out`): the app at its root, the legal pages, the address that lets Android open a title,
and the headers that allow the page to run only the app. Publish it with `npx wrangler pages deploy <folder>
--project-name renar-site --branch main`, once the server allows https://renar.app in CORS_ORIGINS.

`--trial` builds for the server in RENAR_BUILD_API_URL, which may be one on this computer, to try the page with
`packaging/web/serve.py`. It is never published.
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_env  # packaging/, found through the path above
import stamps

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "crates" / "app" / "renar"
LANDING = ROOT.parent / "landing"
CHANNEL = "web"
# the website's files that stay beside the app; its home page isn't published (BACKLOG B20)
KEPT = ("privacy", "terms", "es/privacy", "es/terms", ".well-known")
KEPT_FILES = ("assets/favicon.png", "assets/apple-touch-icon.png")
NOT_FOUND = """<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Renar</title>
<h1>404</h1>
<p><a href="/">Renar</a></p>
"""
_log = logging.getLogger("packaging.web")


def policy(server: str) -> str:
    """What the page may do: run the app's own program and nothing else, and ask `server` or another over https."""
    parts = urlsplit(server)
    # a trial also asks whatever port of this computer a test stands on
    remote = "https:" if parts.scheme == "https" else "http://127.0.0.1:* https:"
    return "; ".join((
        "default-src 'none'",
        # Dioxus runs the app's small scripts with `eval`
        "script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval'",
        "style-src 'self' 'unsafe-inline'",
        f"img-src 'self' data: blob: {remote}",
        f"connect-src 'self' {remote}",
        f"frame-src {remote}",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    ))


def headers(server: str) -> str:
    """Cloudflare's `_headers`: the app's pages only, as the legal pages have their own styles in the page."""
    return (
        "/\n"
        f"  Content-Security-Policy: {policy(server)}\n"
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: no-referrer\n"
        "  Strict-Transport-Security: max-age=31536000; includeSubDomains\n"
    )


def assemble(built: Path, out: Path, server: str) -> None:
    """Puts the built page `built` and the website's kept files in the new folder `out`."""
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(built, out)
    for name in KEPT:
        shutil.copytree(LANDING / name, out / name, dirs_exist_ok=True)
    for name in KEPT_FILES:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LANDING / name, out / name)
    # the site's root is the app now, no longer a way to the privacy policy
    redirects = (LANDING / "_redirects").read_text(encoding="utf-8").splitlines()
    kept = [line for line in redirects if line.split()[:1] != ["/"]]
    (out / "_redirects").write_text("\n".join(kept) + "\n", encoding="utf-8", newline="\n")
    # without it Cloudflare answers every unknown address with the app, and without the app's headers
    (out / "404.html").write_text(NOT_FOUND, encoding="utf-8", newline="\n")
    (out / "_headers").write_text(headers(server), encoding="utf-8", newline="\n")


def build(server: str, *, release: bool) -> Path:
    """dx's build for `server`; the folder it leaves the page in."""
    env = stamps.stamped(release_env.release_env() if release else dict(os.environ), server, CHANNEL, CHANNEL)
    del env["RENAR_RELEASE_TARGET"]  # no release file is its own: a page is updated by being loaded again
    subprocess.run([sys.executable, ROOT / "scripts" / "app_licenses.py", "--system", "web"], check=True)
    profile = "release" if release else "debug"
    target_dir = Path(env.get("CARGO_TARGET_DIR", ROOT / "target"))
    page = target_dir / "dx" / "renar-rust" / profile / "web" / "public"
    if page.exists():
        shutil.rmtree(page)  # dx leaves the files of earlier builds beside the new ones
    command = ["dx", "build", "--platform", "web"] + (["--release"] if release else [])
    _log.info("+ %s", " ".join(command))
    subprocess.run(command, cwd=APP, check=True, env=env)
    if not (page / "index.html").is_file():
        raise SystemExit(f"dx left no page in {page}")
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the web version.")
    parser.add_argument("--trial", action="store_true", help="for the server in RENAR_BUILD_API_URL, never published")
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "web")
    args = parser.parse_args()
    if args.trial:
        server = os.environ.get(stamps.API_URL_ENV, "").strip().rstrip("/")
        if not server:
            raise SystemExit(f"a trial needs {stamps.API_URL_ENV}")
    else:
        server = stamps.release_url(os.environ)
    release = server.startswith("https://")
    assemble(build(server, release=release), args.out, server)
    if release:
        for program in args.out.rglob("*.wasm"):
            release_env.scrub(program)
        release_env.check(args.out)
    sys.stdout.write(f"{args.out}\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main()
