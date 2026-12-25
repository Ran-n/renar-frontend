/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.551586
+ Revised: 	2026/12/25 02:17:12.532127
*/

//! Every text a screen shows is one of the app's, so it has its words in every language.

use std::fs;
use std::path::{Path, PathBuf};

use renar_model_i18n::Lang;

/// What a text to translate follows in the screens' code.
const BEFORE: [&str; 5] = [".tr(\"", ".tr(r#\"", "label: \"", "Failed(\"", "Symbol, \""];

fn sources(folder: &Path, found: &mut Vec<PathBuf>) {
    for entry in fs::read_dir(folder).expect("a folder of the project") {
        let path = entry.expect("an entry").path();
        if path.is_dir() {
            sources(&path, found);
        } else if path.extension().is_some_and(|end| end == "rs") && !path.starts_with(tests()) {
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

/// Whether `text` reads as a sentence: neither the outline of a drawing (`M12 3`) nor a name with its number
/// (`TMDB {vote}`).
fn reads(text: &str) -> bool {
    let mut letters = text.chars();
    let capital = letters.next().is_some_and(char::is_uppercase);
    let drawn = letters
        .next()
        .is_some_and(|c| c.is_ascii_digit() || ".- ".contains(c));
    capital && text.contains(' ') && !drawn && !text.contains('{')
}

/// Literals that read as a sentence, wherever they are: one kept in a constant or an enum is translated later, and
/// easily forgotten. What the log and the programmer read starts in lower case.
fn sentences(code: &str) -> Vec<String> {
    let lines = code.lines().map(str::trim_start);
    let lines = lines.filter(|line| !line.starts_with("//") && !line.starts_with("reason"));
    let lines = lines.filter(|line| !line.contains("r#\""));
    lines
        .flat_map(|line| line.split('"').skip(1).step_by(2))
        .filter(|text| reads(text))
        .map(plain)
        .collect()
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
