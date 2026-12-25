/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.551586
+ Revised: 	2026/12/24 23:42:17.551586
*/

//! Every text a screen shows is one of the app's, so it has its words in every language.

use std::fs;
use std::path::{Path, PathBuf};

use renar_model_i18n::Lang;

/// What a text to translate follows in the screens' code.
const BEFORE: [&str; 4] = [".tr(\"", "label: \"", "Failed(\"", "Symbol, \""];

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

/// The texts in `code` that follow one of [`BEFORE`].
fn texts(code: &str) -> Vec<String> {
    let after = BEFORE.iter().flat_map(|before| code.split(before).skip(1));
    after
        .filter_map(|rest| rest.split_once('"'))
        .map(|(text, _)| text.replace("\\u{2026}", "…").replace("\\u{b7}", "·"))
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
        for text in texts(&code) {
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
