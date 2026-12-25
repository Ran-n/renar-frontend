/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.277507
+ Revised: 	2026/12/25 02:50:33.277507
*/

//! A load that failed: why, and the way to try again.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Symbol, use_words};

/// `text`, and "Try again".
#[component]
pub fn Retry(text: String, onretry: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        div { class: "profile-retry",
            p { class: "profile-wrong", role: "alert", {text} }
            button { class: "tonal", r#type: "button", onclick: move |_| onretry.call(()),
                Icon { symbol: Symbol::Refresh, size: 18 }
                {words.tr("Try again")}
            }
        }
    }
}
