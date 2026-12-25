/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.300736
+ Revised: 	2026/12/25 02:50:45.300736
*/

//! The colours a theme may have of its own, instead of the ones that come from its base.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_theme::{ACCENTS, BuiltIn, Look, ROLES};
use renar_ui_home::ColourPicker;
use renar_ui_shared::{Icon, Symbol, use_words};

use super::draft::{Draft, set};

/// Where each of [`ACCENTS`] shows, a text to translate.
pub const ACCENT_PARTS: [(Symbol, &str); 8] = [
    (Symbol::BookmarkAdd, "Planned"),
    (Symbol::PlayOutline, "In progress"),
    (Symbol::PauseCircle, "Paused"),
    (Symbol::CheckOutline, "Finished"),
    (Symbol::Cancel, "Dropped"),
    (Symbol::MedalOutline, "Medals & stats"),
    (Symbol::Insights, "Stats highlight"),
    (Symbol::Week, "Recent activity"),
];
/// The name of each of [`ROLES`], a text to translate.
const ROLE_PARTS: [(Symbol, &str); 4] = [
    (Symbol::One, "Primary"),
    (Symbol::Two, "Secondary"),
    (Symbol::Three, "Tertiary"),
    (Symbol::Problem, "Error"),
];

/// Material's own colours.
#[component]
pub fn Roles(draft: Draft, colours: Vec<String>) -> Element {
    let words = use_words();
    rsx! {
        details { class: "themes-part",
            summary {
                Icon { symbol: Symbol::Style, size: 16 }
                span {
                    strong { {words.tr("Theme colors (optional)")} }
                    small { {words.tr("Left unset, these come from the base color automatically.")} }
                }
                Icon { symbol: Symbol::Chevron, size: 20 }
            }
            for (role , (symbol , label)) in ROLES.into_iter().zip(ROLE_PARTS) {
                Colour { key: "{role}", name: role, symbol, label, of: draft.roles, colours: colours.clone() }
            }
        }
    }
}

/// The accents.
#[component]
pub fn Accents(draft: Draft, colours: Vec<String>) -> Element {
    let words = use_words();
    let default = use_hook(|| Look::from(BuiltIn::default_one()));
    let accents =
        ACCENTS.map(|accent| (accent, default.get(&format!("accent_{accent}")).to_string()));
    rsx! {
        details { class: "themes-part",
            summary {
                Icon { symbol: Symbol::Tune, size: 16 }
                span {
                    strong { {words.tr("Fine-tune colors (optional)")} }
                    small { {words.tr("Left unset, an accent falls back to the default theme's.")} }
                }
                Icon { symbol: Symbol::Chevron, size: 20 }
            }
            for ((accent , fallback) , (symbol , label)) in accents.into_iter().zip(ACCENT_PARTS) {
                Colour { key: "{accent}", name: accent, symbol, label, of: draft.accents, fallback, colours: colours.clone() }
            }
        }
    }
}

#[component]
fn Colour(
    name: &'static str,
    symbol: Symbol,
    label: &'static str,
    of: Signal<BTreeMap<String, String>>,
    /// What counts without one, if it is known.
    fallback: Option<String>,
    colours: Vec<String>,
) -> Element {
    let words = use_words();
    let current = of.read().get(name).cloned();
    rsx! {
        div { class: "themes-beside",
            Icon { symbol, size: 16 }
            // one that isn't known shows as an empty circle
            ColourPicker { name: words.tr(label), palette: colours, current,
                fallback: fallback.unwrap_or_else(|| "transparent".to_owned()),
                onpick: move |colour: Option<String>| set(of, name, colour),
            }
        }
    }
}
