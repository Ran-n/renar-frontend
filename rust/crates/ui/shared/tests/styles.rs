/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:56:32.643287
+ Revised: 	2026/12/25 03:01:19.395029
*/

//! The stylesheet runs on Chrome 83, the stock `WebView` of an Android 11 phone that never updated it. It drops a rule it
//! doesn't know, so one of these leaves a screen without its size or its spacing.

use std::fs;
use std::path::Path;

/// Newer than Chrome 83.
const NEWER: [&str; 12] = [
    "accent-color",
    "inset:",
    "inset-",
    "dvh",
    "svh",
    "lvh",
    "aspect-ratio",
    ":has(",
    ":is(",
    ":where(",
    "color-mix(",
    "@container",
];

/// The rules of every screen's stylesheet, without their comments.
fn rules() -> Vec<String> {
    let screens = Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("the ui folder");
    let crates = fs::read_dir(screens).expect("the ui folder");
    let sheets = crates.filter_map(|entry| {
        let sheet = entry.ok()?.path().join("src/styles.css");
        fs::read_to_string(sheet).ok()
    });
    let rules: Vec<_> = sheets.flat_map(|sheet| split(&sheet)).collect();
    assert!(rules.len() > 500, "only {} rules were found", rules.len());
    rules
}

fn split(sheet: &str) -> Vec<String> {
    let mut text = sheet.to_owned();
    while let Some(start) = text.find("/*") {
        let end = text[start..].find("*/").expect("a closed comment") + start + 2;
        text.replace_range(start..end, "");
    }
    text.split('}').map(str::to_owned).collect()
}

#[test]
fn nothing_is_newer_than_chrome_83() {
    for rule in rules() {
        for feature in NEWER {
            assert!(!rule.contains(feature), "{feature} in {rule}");
        }
    }
}

#[test]
fn a_flex_container_spaces_its_children_with_margins() {
    for rule in rules() {
        assert!(
            !(rule.contains("display: flex") && rule.contains("gap:")),
            "gap in a flex container (Chrome 84): {rule}"
        );
    }
}
