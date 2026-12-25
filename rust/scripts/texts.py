#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 23:08:47.234097
Revised: 2026/12/25 15:43:17.588537

Writes the Rust app's language tables (crates/model/i18n) from the Flet app's (src/renar_frontend/i18n), which stay the
source while both apps exist, and from own_texts.json, which holds the texts only the Rust app has.

    python scripts/texts.py [--source <renar_frontend/i18n>]

`--check` writes nothing and fails when a table is out of date. Give the i18n folder of the main checkout as the source
when this branch's copy is behind it.
"""

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "crates" / "model" / "i18n" / "src"
NAMES = {"gl": "Galician", "pt": "Portuguese", "es": "Spanish", "eo": "Esperanto"}
OWN = json.loads((ROOT / "scripts" / "own_texts.json").read_text(encoding="utf-8"))
WRITTEN = "Written by `scripts/texts.py`: change the Flet app's table and run it again."


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def literal(text: str) -> str:
    text = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{text}"'


def pairs(name: str, doc: str, rows: list[tuple[str, str]]) -> str:
    lines = "".join(f"    ({literal(a)}, {literal(b)}),\n" for a, b in rows)
    return f"/// {doc}\npub static {name}: &[(&str, &str)] = &[\n{lines}];\n"


def locale(code: str, table: dict[str, str]) -> str:
    table = table | {english: texts[code] for english, texts in OWN.items()}
    rows = sorted(table.items(), key=lambda row: row[0].encode())  # as Rust compares them
    return f"//! {NAMES[code]}. {WRITTEN}\n\n" + pairs(code.upper(), "Sorted by the English wording.", rows)


def server_details(details) -> str:
    def pattern(compiled: re.Pattern) -> str:
        return ("(?s)" if compiled.flags & re.DOTALL else "") + compiled.pattern

    patterns = [(pattern(compiled), key) for compiled, key in details.SERVER_DETAIL_PATTERNS]
    aliases = "A technical detail, and the text shown for it."
    return (
        f"//! What the server's error details are shown as. {WRITTEN}\n\n"
        + pairs("ALIASES", aliases, list(details.SERVER_DETAIL_ALIASES.items()))
        + "\n"
        + pairs("PATTERNS", "A whole detail with values in it, and the text its named groups fill.", patterns)
    )


def formatted(source: str) -> str:
    command = ["rustfmt", "--edition", "2024", "--emit", "stdout"]
    done = subprocess.run(command, input=source, capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout


def split_header(text: str) -> tuple[str, str]:
    """A written file's header, which `metadata` keeps and this script doesn't know, and the rest."""
    header = re.match(r"/\*\n\+ Authors:.*?\*/\n\n", text, re.DOTALL)
    end = header.end() if header else 0
    return text[:end], text[end:]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT.parent / "src" / "renar_frontend" / "i18n")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    tables = load(args.source / "translations.py").TRANSLATIONS
    files = {OUT / "locales" / f"{code}.rs": locale(code, tables[code]) for code in NAMES}
    files[OUT / "server_details.rs"] = server_details(load(args.source / "server_details.py"))
    late = []
    for path, source in files.items():
        text = formatted(source)
        header, kept = split_header(path.read_text(encoding="utf-8") if path.exists() else "")
        if kept == text:
            continue
        late.append(path.name)
        if not args.check:
            path.write_text(header + text, encoding="utf-8", newline="\n")
    print("out of date:" if args.check else "written:", ", ".join(late) or "none")
    if args.check and late:
        sys.exit(1)


if __name__ == "__main__":
    main()
