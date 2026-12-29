#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/29 20:32:59.680958
Revised: 2026/12/29 21:51:38.629807

Serves a built site on this computer the way Cloudflare Pages does, with its headers, to try it before it is published.

    python packaging/web/serve.py <folder> [--port 8550]

Only the headers of `_headers` that apply to every page and to the root are followed, which is all the build writes.
"""

import argparse
import functools
import http.server
from pathlib import Path


def rules(folder: Path) -> dict[str, list[tuple[str, str]]]:
    found: dict[str, list[tuple[str, str]]] = {}
    path = ""
    for line in (folder / "_headers").read_text(encoding="utf-8").splitlines():
        if not line.startswith(" "):
            path = line.strip()
        elif ":" in line:
            name, value = line.split(":", 1)
            found.setdefault(path, []).append((name.strip(), value.strip()))
    return found


class Page(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".wasm": "application/wasm",
        ".js": "text/javascript",
    }

    def end_headers(self) -> None:
        found = rules(Path(self.directory))
        applies = found.get("/*", []) + (found.get("/", []) if self.path.split("?")[0] == "/" else [])
        for name, value in applies:
            self.send_header(name, value)
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve a built site.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--port", type=int, default=8550)
    args = parser.parse_args()
    handler = functools.partial(Page, directory=str(args.folder.resolve()))
    with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
