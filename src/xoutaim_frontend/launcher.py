#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/07 13:25:31.788958
Revised: 2026/07/07 13:25:31.788958

`uv run app` / `uv run web` — starts `flet run` on the port from .env.

The flet CLI only takes the port via -p/--port (it ignores
FLET_SERVER_PORT and pyproject, and picks a random free port
without the flag), so this entry point bridges
XOUTAIM_FRONTEND_PORT -> --port. Extra flet run args pass
through, e.g.: uv run app --web
"""

import os
import sys

from dotenv import find_dotenv, load_dotenv

DEFAULT_PORT = "8550"


def main() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    args = sys.argv[1:]
    if "--port" not in args and "-p" not in args:
        args = ["--port", os.environ.get("XOUTAIM_FRONTEND_PORT", DEFAULT_PORT), *args]
    sys.argv = ["flet", "run", *args]
    from flet.cli import main as flet_main

    flet_main()


def web() -> None:
    if "--web" not in sys.argv[1:]:
        sys.argv.insert(1, "--web")
    main()
