/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.756473
+ Revised: 	2026/12/27 05:02:08.075966
*/

//! The genres watched the most.

use dioxus::prelude::*;
use renar_ui_shared::{Screen, use_words};

use crate::numbers::use_numbers;
use crate::pieces::{Page, Waiting};

/// The reader's genres, each with how often.
#[component]
pub fn StatsGenresScreen() -> Element {
    let words = use_words();
    let numbers = use_numbers(Screen::StatsGenres);
    rsx! {
        Page { title: words.tr("Genres"),
            main { class: "page stats-page",
                if let Some(stats) = numbers.stats.read().as_ref() {
                    if stats.top_genres.is_empty() {
                        p { class: "dim", {words.tr("No genres yet")} }
                    }
                    div { class: "stats-genres",
                        for row in stats.top_genres.iter() {
                            span { key: "{row.genre}", "{words.genre(&row.genre)} · {row.count}" }
                        }
                    }
                } else {
                    Waiting { numbers, onretry: move |()| numbers.refresh() }
                }
            }
        }
    }
}
