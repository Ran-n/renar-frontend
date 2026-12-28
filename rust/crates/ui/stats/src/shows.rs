/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.227587
+ Revised: 	2026/12/28 07:30:16.093898
*/

//! The series watched the most.

use dioxus::prelude::*;
use renar_model_api::MostWatchedShow;
use renar_ui_home::wording::facts::episodes_text;
use renar_ui_shared::{Picture, Screen, Symbol, use_words};

use crate::numbers::use_numbers;
use crate::pieces::{Page, Waiting};
use crate::wording::watch_time;

/// The most watched series, the first one first.
#[component]
pub fn StatsShowsScreen() -> Element {
    let words = use_words();
    let numbers = use_numbers(Screen::StatsShows);
    rsx! {
        Page { title: words.tr("Most watched shows"),
            main { class: "page stats-page",
                if let Some(stats) = numbers.stats.read().as_ref() {
                    for (index , show) in stats.most_watched_shows.iter().enumerate() {
                        Show { key: "{index}", place: index + 1, show: show.clone() }
                    }
                    if stats.most_watched_shows.is_empty() {
                        p { class: "dim", {words.tr("No shows watched yet")} }
                    }
                } else {
                    Waiting { numbers, onretry: move |()| numbers.refresh() }
                }
            }
        }
    }
}

const fn medal(place: usize) -> &'static str {
    match place {
        1 => "stats-place stats-first",
        2 => "stats-place stats-second",
        3 => "stats-place stats-third",
        _ => "stats-place",
    }
}

#[component]
fn Show(place: usize, show: MostWatchedShow) -> Element {
    let lang = use_words().lang();
    let watched = format!(
        "{} · {}",
        episodes_text(show.episodes, lang),
        watch_time(show.minutes, lang)
    );
    rsx! {
        div { class: "stats-show",
            b { class: medal(place), "#{place}" }
            span { class: "stats-poster stats-small", Picture { path: show.poster_url, fallback: Symbol::Tv } }
            span { class: "stats-grow",
                b { dir: "auto", {show.title} }
                small { {watched} }
            }
        }
    }
}
