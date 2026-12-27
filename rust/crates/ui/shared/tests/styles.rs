/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:56:32.643287
+ Revised: 	2026/12/27 05:31:35.928892
*/

//! The stylesheet runs on Chrome 83, the stock `WebView` of an Android 11 phone that never updated it. It drops a rule it
//! doesn't know, so one of these leaves a screen without its size or its spacing.

use std::fs;
use std::path::Path;

use renar_model_theme::Hex;
use renar_ui_shared::grade_band;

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

/// The colour `rule` gives `property`.
fn colour(rule: &str, property: &str) -> Hex {
    let (_, value) = rule.split_once(property).expect("the property");
    let value = value.trim_start().get(..7).expect("a colour");
    value.parse().expect("a colour")
}

#[test]
fn a_grade_reads_on_the_colour_of_its_band() {
    let rules = rules();
    for grade in [24, 49, 59, 69, 79, 89, 98, 99, 100] {
        let name = format!(".grade-{} {{", grade_band(grade));
        let rule = rules.iter().find(|rule| rule.contains(&name));
        let rule = rule.expect("the band's rule");
        let (ground, text) = (
            colour(rule, "{ background-color:"),
            colour(rule, "; color:"),
        );
        assert!(text.contrast(ground) >= 4.5, "{grade}: {text} on {ground}");
    }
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

/// Every Rust file under `folder`, as text.
fn sources(folder: &Path) -> Vec<String> {
    let files = fs::read_dir(folder).expect("a folder");
    files
        .map(|file| file.expect("read").path())
        .flat_map(|path| {
            if path.is_dir() {
                sources(&path)
            } else if path.extension().is_some_and(|kind| kind == "rs") {
                vec![fs::read_to_string(path).expect("text")]
            } else {
                Vec::new()
            }
        })
        .collect()
}

/// Dioxus changes a `style` text by writing it whole and then putting back what the new one lacks. The browser can't
/// say what a `background` holding a theme's colour (`var(--…)`) was made of, so Dioxus puts back nothing, and every
/// second change leaves the element without its background. `background-color` and the like have no such parts.
#[test]
fn a_style_that_changes_names_each_property_whole() {
    let screens = Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("the ui folder");
    let screens = fs::read_dir(screens).expect("the ui folder");
    let texts: Vec<_> = screens
        .flat_map(|screen| sources(&screen.expect("read").path().join("src")))
        .collect();
    assert!(texts.len() > 100, "only {} files were found", texts.len());
    for line in texts.iter().flat_map(|text| text.lines()) {
        for short in ["background: {", "border: {", "background: var("] {
            assert!(!line.contains(short), "{short} in {line}");
        }
    }
}
