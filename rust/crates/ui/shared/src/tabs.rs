/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.600467
+ Revised: 	2026/12/25 02:17:11.600467
*/

//! The bar under the main screens.

use dioxus::prelude::*;

use crate::{Icon, Symbol, use_words};

/// The tabs, in order: the icon, and the name that is also their text to translate.
pub const TABS: [(Symbol, &str); 5] = [
    (Symbol::Library, "Library"),
    (Symbol::Explore, "Explore"),
    (Symbol::Upcoming, "Upcoming"),
    (Symbol::Stats, "Stats"),
    (Symbol::Person, "Profile"),
];

/// The bar with `open` marked, if it is one of [`TABS`]; `onpick` gets the name of the one pressed.
#[component]
pub fn TabBar(open: &'static str, onpick: EventHandler<&'static str>) -> Element {
    let words = use_words();
    rsx! {
        nav { class: "nav",
            for (symbol , label) in TABS {
                button {
                    key: "{label}", class: if label == open { "on" }, aria_current: if label == open { "page" },
                    onclick: move |_| onpick.call(label),
                    span { class: "pill", Icon { symbol } }
                    {words.tr(label)}
                }
            }
        }
    }
}
