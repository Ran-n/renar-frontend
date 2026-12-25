/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.889330
+ Revised: 	2026/12/25 02:50:26.889330
*/

//! What these screens are made of.

use dioxus::prelude::*;
use renar_ui_shared::{IconButton, Nav, Symbol, use_words};

/// A screen named `title`, a text to translate.
#[component]
pub fn Page(title: &'static str, children: Element) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr(title)} }
            }
            main { class: "page about", {children} }
        }
    }
}

/// A card: `title`, `about` it, and what it holds.
#[component]
pub fn Chapter(title: &'static str, about: &'static str, children: Element) -> Element {
    rsx! {
        section { class: "about-card",
            header {
                h2 { {title} }
                p { {about} }
            }
            {children}
        }
    }
}

/// A small heading and its paragraph.
#[component]
pub fn Pair(title: &'static str, text: &'static str) -> Element {
    rsx! {
        div {
            h4 { {title} }
            p { {text} }
        }
    }
}
