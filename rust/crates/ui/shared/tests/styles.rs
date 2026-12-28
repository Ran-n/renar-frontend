/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:56:32.643287
+ Revised: 	2026/12/28 12:19:21.337611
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

/// What a rule may paint with a colour made to fill: drawings without words, for which 3 to 1 is enough.
const DRAWINGS: [&str; 7] = [
    ".icon",
    ".auth-reminder-go",
    ".explore-add",
    ".home-watch-icon",
    ".home-corner",
    ".library-heart",
    ".watch-tally",
];
/// The colours made to fill. Each has another for text (`--text-*`, `--tinted-*`).
const FILLS: [&str; 6] = [
    "accent-",
    "primary)",
    "secondary)",
    "tertiary)",
    "error)",
    "on-error)",
];

#[test]
fn no_text_takes_its_colour_from_a_fill() {
    // `.stats-<colour>` and `.library-rings` hold an icon each; a banner's text is on a picture made dark
    let holders = [".stats-", ".library-rings", ".banner"];
    for rule in rules() {
        let Some((selector, body)) = rule.split_once('{') else {
            continue;
        };
        let is_drawing = DRAWINGS.iter().any(|drawing| selector.contains(drawing))
            || holders
                .iter()
                .any(|holder| selector.trim().starts_with(holder));
        let mut colours = body
            .split(';')
            .filter_map(|line| line.trim().strip_prefix("color: var(--"));
        let fill = colours.find(|name| FILLS.iter().any(|fill| name.starts_with(fill)));
        assert!(is_drawing || fill.is_none(), "{fill:?} in {rule}");
    }
}

/// A surface with a colour of its own is measured with the text made for it (model/theme/tests/looks.rs). What the page
/// around it happens to give may not read there: "Try again" under an error had the grey of the error, at 3.45 to 1.
#[test]
fn a_filled_surface_names_the_colour_of_its_text() {
    let rules = rules();
    let split = |rule: &str| {
        let (selector, body) = rule.split_once('{')?;
        Some((selector.trim().to_owned(), body.to_owned()))
    };
    let rules: Vec<_> = rules.iter().filter_map(|rule| split(rule)).collect();
    let mut checked = 0;
    // a press lasts a moment
    for (selector, body) in rules.iter().filter(|rule| !rule.0.contains(":active")) {
        for role in ["primary", "secondary", "tertiary", "error"] {
            if !body.contains(&format!("background: var(--{role}-container)")) {
                continue;
            }
            checked += 1;
            let text = format!(" color: var(--on-{role}-container)");
            let names_it = |(other, body): &(String, String)| {
                other.split(", ").any(|one| one == selector) && body.contains(&text)
            };
            assert!(rules.iter().any(names_it), "{selector} has no {text}");
        }
    }
    assert!(checked > 10, "only {checked} were checked");
}

#[test]
fn a_small_mark_of_a_grade_leaves_its_colours_to_the_band() {
    let rules = rules();
    for mark in [".explore-grade", ".stats-chip"] {
        let of_it: Vec<_> = rules.iter().filter(|rule| rule.contains(mark)).collect();
        assert!(!of_it.is_empty(), "{mark}");
        for rule in of_it {
            assert!(
                !rule.contains("color:") && !rule.contains("background"),
                "{rule}"
            );
        }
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

/// Every Rust file of the screens, as text.
fn every_source() -> Vec<String> {
    let screens = Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("the ui folder");
    let screens = fs::read_dir(screens).expect("the ui folder");
    let texts: Vec<_> = screens
        .flat_map(|screen| sources(&screen.expect("read").path().join("src")))
        .collect();
    assert!(texts.len() > 100, "only {} files were found", texts.len());
    texts
}

/// Fields whose signs have one direction in every language: a colour's six digits, a code that is pasted, a number.
const SIGNS_ONLY: [&str; 3] = [
    "maxlength: \"6\"",
    "\"themes-code\"",
    "inputmode: \"numeric\"",
];

/// A reader can write in Arabic or Hebrew in an app that speaks English: the browser finds the direction only for what
/// asks for it.
#[test]
fn what_readers_type_and_what_they_read_of_others_follows_its_own_direction() {
    let texts = every_source();
    let code = texts
        .iter()
        .map(|text| text.split("#[cfg(test)]").next().unwrap_or_default());
    let mut checked = 0;
    for text in code {
        for field in ["input {", "textarea {"]
            .iter()
            .flat_map(|field| text.split(field).skip(1))
        {
            let field = field.split("oninput").next().unwrap_or_default();
            let is_text = field.contains("r#type: \"text\"") || field.contains("rows:");
            if is_text && !SIGNS_ONLY.iter().any(|signs| field.contains(signs)) {
                checked += 1;
                assert!(field.contains("dir: \"auto\""), "{field}");
            }
        }
        for line in text.lines().filter(|line| shows_a_name(line)) {
            checked += 1;
            assert!(
                line.contains("dir: \"auto\"") || line.contains("bdi {"),
                "{line}"
            );
        }
    }
    assert!(checked > 30, "only {checked} were checked");
}

/// Whether `line` draws a whole text that came from a reader or the catalog: `b { {entry.title} }`.
fn shows_a_name(line: &str) -> bool {
    let fields = [
        ".title",
        ".text",
        ".name",
        ".overview",
        ".username",
        ".authors",
        ".role",
    ];
    let Some((_, drawn)) = line.trim_end().trim_end_matches(" }").rsplit_once(" {") else {
        return false;
    };
    let Some(drawn) = drawn.strip_suffix('}') else {
        return false;
    };
    let whole = drawn.strip_suffix(".clone()").unwrap_or(drawn);
    let is_ours = ["toast.", "state.", "shows.", "package."]
        .iter()
        .any(|ours| whole.starts_with(ours));
    !is_ours && !whole.contains(['(', ' ']) && fields.iter().any(|field| whole.ends_with(field))
}

/// Dioxus changes a `style` text by writing it whole and then putting back what the new one lacks. The browser can't
/// say what a `background` holding a theme's colour (`var(--…)`) was made of, so Dioxus puts back nothing, and every
/// second change leaves the element without its background. `background-color` and the like have no such parts.
#[test]
fn a_style_that_changes_names_each_property_whole() {
    let texts = every_source();
    for line in texts.iter().flat_map(|text| text.lines()) {
        for short in ["background: {", "border: {", "background: var("] {
            assert!(!line.contains(short), "{short} in {line}");
        }
    }
}
