/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:19:06.550511
+ Revised: 	2026/12/24 23:19:06.550511
*/

//! Every theme paints what the Flet app paints (`flutter.json`, written by `scripts/themes.py`).

use std::collections::BTreeMap;

use renar_model_theme::{BUILT_IN, BuiltIn, Custom, Hex, Look, Mode};
use serde::Deserialize;

type Painted = BTreeMap<String, String>;

#[derive(Deserialize)]
struct Expected {
    built_in: BTreeMap<String, Painted>,
    custom: Vec<Made>,
}

#[derive(Deserialize)]
struct Made {
    spec: Custom,
    painted: Painted,
}

fn expected() -> Expected {
    serde_json::from_str(include_str!("flutter.json")).expect("themes.py wrote it")
}

/// The colours of `look` that differ from `painted`.
fn differences(look: &Look, painted: &Painted) -> Vec<String> {
    painted
        .iter()
        .filter(|(name, colour)| Ok(look.get(name)) != colour.parse::<Hex>())
        .map(|(name, colour)| format!("{name} is {}, not {colour}", look.get(name)))
        .collect()
}

#[test]
fn every_built_in_theme_paints_what_flutter_does() {
    let expected = expected().built_in;
    assert_eq!(expected.len(), BUILT_IN.len());
    for theme in BUILT_IN {
        let wrong = differences(&Look::from(theme), &expected[theme.name]);
        assert!(wrong.is_empty(), "{}: {wrong:#?}", theme.name);
    }
}

#[test]
fn every_custom_theme_paints_what_flutter_does() {
    for made in expected().custom {
        let wrong = differences(&Look::from(&made.spec), &made.painted);
        assert!(wrong.is_empty(), "{:?}: {wrong:#?}", made.spec);
    }
}

#[test]
fn a_damaged_custom_theme_is_painted_with_what_can_be_read() {
    let theme = Custom {
        id: None,
        name: "Damaged".into(),
        mode: Mode::Dark,
        seed_color: "not a colour".into(),
        theme_colors: [("primary".into(), "#12".into())].into(),
        accents: [("blue".into(), "#0000ff".into())].into(),
    };
    let look = Look::from(&theme);
    assert_eq!(look.get("accent_blue"), Hex([0, 0, 255]));
}

#[test]
fn a_theme_is_found_by_its_saved_name() {
    assert_eq!(BuiltIn::default_one().name, "gruvbox");
    assert!(!BuiltIn::default_one().premium);
    assert_eq!(
        BuiltIn::named("nord").map(|theme| theme.label),
        Some("Nord")
    );
    assert_eq!(BuiltIn::named("no_such_theme"), None);
}

#[test]
fn the_colours_become_css_variables() {
    let css = Look::from(BuiltIn::default_one()).css();
    assert!(css.contains("--on-surface: #ebdbb2;"), "{css}");
    assert!(css.contains("--page: #282828;"), "{css}");
}
