/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.215554
+ Revised: 	2026/12/25 02:50:43.215554
*/

//! The reader's own ratings: their average, and how many there are of each.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_api::Stats;
use renar_ui_shared::{Screen, Symbol, use_words};

use crate::numbers::use_numbers;
use crate::pieces::{Accent, Bar, Bars, Figure, Page, Waiting};

/// The server's groups of ratings.
const TENS: [&str; 10] = [
    "1-10", "11-20", "21-30", "31-40", "41-50", "51-60", "61-70", "71-80", "81-90", "91-100",
];

/// How the reader rates.
#[component]
pub fn StatsRatingsScreen() -> Element {
    let words = use_words();
    let numbers = use_numbers(Screen::StatsRatings);
    rsx! {
        Page { title: words.tr("Ratings"),
            main { class: "page stats-page",
                if let Some(stats) = (numbers.stats)() {
                    Ratings { stats }
                } else {
                    Waiting { numbers, onretry: move |()| numbers.refresh() }
                }
            }
        }
    }
}

#[component]
fn Ratings(stats: Stats) -> Element {
    let words = use_words();
    let average = stats.avg_rating.filter(|average| *average != 0);
    let average = average.map_or_else(|| "—".to_owned(), |average| format!("{average}.0"));
    let total: i32 = stats.rating_distribution.values().sum();
    rsx! {
        div { class: "stats-figures",
            Figure { symbol: Symbol::Star, accent: Accent::Yellow, value: average, label: "Avg rating" }
            Figure { symbol: Symbol::Review, accent: Accent::Blue, value: total.to_string(), label: "Total rated" }
        }
        if stats.rating_distribution.is_empty() {
            p { class: "dim", {words.tr("No ratings yet")} }
        } else {
            h2 { {words.tr("Rating distribution")} }
            Bars { bars: tens(&stats.rating_distribution) }
        }
    }
}

/// Every group from the lowest, also those without a rating.
fn tens(counts: &BTreeMap<String, i32>) -> Vec<Bar> {
    TENS.iter()
        .map(|group| Bar {
            name: (*group).to_owned(),
            count: counts.get(*group).copied().unwrap_or_default(),
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use super::tens;

    #[test]
    fn the_groups_go_up_and_none_is_missing() {
        let counts = BTreeMap::from([("91-100".to_owned(), 3), ("1-10".to_owned(), 1)]);
        let counts: Vec<_> = tens(&counts).iter().map(|bar| bar.count).collect();
        assert_eq!(counts, [1, 0, 0, 0, 0, 0, 0, 0, 0, 3]);
    }
}
