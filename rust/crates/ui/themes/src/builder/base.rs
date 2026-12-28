/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.216656
+ Revised: 	2026/12/28 16:33:09.064556
*/

//! The colour everything comes from, and whether the theme is dark or light.

use dioxus::prelude::*;
use renar_model_theme::{Hex, Mode};
use renar_ui_shared::{Icon, Symbol, use_words};

use super::draft::Draft;
use crate::picker::{HexField, Swatch, Typed};

/// How many hues are offered.
const HUES: u32 = 16;

/// The colour and the mode.
#[component]
pub fn Base(draft: Draft, colours: Vec<String>) -> Element {
    let words = use_words();
    let hues: Vec<_> = (0..HUES)
        .map(|hue| Hex::of_hue(f64::from(hue) * 360.0 / f64::from(HUES)).to_string())
        .collect();
    rsx! {
        section { class: "themes-part",
            h3 { Icon { symbol: Symbol::PaletteOutline, size: 16 } {words.tr("Base color")} }
            p { class: "dim", {words.tr("Sets the whole look: every other color in the app is derived from this one.")} }
            div { class: "themes-modes",
                ModeButton { draft, mode: Mode::Dark }
                ModeButton { draft, mode: Mode::Light }
            }
            hr {}
            Seed { draft }
            small { {words.tr("Quick picks")} }
            Offered { draft, name: words.tr("Quick picks"), colours, size: 32 }
            small { {words.tr("More colors")} }
            Offered { draft, name: words.tr("More colors"), colours: hues, size: 24 }
        }
    }
}

#[component]
fn ModeButton(draft: Draft, mode: Mode) -> Element {
    let words = use_words();
    let mut picked = draft.mode;
    let is_on = picked() == mode;
    let (symbol, label) = match mode {
        Mode::Dark => (Symbol::Moon, words.tr("Dark")),
        Mode::Light => (Symbol::Sun, words.tr("Light")),
    };
    rsx! {
        button { class: if is_on { "themes-on" }, r#type: "button", aria_pressed: is_on, onclick: move |_| picked.set(mode),
            Icon { symbol, size: 16 }
            {label}
        }
    }
}

/// The colour now, and its digits. They follow a colour picked below; a colour typed here counts at once.
#[component]
fn Seed(draft: Draft) -> Element {
    let words = use_words();
    let (mut seed, mut mistyped) = (draft.seed, draft.mistyped);
    rsx! {
        div { class: "themes-row themes-seed",
            i { style: "background-color: {seed};" }
            // what was typed is in the field already: only a colour from elsewhere needs a new one
            for round in [(draft.picks)()] {
                HexField { key: "{round}", start: seed.peek().clone(), label: words.tr("Or enter a custom hex color"),
                    onedit: move |typed: Typed| {
                        mistyped.set(typed == Typed::Wrong);
                        if let Typed::Colour(colour) = typed {
                            seed.set(colour);
                        }
                    },
                }
            }
        }
    }
}

#[component]
fn Offered(draft: Draft, name: String, colours: Vec<String>, size: u32) -> Element {
    let now = (draft.seed)();
    rsx! {
        div { class: if size < 32 { "themes-swatches themes-small" } else { "themes-swatches" }, role: "group", aria_label: name,
            for colour in colours {
                Swatch { key: "{colour}", selected: now.eq_ignore_ascii_case(&colour), colour, size,
                    onpick: move |colour: Option<String>| {
                        if let Some(colour) = colour {
                            draft.pick_seed(colour);
                        }
                    },
                }
            }
        }
    }
}
