/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.454591
+ Revised: 	2026/12/25 02:50:36.454591
*/

//! What was watched lately, the days in a row, and the days of the week.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_api::Stats;
use renar_model_i18n::{Lang, fill};
use renar_ui_shared::{Screen, Symbol, use_words};

use crate::numbers::use_numbers;
use crate::pieces::{Accent, Bar, Bars, Figure, Page, Waiting};

/// The server's name of each day, and its short one, a text to translate.
const DAYS: [(&str, &str); 7] = [
    ("Monday", "Mon"),
    ("Tuesday", "Tue"),
    ("Wednesday", "Wed"),
    ("Thursday", "Thu"),
    ("Friday", "Fri"),
    ("Saturday", "Sat"),
    ("Sunday", "Sun"),
];

/// The reader's recent activity.
#[component]
pub fn StatsActivityScreen() -> Element {
    let words = use_words();
    let numbers = use_numbers(Screen::StatsActivity);
    rsx! {
        Page { title: words.tr("Activity"),
            main { class: "page stats-page",
                if let Some(stats) = (numbers.stats)() {
                    Activity { stats }
                } else {
                    Waiting { numbers, onretry: move |()| numbers.refresh() }
                }
            }
        }
    }
}

#[component]
fn Activity(stats: Stats) -> Element {
    let words = use_words();
    let lang = words.lang();
    let days = |count: i32| format!("{count}{}", words.tr("d"));
    let busiest = stats.most_active_day.as_deref().unwrap_or_default();
    let busiest = (!busiest.is_empty()).then(|| {
        let text = words.tr("Most active day: {day}");
        fill(text, &[("day", lang.tr(busiest))])
    });
    rsx! {
        div { class: "stats-figures",
            Figure { symbol: Symbol::Week, accent: Accent::Aqua, value: stats.episodes_last_7_days.to_string(),
                label: "Eps · 7 days",
            }
            Figure { symbol: Symbol::Month, accent: Accent::Blue, value: stats.episodes_last_30_days.to_string(),
                label: "Eps · 30 days",
            }
            Figure { symbol: Symbol::Fire, accent: Accent::Orange, value: days(stats.current_streak_days),
                label: "Current streak",
            }
            Figure { symbol: Symbol::Trophy, accent: Accent::Yellow, value: days(stats.longest_streak_days),
                label: "Longest streak",
            }
        }
        if let Some(busiest) = busiest {
            p { class: "dim", {busiest} }
        }
        if !stats.activity_by_weekday.is_empty() {
            h2 { {words.tr("By day of week")} }
            Bars { bars: week(&stats.activity_by_weekday, lang) }
        }
    }
}

/// The seven days from Monday, also those without anything.
fn week(counts: &BTreeMap<String, i32>, lang: Lang) -> Vec<Bar> {
    DAYS.iter()
        .map(|(day, short)| Bar {
            name: lang.tr(short).to_owned(),
            count: counts.get(*day).copied().unwrap_or_default(),
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use renar_model_i18n::Lang;

    use super::week;

    #[test]
    fn the_week_starts_on_monday_and_misses_no_day() {
        let counts = BTreeMap::from([("Sunday".to_owned(), 4), ("Monday".to_owned(), 2)]);
        let bars = week(&counts, Lang::English);
        let counts: Vec<_> = bars.iter().map(|bar| bar.count).collect();
        assert_eq!(counts, [2, 0, 0, 0, 0, 0, 4]);
        assert_eq!(bars[0].name, "Mon");
    }
}
