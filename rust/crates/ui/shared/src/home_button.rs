/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:48:56.305418
+ Revised: 	2026/12/25 13:48:56.305418
*/

//! The way to Home from the bar of a tab.

use dioxus::prelude::*;

use crate::{MARK, Nav, Screen, use_words};

/// Renar's mark, which opens Home.
#[component]
pub fn HomeButton() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        button {
            class: "icon-button to-home", r#type: "button", title: words.tr("Home"), aria_label: words.tr("Home"),
            onclick: move |_| nav.go(Screen::Home), dangerous_inner_html: MARK,
        }
    }
}
