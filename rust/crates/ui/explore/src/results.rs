/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.978038
+ Revised: 	2026/12/27 02:03:28.097479
*/

//! Where the titles show, or why there are none.

use dioxus::prelude::*;
use renar_ui_shared::{Loading, use_words};

use crate::card::TitleCard;
use crate::store::Explore;

/// The titles, the wait for them, or what went wrong.
#[component]
pub fn Results() -> Element {
    let explore = use_context::<Explore>();
    let words = use_words();
    let rows = explore.rows.read();
    let problem = explore.problem.read();
    match (&*rows, &*problem) {
        (Some(rows), _) if rows.is_empty() => rsx! {
            div { class: "message", role: "status", {words.tr("No matches found")} }
        },
        (Some(rows), _) => rsx! {
            div { class: "explore-shelf",
                div { class: "explore-grid",
                    for found in rows {
                        TitleCard { key: "{found.id}", found: found.clone() }
                    }
                }
                if *explore.awaits_books.read() {
                    Loading {}
                } else {
                    p { class: "explore-end", {words.tr("— End of the list —")} }
                }
            }
        },
        (None, Some(problem)) => rsx! {
            div { class: "message", role: "alert",
                span { class: "explore-wrong", {words.error(problem)} }
                button { class: "tonal", onclick: move |_| explore.retry(), {words.tr("Try again")} }
            }
        },
        (None, None) => rsx! { Loading {} },
    }
}
