/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.551586
+ Revised: 	2026/12/25 03:01:19.356242
*/

//! Every text a screen shows is one of the app's, so it has its words in every language.

use std::fs;
use std::path::{Path, PathBuf};

use renar_model_i18n::Lang;

/// What a text of one word to translate follows in the screens' code.
const BEFORE: [&str; 4] = [".tr(\"", "label: \"", "Failed(\"", "Symbol, \""];
/// The made-up titles of the previews, and the catalog's own words, which the app reads and never shows.
const NOT_OURS: [&str; 5] = [
    "Breaking Bad",
    "Say My Name",
    "Better Call Saul",
    "Returning Series",
    "In Production",
];

fn sources(folder: &Path, found: &mut Vec<PathBuf>) {
    for entry in fs::read_dir(folder).expect("a folder of the project") {
        let path = entry.expect("an entry").path();
        if path.is_dir() {
            sources(&path, found);
        } else if path.extension().is_some_and(|end| end == "rs")
            && !path.starts_with(tests())
            && !path.ends_with("testing.rs")
        {
            found.push(path);
        }
    }
}

fn tests() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("tests")
}

/// The code before its tests, whose texts nobody reads.
fn shown(code: &str) -> &str {
    code.split("#[cfg(test)]").next().unwrap_or_default()
}

fn plain(text: &str) -> String {
    text.replace("\\u{2026}", "…").replace("\\u{b7}", "·")
}

/// The texts in `code` that follow one of [`BEFORE`].
fn texts(code: &str) -> Vec<String> {
    let after = BEFORE.iter().flat_map(|before| code.split(before).skip(1));
    after
        .filter_map(|rest| rest.split_once('"'))
        .map(|(text, _)| plain(text))
        .filter(|text| !text.starts_with('{'))
        .collect()
}

/// Every literal in `code`, whole: raw ones, and those with quotes of their own.
fn literals(code: &str) -> Vec<String> {
    let mut found = Vec::new();
    let mut rest = code;
    while let Some(at) = rest.find(['"', '/']) {
        let (before, here) = rest.split_at(at);
        let end = if here.starts_with("//") {
            here.find('\n').unwrap_or(here.len())
        } else if here.starts_with('"') && before.ends_with("r#") {
            let end = here.find("\"#").expect("the end of a raw text");
            found.push(here[1..end].to_owned());
            end + 2
        } else if here.starts_with('"') && !before.ends_with('\'') {
            let end = closing(here);
            found.push(plain(&here[1..end]).replace("\\\"", "\""));
            end + 1
        } else {
            1
        };
        rest = &here[end..];
    }
    found
}

/// Where the literal that opens `code` ends.
fn closing(code: &str) -> usize {
    let mut is_escaped = false;
    let end = code.char_indices().skip(1).find(|(_, letter)| {
        let ends = *letter == '"' && !is_escaped;
        is_escaped = *letter == '\\' && !is_escaped;
        ends
    });
    end.expect("the end of a text").0
}

/// Whether `text` reads as a sentence: neither the outline of a drawing (`M12 3`) nor a name with its number
/// (`TMDB {vote}`). What the log and the programmer read starts in lower case.
fn reads(text: &str) -> bool {
    let mut letters = text.chars();
    let capital = letters.next().is_some_and(char::is_uppercase);
    let drawn = letters
        .next()
        .is_some_and(|c| c.is_ascii_digit() || ".- ".contains(c));
    let outside: String = text
        .split('{')
        .map(|part| part.split('}').next_back().unwrap_or_default())
        .collect();
    let is_a_name = text.contains('{') && outside.split_whitespace().count() < 2;
    capital && text.contains(' ') && !drawn && !is_a_name && !NOT_OURS.contains(&text)
}

/// Literals that read as a sentence, wherever they are: one kept in a constant or an enum is translated later, and
/// easily forgotten.
fn sentences(code: &str) -> Vec<String> {
    let mut found = literals(code);
    found.retain(|text| reads(text));
    found
}

#[test]
fn every_text_on_a_screen_has_its_translations() {
    let mut files = Vec::new();
    let screens = Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("the ui folder");
    sources(screens, &mut files);
    let known = Lang::Galician.table();
    let mut checked = 0;
    for file in files {
        let code = fs::read_to_string(&file).expect("a source file");
        let code = shown(&code);
        for text in texts(code).into_iter().chain(sentences(code)) {
            checked += 1;
            assert!(
                known.iter().any(|(english, _)| *english == text),
                "{text:?} in {} is in no language table",
                file.display()
            );
        }
    }
    assert!(checked > 20, "only {checked} texts were found");
}
