#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 23:19:06.341644
Revised: 2026/12/24 23:19:06.341644

Writes the Rust app's built-in themes (crates/model/theme/src/built_in.rs) from the Flet app's (branding/themes.py), and
the colours Flet and Flutter paint for them and for made-up custom themes (tests/flutter.json), which the Rust crate is
tested against.

    uv run --project <renar-frontend> python scripts/themes.py [--check] [--source <src/renar_frontend>]
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "crates" / "model" / "theme"
ACCENT_SEEDS = ("#000000", "#3366ff", "#ffcc00", "#ff0000", "#00aa00", "#888888", "#ffffff")
# Flutter's Colors.deepPurple, the only seed Flet names instead of giving its hex
NAMED_SEEDS = {"deeppurple": "#673ab7"}


class Flet:
    """The Flet app's theme code, and Flutter's seed colours as its tests derive them."""

    def __init__(self, source: Path) -> None:
        sys.path.insert(0, str(source))
        import flet
        from materialyoucolor.dynamiccolor.material_dynamic_colors import MaterialDynamicColors
        from materialyoucolor.hct import Hct
        from materialyoucolor.scheme.scheme_tonal_spot import SchemeTonalSpot

        from branding import name_contrast, themes

        self.themes, self.names, self.light = themes, name_contrast, flet.ThemeMode.LIGHT
        self.dynamic, self.hct, self.tonal = MaterialDynamicColors, Hct, SchemeTonalSpot

    def seeded(self, seed: str, light: bool, roles: list[str]) -> dict[str, str]:
        source = self.hct.from_int(0xFF000000 | int(seed.lstrip("#"), 16))
        scheme = self.tonal(source, not light, 0.0, spec_version="2021")
        return {role: f"#{getattr(self.dynamic, role).get_argb(scheme) & 0xFFFFFF:06x}" for role in roles}

    def explicit(self, scheme, roles: list[str]) -> dict[str, str]:
        return {role: getattr(scheme, role) for role in roles if scheme and getattr(scheme, role, None)}


ROLES = [
    *(f"{on}{role}{box}" for role in ("primary", "secondary", "tertiary", "error") for box in ("", "_container")
      for on in ("", "on_")),
    *("surface", "surface_dim", "surface_bright", "on_surface", "on_surface_variant", "outline", "outline_variant"),
    *(f"surface_container{level}" for level in ("", "_lowest", "_low", "_high", "_highest")),
    *("inverse_surface", "inverse_primary"),
]  # fmt: skip


def painted(flet: Flet, look: dict) -> dict[str, str]:
    """Every colour of `look` (light, page, roles, accents, text, banner), as the crate names it."""
    backdrop = flet.names.app_backdrop(look["light"])
    text, accents = look["text"], look["accents"]
    readable = {
        key: flet.names.readable_name_color(text.get(key) or colour, backdrop) for key, colour in accents.items()
    }
    return {
        "page": look["page"],
        **look["roles"],
        **{f"accent_{key}": colour for key, colour in accents.items()},
        **{f"text_{key}": colour for key, colour in readable.items()},
        **{f"text_{role}": text.get(role) or look["roles"][role] for role in ("primary", "error")},
        "banner": look["banner"][0],
        "on_banner": look["banner"][1],
    }


def built_in(flet: Flet, name: str) -> dict:
    spec = flet.themes.THEMES[name]
    theme, light = spec["theme"], spec["mode"] == flet.light
    seed = getattr(theme.color_scheme_seed, "value", theme.color_scheme_seed)
    seed = NAMED_SEEDS.get(seed, seed)
    explicit = flet.explicit(theme.color_scheme, ROLES)
    return {
        "name": name,
        "label": spec["label"],
        "light": light,
        "premium": spec["premium"],
        "page": flet.themes.built_in_background(spec),
        "seed": seed,
        "explicit": explicit,
        "roles": {**flet.seeded(seed, light, ROLES), **explicit},
        "accents": {key: flet.names.named_hex(spec["accents"][key]) for key in flet.themes.ACCENT_KEYS},
        "text": spec.get("text", {}),
        "banner": flet.themes._builtin_surface(name),
    }


def custom_specs() -> list[dict]:
    """Made-up custom themes: a seed alone, and one with colours of its own."""
    specs = [{"mode": mode, "seed_color": seed} for seed in ACCENT_SEEDS for mode in ("light", "dark")]
    own = {"primary": "#336699", "secondary": "#ffee00", "tertiary": "#123456", "error": "#aa0000"}
    for mode in ("light", "dark"):
        specs.append({"mode": mode, "seed_color": "#00aa88", "theme_colors": own, "accents": {"blue": "#0000ff"}})
        specs.append({"mode": mode, "seed_color": "#00aa88", "theme_colors": {"primary": "#fff"}})
    return [{"id": number, "name": f"Made up {number}", **spec} for number, spec in enumerate(specs, 1)]


def custom(flet: Flet, spec: dict) -> dict:
    themes, light = flet.themes, spec["mode"] == "light"
    theme = themes.build_theme_from_palette(spec)
    accents = {**themes.THEMES[themes.DEFAULT_THEME]["accents"], **spec.get("accents", {})}
    return {
        "light": light,
        "page": themes.SPLASH_BG_LIGHT if light else themes.SPLASH_BG_DARK,
        "roles": {**flet.seeded(spec["seed_color"], light, ROLES), **flet.explicit(theme.color_scheme, ROLES)},
        "accents": accents,
        "text": {role: shade for role, shade in themes._custom_text_shades(spec).items() if shade},
        "banner": themes._custom_surface(spec),
    }


def rust_pairs(pairs: dict[str, str]) -> str:
    return "&[" + ", ".join(f'("{key}", "{value}")' for key, value in pairs.items()) + "]"


def rust_theme(look: dict) -> str:
    return f"""BuiltIn {{
        name: "{look["name"]}", label: "{look["label"]}", light: {str(look["light"]).lower()},
        premium: {str(look["premium"]).lower()}, page: "{look["page"]}", seed: "{look["seed"]}",
        roles: {rust_pairs(look["explicit"])}, accents: {rust_pairs(look["accents"])}, text: {rust_pairs(look["text"])},
    }},"""


def rust_source(flet: Flet, looks: list[dict]) -> str:
    return f"""//! The built-in themes. Written by `scripts/themes.py`: change the Flet app's themes and run it again.

use crate::BuiltIn;

/// The hardest surface a light theme's text has to read on.
pub const BACKDROP_LIGHT: &str = "{flet.names.app_backdrop(True)}";
/// The hardest surface a dark theme's text has to read on.
pub const BACKDROP_DARK: &str = "{flet.names.app_backdrop(False)}";
/// The page of a light theme that names none, as every custom one.
pub const PAGE_LIGHT: &str = "{flet.themes.SPLASH_BG_LIGHT}";
/// The page of a dark theme that names none.
pub const PAGE_DARK: &str = "{flet.themes.SPLASH_BG_DARK}";

/// In the order the picker lists them; the first is the default.
pub static BUILT_IN: &[BuiltIn] = &[
    {" ".join(map(rust_theme, looks))}
];
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT.parent / "src" / "renar_frontend")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    flet = Flet(args.source)
    looks = [built_in(flet, name) for name in flet.themes.THEMES]
    specs = custom_specs()
    expected = {
        "built_in": {look["name"]: painted(flet, look) for look in looks},
        "custom": [{"spec": spec, "painted": painted(flet, custom(flet, spec))} for spec in specs],
    }
    source = subprocess.run(
        ["rustfmt", "--edition", "2024", "--emit", "stdout"],
        input=rust_source(flet, looks), capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout  # fmt: skip
    files = {
        CRATE / "src" / "built_in.rs": source,
        CRATE / "tests" / "flutter.json": json.dumps(expected, indent=1) + "\n",
    }
    late = [path for path, text in files.items() if not path.exists() or path.read_text(encoding="utf-8") != text]
    if not args.check:
        for path in late:
            path.write_text(files[path], encoding="utf-8", newline="\n")
    print("out of date:" if args.check else "written:", ", ".join(path.name for path in late) or "none")
    if args.check and late:
        sys.exit(1)


if __name__ == "__main__":
    main()
