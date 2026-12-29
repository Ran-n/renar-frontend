/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:19:06.550511
+ Revised: 	2026/12/29 18:00:33.892564
*/

//! Every theme paints what the Flet app paints (`flutter.json`, written by `scripts/themes.py`).

use std::collections::BTreeMap;

use renar_model_theme::{ACCENTS, BUILT_IN, BuiltIn, Custom, Hex, Look, Mode, ROLES};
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

/// Every built-in theme, and custom ones of every hue: with only their base colour, and with roles of their own that are
/// hard to read (a yellow on light, a dark blue on dark, a grey).
fn looks() -> Vec<(String, Look)> {
    let built_in = BUILT_IN
        .iter()
        .map(|theme| (theme.name.to_owned(), Look::from(theme)));
    let owns = [None, Some("#ffee00"), Some("#111144"), Some("#808080")];
    let modes = [Mode::Light, Mode::Dark].into_iter();
    let hues = modes.flat_map(|mode| (0..12_u8).map(move |hue| (mode, f64::from(hue) * 30.0)));
    let custom = hues.flat_map(|(mode, hue)| owns.map(|own| custom(mode, hue, own)));
    built_in.chain(custom).collect()
}

fn custom(mode: Mode, hue: f64, own: Option<&str>) -> (String, Look) {
    let roles = own.map(|own| ROLES.map(|role| (role.to_owned(), own.to_owned())));
    let theme = Custom {
        id: None,
        name: "Own".into(),
        mode,
        seed_color: Hex::of_hue(hue).to_string(),
        theme_colors: roles.into_iter().flatten().collect(),
        accents: BTreeMap::new(),
    };
    (
        format!("{mode:?}, hue {hue}, own {own:?}"),
        Look::from(&theme),
    )
}

/// The strengths the stylesheets fill a small mark with: a countdown, a rating or a pressed reaction, a percentage.
const STRENGTHS: [f64; 3] = [0.12, 0.14, 0.16];

/// The grounds of a mark filled with `fill`: on the page and on a card.
fn grounds(look: &Look, fill: Hex) -> impl Iterator<Item = Hex> {
    let surfaces = ["page", "surface_container_highest"].map(|name| look.get(name));
    let every = surfaces.map(|surface| STRENGTHS.map(|share| surface.mixed_with(fill, share)));
    every.into_iter().flatten()
}

#[test]
fn a_mark_s_text_reads_on_its_own_tint_in_every_theme() {
    for (name, look) in looks() {
        for role in ["primary", "secondary", "error", "on_surface_variant"] {
            let text = look.get(&format!("tinted_{role}"));
            for ground in grounds(&look, look.get(role)) {
                let contrast = text.contrast(ground);
                assert!(contrast >= 4.5, "{name}: {role} is {contrast:.2}");
            }
        }
    }
}

#[test]
fn a_reader_s_own_colour_reads_on_its_tint_in_every_theme() {
    let greys = ["#000000", "#808080", "#ffffff", "#ffee00", "#111144"];
    let own = greys.map(|colour| colour.parse::<Hex>().expect("a colour"));
    let own: Vec<_> = own
        .into_iter()
        .chain((0..12_u8).map(|hue| Hex::of_hue(f64::from(hue) * 30.0)))
        .collect();
    for (name, look) in looks() {
        for &colour in &own {
            for ground in grounds(&look, colour) {
                let contrast = look.tinted(colour).contrast(ground);
                assert!(contrast >= 4.5, "{name}: {colour} is {contrast:.2}");
            }
        }
    }
}

#[test]
fn plain_small_text_reads_on_the_page_and_on_a_card_in_every_theme() {
    let accents = ACCENTS.map(|accent| format!("text_{accent}"));
    let roles = ["text_primary", "text_error", "on_surface_variant"].map(str::to_owned);
    for (name, look) in looks() {
        for text in accents.iter().chain(&roles) {
            for surface in ["page", "surface_container_highest"] {
                let contrast = look.get(text).contrast(look.get(surface));
                assert!(
                    contrast >= 4.5,
                    "{name}: {text} on {surface} is {contrast:.2}"
                );
            }
        }
        for (text, fill) in [
            ("on_primary", "primary"),
            ("on_primary_container", "primary_container"),
            ("text_on_error", "error"),
        ] {
            let contrast = look.get(text).contrast(look.get(fill));
            assert!(contrast >= 4.5, "{name}: {text} on {fill} is {contrast:.2}");
        }
    }
}

#[test]
fn a_leak_s_purple_reads_on_a_seen_row_in_every_theme() {
    for (name, look) in looks() {
        let ground = look.get("page").mixed_with(look.get("primary"), 0.05);
        let contrast = look.purple_on_seen().contrast(ground);
        assert!(contrast >= 4.5, "{name}: {contrast:.2}");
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
fn a_theme_the_flet_app_saved_is_read_and_written_as_it_was() {
    let saved = r##"{"id":3,"label":"Sea","mode":"dark","seed_color":"#336699","accents":{"blue":"#0000ff"}}"##;
    let theme: Custom = serde_json::from_str(saved).expect("a theme");
    assert_eq!((theme.id, theme.name.as_str()), (Some(3), "Sea"));
    assert_eq!(serde_json::to_string(&theme).expect("plain data"), saved);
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
