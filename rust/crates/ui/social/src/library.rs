/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.229147
+ Revised: 	2026/12/28 07:30:15.789283
*/

//! What someone saved, on their profile.

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_ui_shared::{Picture, symbol_of, use_words};
use renar_ui_stats::{List, Loaded, Tail};

use crate::feed::Line;
use crate::sources::Saved;
use crate::wording::saved_line;

/// The titles of `list`, the last changed first.
#[component]
pub fn Library(list: List<Saved>) -> Element {
    let words = use_words();
    let rows = list.rows.read().clone().unwrap_or_default();
    let empty = rsx! { p { class: "dim", {words.tr("Nothing saved yet")} } };
    rsx! {
        h2 { {words.tr("Library")} }
        Loaded { list, empty,
            div { class: "social-cards",
                for entry in rows {
                    Item { key: "{entry.id}", entry }
                }
            }
            Tail { list, says_end: true }
        }
    }
}

#[component]
fn Item(entry: Entry) -> Element {
    let text = saved_line(&entry, use_words().lang());
    let rating = entry.rating.filter(|rating| *rating != 0);
    let fallback = symbol_of(entry.media_type);
    rsx! {
        div { class: "social-card",
            span { class: "stats-poster social-poster", Picture { path: entry.poster_url, fallback } }
            span { class: "stats-grow",
                b { dir: "auto", {entry.title} }
                Line { text, rating }
            }
        }
    }
}
