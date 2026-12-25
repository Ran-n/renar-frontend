/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.661469
+ Revised: 	2026/12/25 02:50:45.661469
*/

//! What a screen says to a reader without premium.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Nav, Screen, Symbol, use_words};

/// `line`, already translated, and the way to premium.
#[component]
pub fn Locked(line: String) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        p { class: "themes-locked", Icon { symbol: Symbol::Lock, size: 16 } span { {line} } }
        button { class: "themes-button", r#type: "button", onclick: move |_| nav.go(Screen::Premium),
            Icon { symbol: Symbol::Premium, size: 18 }
            {words.tr("Unlock with Premium")}
        }
    }
}
