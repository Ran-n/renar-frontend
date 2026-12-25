/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.750264
+ Revised: 	2026/12/25 02:17:09.750264
*/

//! Copies of the app's bars, for the tour to light a part of them.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, MARK, Symbol, TABS, use_words};

use super::Tour;

/// A copy of a tab's top bar. Next does the same as pressing it, so the keyboard and screen readers skip both copies.
#[component]
pub(super) fn TopCopy(tour: Tour, title: &'static str) -> Element {
    rsx! {
        div { class: "auth-tour-top", aria_hidden: "true",
            button { r#type: "button", tabindex: "-1", onclick: move |_| tour.next(), dangerous_inner_html: MARK }
            span { {title} }
        }
    }
}

/// A copy of the tab bar; on Home no tab is the `open` one.
#[component]
pub(super) fn TabsCopy(tour: Tour, open: Option<usize>) -> Element {
    rsx! {
        div { class: "auth-tour-tabs", aria_hidden: "true",
            for (tab , (symbol , label)) in TABS.into_iter().enumerate() {
                TabCopy { key: "{label}", tour, symbol, label, open: open == Some(tab) }
            }
        }
    }
}

#[component]
fn TabCopy(tour: Tour, symbol: Symbol, label: &'static str, open: bool) -> Element {
    let words = use_words();
    rsx! {
        button { class: if open { "on" }, r#type: "button", tabindex: "-1", onclick: move |_| tour.next(),
            span { class: "auth-tour-pill", Icon { symbol, size: 22 } }
            {words.tr(label)}
        }
    }
}
