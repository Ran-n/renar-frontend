#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 23:23:03.804934
Revised: 2026/12/29 16:29:21.318724

Writes what the app and the server send each other as Rust types (crates/model/api/src/wire.rs), from the schema the
backend publishes, and its routes (crates/platform/api/tests/routes.json), which the client's calls are tested against.
Nothing is copied by hand, so what the server gains or drops shows up here.

    uv run --project <renar-backend> python scripts/wire.py [--check]
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CRATES = Path(__file__).resolve().parents[1] / "crates"
WIRE = CRATES / "model" / "api" / "src" / "wire.rs"
ROUTES = CRATES / "platform" / "api" / "tests" / "routes.json"
# Routes for the server's own helpers, not the app.
NOT_THE_APP = ("/svc/",)
SWITCHED_OFF = (
    "TMDB_API_KEY", "TVDB_API_KEY", "PROD_TURNSTILE_SITE_KEY", "PROD_TURNSTILE_SECRET_KEY", "BREVO_API_KEY",
    "ADMIN_USERNAME", "ADMIN_PASSWORD_HASH", "ADMIN_PASSWORD", "ADMIN_TOTP_SECRET", "ADMIN_API_TOKEN",
    "CF_ACCESS_TEAM_DOMAIN", "CF_ACCESS_AUD",
)  # fmt: skip
# The names the app uses; every other type drops the schema's "Out".
NAMES = {
    "BadgesSeenOut": "BadgesMarked",
    "CatalogAdaptationOut": "Adaptation",
    "CatalogCastOut": "Cast",
    "CatalogCreditsOut": "Credits",
    "CatalogCrewOut": "Crew",
    "CatalogDetailsOut": "Details",
    "CatalogEpisodeOut": "Episode",
    "CatalogGuestStarOut": "GuestStar",
    "CatalogPersonOut": "Person",
    "CatalogResultOut": "Found",
    "CatalogSeasonSummaryOut": "Season",
    "CatalogType": "CatalogKind",
    "EpisodeListOut": "Watched",
    "EpisodeWatchOut": "WatchedEpisode",
    "LibraryEntryCreate": "NewEntry",
    "LibraryEntryOut": "Entry",
    "LibraryEntryUpdate": "EntryChange",
    "ListOut": "TitleList",
    "MediaType": "Kind",
    "PremiumStyleUpdate": "PremiumStyle",
    "TitleRatingOut": "Ratings",
    "UserCreate": "Registration",
    "UserOut": "User",
    "WatchStatus": "Status",
}
# The enums the schema writes inside a field.
FIELD_ENUMS = {("UsernameAvailability", "reason"): "NameProblem", ("DiaryEntryOut", "type"): "DiaryKind"}
# Enums a newer server may say more of, in fields that always have one: a word this app doesn't know is `Unknown`, which
# is in no list of choices, and the rest of the answer is read. The server refuses it if it ever comes back to it. In a
# field that may be empty it is none.
GROWS = ("AdaptationMatch", "CatalogType", "DiaryKind", "MediaType", "WatchStatus")
# Bodies where null clears a field and a missing one leaves it: Option<Option<_>>.
PATCHES = ("LibraryEntryUpdate", "PremiumStyleUpdate")
# Fields a server from before them doesn't send: optional here even where a newer one always has them, so that the whole
# answer isn't refused for lack of one.
LATE = {("MediaKeyOut", field) for field in ("entry_id", "status")} | {("UserOut", "shows_leaks")}
# Fields only the Rust server sends: the schema is the Python one's.
MOST_WATCHED = {"most_watched": {"type": "array", "items": {"type": "integer"}, "default": []}}
SHOWS_LEAKS = {"shows_leaks": {"type": "boolean", "default": False}}
RUST_SERVER = {
    "BadgeOut": MOST_WATCHED,
    "MyBadgeOut": MOST_WATCHED,
    "UserOut": SHOWS_LEAKS,
    "ProfileUpdate": SHOWS_LEAKS,
    "CatalogEpisodeOut": {"leaked_at": {"anyOf": [{"type": "string", "format": "date-time"}, {"type": "null"}]}},
    "LibraryEntryOut": {
        "next_air_date": {"anyOf": [{"type": "string", "format": "date"}, {"type": "null"}]},
        "next_leaked": {"type": "boolean", "default": False},
    },
}
# Fields named with a word Rust keeps for itself.
WORDS_OF_RUST = {"type": "kind", "match": "fit"}
BIG = re.compile(r"(^|_)ids?$|_bytes$")
PLAIN = {
    "integer": "i32", "number": "f64", "boolean": "bool", "string": "String", "email": "String",
    "date-time": "Timestamp", "date": "Date",
}  # fmt: skip
ZERO = ("", 0, False, [], {}, None)


def schema() -> dict:
    """The backend's published schema, with no server, database or key."""
    os.environ |= dict.fromkeys(SWITCHED_OFF, "")
    os.environ |= {"SECRET_KEY": "x" * 32, "ADMIN_PATH": "/admin", "MEDIA_DIR": tempfile.gettempdir()}
    os.environ["DATABASE_URL"] = "postgresql+psycopg://127.0.0.1:1/none"
    from renar_backend.main import app

    return app.openapi()


def named(node: object) -> set[str]:
    """The schemas `node` refers to."""
    if isinstance(node, list):
        return set().union(*map(named, node))
    if not isinstance(node, dict):
        return set()
    own = {node["$ref"].rsplit("/", 1)[-1]} if "$ref" in node else set()
    return own.union(*map(named, node.values()))


def with_inner(names: set[str], schemas: dict) -> set[str]:
    todo, found = set(names), set()
    while todo:
        found |= todo
        todo = set().union(*(named(schemas[name]) for name in todo)) - found
    return found


def variant(word: str) -> str:
    return "".join(part.capitalize() for part in word.split("_"))


def rust_name(name: str) -> str:
    return NAMES.get(name) or name.removesuffix("Out")


class Writer:
    def __init__(self, spec: dict) -> None:
        self.schemas = spec["components"]["schemas"]
        for name, fields in RUST_SERVER.items():
            self.schemas[name]["properties"] |= fields
        routes = [ops for path, ops in spec["paths"].items() if not path.startswith(NOT_THE_APP)]
        operations = [op for ops in routes for op in ops.values()]
        sent = set().union(*(named(op.get("requestBody", {})) for op in operations))
        got = set().union(*(named([r for code, r in op["responses"].items() if code[0] == "2"]) for op in operations))
        asked = set().union(*(named(op.get("parameters", [])) for op in operations))
        self.sent = {name for name in with_inner(sent, self.schemas) if not name.startswith("Body_")}
        self.used = self.sent | with_inner(got | asked, self.schemas)
        names = [rust_name(name) for name in self.used]
        if twice := sorted({name for name in names if names.count(name) > 1}):
            raise ValueError(f"two types would share a name, so give one another in NAMES: {twice}")
        self.inline: dict[str, list[str]] = {}

    def kind(self, owner: str, field: str, node: dict) -> str:
        """The Rust type of `node`, null aside."""
        if "$ref" in node:
            return rust_name(node["$ref"].rsplit("/", 1)[-1])
        if "enum" in node:
            name = FIELD_ENUMS[owner, field]
            self.inline[name] = node["enum"]
            return name
        shape = node.get("type")
        if shape == "array":
            return f"Vec<{self.kind(owner, field, node['items'])}>"
        if shape == "object":
            return self.map(owner, field, node.get("additionalProperties"))
        if shape == "integer" and BIG.search(field):
            return "i64"
        return PLAIN[node.get("format") or shape]

    def map(self, owner: str, field: str, value: object) -> str:
        if not isinstance(value, dict):
            return "BTreeMap<String, serde_json::Value>"
        inner, nullable = self.split(value)
        kind = self.kind(owner, field, inner)
        return f"BTreeMap<String, {f'Option<{kind}>' if nullable else kind}>"

    @staticmethod
    def split(node: dict) -> tuple[dict, bool]:
        """`node` without its null, and whether it had one."""
        options = [option for option in node.get("anyOf", [node]) if option.get("type") != "null"]
        if len(options) != 1:
            raise ValueError(f"more than one type: {node}")
        return options[0], "anyOf" in node

    def may_be_unknown(self, owner: str, field: str, node: dict) -> bool:
        """Whether an answer's optional `field` holds an enum with no word for one it doesn't know."""
        name = named(node)
        enum = "enum" in node or any("enum" in self.schemas[each] for each in name)
        return enum and node.get("type") != "array" and owner not in self.sent and not name & set(GROWS)

    def field(self, owner: str, field: str, node: dict) -> str:
        inner, nullable = self.split(node)
        kind = self.kind(owner, field, inner)
        required = field in self.schemas[owner].get("required", [])
        notes = [f'rename = "{field}"'] if field in WORDS_OF_RUST else []
        if owner in PATCHES:
            kind = f"Option<Option<{kind}>>"
            notes += ["default", 'skip_serializing_if = "Option::is_none"', 'deserialize_with = "sent"']
        elif nullable or (owner in self.sent and not required) or (owner, field) in LATE:
            kind = f"Option<{kind}>"
            if owner in self.sent:
                notes.append('skip_serializing_if = "Option::is_none"')
            elif self.may_be_unknown(owner, field, inner):
                notes += ["default", 'deserialize_with = "known"']
        elif not required and node.get("default") in ZERO:
            notes.append("default")
        serde = f"#[serde({', '.join(notes)})]\n" if notes else ""
        return f"{serde}pub {WORDS_OF_RUST.get(field, field)}: {kind},"

    def has_default(self, name: str) -> bool:
        """Whether every field has an empty value to start from."""
        schema = self.schemas[name]
        if "enum" in schema:
            return False
        needed = [] if name in PATCHES else [schema["properties"][field] for field in schema.get("required", [])]
        return all("enum" not in node and ("$ref" not in node or self.has_default(*named(node))) for node in needed)

    def struct(self, name: str) -> str:
        fields = "\n".join(self.field(name, field, node) for field, node in self.schemas[name]["properties"].items())
        default = "Default, " if self.has_default(name) else ""
        return f"""/// The server's `{name}`.
#[derive(Debug, Clone, {default}PartialEq, Serialize, Deserialize)]
pub struct {rust_name(name)} {{ {fields} }}
"""

    @staticmethod
    def enum(name: str, source: str, words: list[str]) -> str:
        grows = name in [NAMES.get(each, each) for each in GROWS]
        variants = "\n".join(f'#[serde(rename = "{word}")] {variant(word)},' for word in words)
        arms = "\n".join(f'Self::{variant(word)} => "{word}",' for word in words)
        if grows:
            variants += "\n/// One a newer server has.\n#[serde(other)] Unknown,"
            arms += '\nSelf::Unknown => "unknown",'
        every = ", ".join(f"Self::{variant(word)}" for word in words)
        return f"""/// {source}
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum {name} {{ {variants} }}

impl {name} {{
    /// All of them{" this app knows" if grows else ""}, in the server's order.
    pub const ALL: [Self; {len(words)}] = [{every}];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {{ match self {{ {arms} }} }}
}}
"""

    def source(self) -> str:
        parts = []
        for name in sorted(self.used, key=rust_name):
            words = self.schemas[name].get("enum")
            parts.append(self.enum(rust_name(name), f"The server's `{name}`.", words) if words else self.struct(name))
        parts += [self.enum(name, "A field's words.", words) for name, words in sorted(self.inline.items())]
        return HEAD + "\n".join(parts)


HEAD = """//! What the app and the server send each other. Written by `scripts/wire.py` from the backend's schema.
//! In a request a missing field is left to the server; in `EntryChange` and `PremiumStyle` `Some(None)` clears one.

#![expect(missing_docs, reason = "the names are the server's own")]
#![expect(clippy::struct_excessive_bools, reason = "the shapes are the server's own")]
#![expect(clippy::option_option, reason = "null, a value and not sent are three things")]

use std::collections::BTreeMap;

use jiff::Timestamp;
use jiff::civil::Date;
use serde::de::value::Error as Unread;
use serde::de::{DeserializeOwned, IntoDeserializer};
use serde::{Deserialize, Deserializer, Serialize};

/// Tells a field sent as null, `Some(None)`, from one that wasn't sent.
fn sent<'de, D: Deserializer<'de>, T: Deserialize<'de>>(field: D) -> Result<Option<Option<T>>, D::Error> {
    Option::deserialize(field).map(Some)
}

/// The word of a field that may be empty; one that a newer server has and this app doesn't is none.
fn known<'de, D: Deserializer<'de>, T: DeserializeOwned>(field: D) -> Result<Option<T>, D::Error> {
    let word: Option<String> = Option::deserialize(field)?;
    Ok(word.and_then(|word| T::deserialize(IntoDeserializer::<Unread>::into_deserializer(word)).ok()))
}

"""


def routes(spec: dict) -> str:
    """Every route the app may call, with what its query and its body may and must have."""
    found = []
    for path, operations in spec["paths"].items():
        if path.startswith(NOT_THE_APP):
            continue
        for method, operation in operations.items():
            query = [each for each in operation.get("parameters", []) if each["in"] == "query"]
            body = operation.get("requestBody", {}).get("content", {})
            shape = next((name for name in sorted(named(body)) if name in spec["components"]["schemas"]), None)
            fields = spec["components"]["schemas"][shape] if shape else {}
            found.append({
                "route": f"{method.upper()} {path}",
                "query": sorted(each["name"] for each in query),
                "query_needed": sorted(each["name"] for each in query if each.get("required")),
                "body": sorted(fields.get("properties", {})),
                "body_needed": sorted(fields.get("required", [])),
            })
    return json.dumps(found, indent=1) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    spec = schema()
    types = subprocess.run(
        ["rustfmt", "--edition", "2024", "--emit", "stdout"],
        input=Writer(spec).source(), capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout  # fmt: skip
    files = {WIRE: types, ROUTES: routes(spec)}
    late = [path for path, text in files.items() if not path.exists() or path.read_text(encoding="utf-8") != text]
    if not args.check:
        for path in late:
            path.write_text(files[path], encoding="utf-8", newline="\n")
    print("out of date:" if args.check else "written:", ", ".join(path.name for path in late) or "none")
    if args.check and late:
        sys.exit(1)


if __name__ == "__main__":
    main()
