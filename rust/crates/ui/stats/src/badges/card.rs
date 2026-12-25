/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.639800
+ Revised: 	2026/12/25 02:50:36.639800
*/

//! The card that celebrates a badge just earned, over the whole screen.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_ui_shared::use_words;

use super::BadgeQueue;
use super::art::Art;
use super::queue::Next;
use super::words::{about, name, reason, tier_name};

/// The card of the first badge that waits. Closing it shows the next one, or returns to where the reader was.
#[component]
pub fn BadgeCardScreen() -> Element {
    let words = use_words();
    let queue = use_context::<BadgeQueue>();
    let (badge, busy) = queue.on_card();
    rsx! {
        main { class: "screen stats-card",
            div { class: "stats-celebration", role: "status",
                if let Some(badge) = badge.clone() {
                    Celebration { badge }
                }
            }
            if badge.is_some() {
                button { class: "stats-outlined", r#type: "button", disabled: busy, onclick: move |_| queue.go_on(Next::View),
                    {words.tr("View badge")}
                }
            }
            button { class: "primary", r#type: "button", disabled: busy, onclick: move |_| queue.go_on(Next::Close),
                {words.tr("Close")}
            }
        }
    }
}

#[component]
fn Celebration(badge: Badge) -> Element {
    let words = use_words();
    let lang = words.lang();
    let title = about(&badge).map(str::to_owned);
    rsx! {
        p { class: "stats-earned", {words.tr("You earned a badge")} }
        Art { badge: badge.clone(), size: 168 }
        h1 { {name(&badge, lang)} }
        if let Some(tier) = tier_name(&badge, lang) {
            b { {tier} }
        }
        if let Some(title) = title {
            p { {title} }
        }
        p { class: "dim", {reason(&badge, lang)} }
    }
}
