/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.067704
+ Revised: 	2026/12/27 17:12:55.403956
*/

//! The days of the open month, each a button.

use dioxus::prelude::*;
use jiff::civil::Date;
use renar_model_api::StreakDay;
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, Symbol, Words, use_words};
use renar_ui_watch::{day_text, today};

use super::history::History;
use super::month::strength;
use crate::activity::DAYS;

/// The month under the names of its days. `chosen` is the day that is open below.
#[component]
pub fn Grid(history: History, chosen: Option<Date>, onchoose: EventHandler<Date>) -> Element {
    let words = use_words();
    let month = (history.month)();
    rsx! {
        div { class: "stats-month", aria_busy: !history.is_here(),
            for (_ , short) in DAYS {
                small { key: "{short}", {words.lang().tr(short)} }
            }
            for blank in 0..month.blanks() {
                span { key: "blank {blank}" }
            }
            for day in month.days() {
                Cell { key: "{day}", day, held: history.on(day), chosen: chosen == Some(day), onchoose }
            }
        }
    }
}

/// "05 Jan 2026, 3 in the diary, Counts for the streak".
fn spoken(day: Date, held: Option<StreakDay>, words: Words) -> String {
    let mut parts = vec![day_text(day, words)];
    if let Some(held) = held {
        let count = held.watched.to_string();
        parts.push(fill(words.tr("{n} in the diary"), &[("n", &count)]));
        if held.counts {
            parts.push(words.tr("Counts for the streak").to_owned());
        }
    }
    parts.join(", ")
}

#[component]
fn Cell(day: Date, held: Option<StreakDay>, chosen: bool, onchoose: EventHandler<Date>) -> Element {
    let words = use_words();
    let now = today();
    let shade = held.map_or(0, strength);
    rsx! {
        button { class: "stats-cell", r#type: "button", disabled: day > now, aria_pressed: chosen,
            aria_label: spoken(day, held, words), aria_current: (day == now).then_some("date"),
            onclick: move |_| onchoose.call(day),
            span {
                "{day.day()}"
                if held.is_some_and(|held| held.counts) {
                    Icon { symbol: Symbol::Fire, size: 14 }
                }
            }
            i { class: "stats-shade stats-shade-{shade}" }
        }
    }
}

/// What the shades and the flame mean.
#[component]
pub fn Legend() -> Element {
    let words = use_words();
    rsx! {
        div { class: "stats-legend",
            span { {words.tr("Less")} }
            for shade in 0..=4 {
                i { key: "{shade}", class: "stats-shade stats-shade-{shade}" }
            }
            span { {words.tr("More")} }
            span { class: "stats-flame",
                Icon { symbol: Symbol::Fire, size: 14 }
                {words.tr("Counts for the streak")}
            }
        }
    }
}
