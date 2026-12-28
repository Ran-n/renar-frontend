/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.335297
+ Revised: 	2026/12/28 07:30:17.028463
*/

//! How the app would look in the theme being built.

use dioxus::prelude::*;
use renar_model_theme::{ACCENTS, Look};
use renar_ui_shared::use_words;

use super::draft::Draft;
use super::extra::ACCENT_PARTS;

/// A piece of the app painted in the theme.
#[component]
pub fn Preview(draft: Draft) -> Element {
    let words = use_words();
    let look = use_memo(move || Look::from(&draft.theme()));
    let name = draft.name.read().clone();
    let name = if name.is_empty() {
        words.tr("Preview").to_owned()
    } else {
        name
    };
    rsx! {
        // the theme's variables, for what is inside only
        section { class: "themes-preview", style: look.read().css(),
            div { class: "themes-row", i { class: "themes-point" } strong { dir: "auto", {name} } }
            p { class: "dim", {words.tr("Sample text on this theme.")} }
            div { class: "themes-row",
                span { class: "themes-first", {words.tr("Primary")} }
                span { class: "themes-second", {words.tr("Secondary")} }
            }
            hr {}
            small { {words.tr("Library status colors")} }
            div { class: "themes-cards",
                for (accent , (_ , label)) in ACCENTS.into_iter().zip(ACCENT_PARTS) {
                    span { key: "{accent}",
                        span { class: "themes-miniature themes-smaller",
                            i { class: if look.read().get(&format!("accent_{accent}")).needs_halo() { "themes-edged" },
                                style: "background-color: var(--accent-{accent});",
                            }
                        }
                        small { {words.tr(label)} }
                    }
                }
            }
        }
    }
}
