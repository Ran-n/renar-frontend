/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.506807
+ Revised: 	2026/12/25 15:42:57.555725
*/

//! A theme at a glance.

use dioxus::prelude::*;
use renar_model_theme::{ACCENTS, Custom, Mode};
use renar_ui_shared::{Icon, Symbol};

/// How many of its accents fit.
const ACCENTS_SHOWN: usize = 4;

/// The icon of a theme's `mode`.
pub const fn symbol(mode: Mode) -> Symbol {
    match mode {
        Mode::Light => Symbol::Sun,
        Mode::Dark => Symbol::Moon,
    }
}

/// The theme's main colour, some of its accents, and whether it is light or dark.
#[component]
pub fn Fingerprint(theme: Custom) -> Element {
    let accents = ACCENTS
        .iter()
        .filter_map(|name| Some((*name, theme.accents.get(*name)?.clone())))
        .take(ACCENTS_SHOWN);
    let class = match theme.mode {
        Mode::Light => "profile-sun",
        Mode::Dark => "profile-moon",
    };
    rsx! {
        span { class: "themes-print", style: "background-color: {theme.seed_color};",
            span { class: "themes-dots",
                for (name , colour) in accents {
                    i { key: "{name}", style: "background-color: {colour};" }
                }
            }
            span { class: "themes-mode {class}", Icon { symbol: symbol(theme.mode), size: 11 } }
        }
    }
}
