/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.153460
+ Revised: 	2026/12/29 15:35:26.120425
*/

//! The card on Activity: how long the streak is, how far the next badge is and what today does for it.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, Loading, Nav, Screen, Symbol, Words, use_words};

use super::road::{Road, STOPS};
use super::{Daily, StreakNow, Today};
use crate::pieces::Failure;

/// The streak, or that it is coming, or that it didn't.
#[component]
pub fn StreakCard(streak: StreakNow) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let Some(daily) = (streak.daily)() else {
        return rsx! {
            section { class: "stats-streak",
                if (streak.failed)() {
                    Failure { text: words.tr("Could not load your streak"), onretry: move |()| streak.refresh() }
                } else {
                    Loading {}
                }
            }
        };
    };
    let today = (streak.today)();
    let road = Road::of(daily.current, daily.best);
    let next = road
        .next
        .map(|badge| next_badge(badge - daily.current, badge, words));
    let now = of_today(daily.current, today, words);
    rsx! {
        section { class: "stats-streak", aria_label: words.tr("Daily streak"),
            Heading { daily }
            Milestones { road, best: daily.best }
            if next.is_some() || now.is_some() {
                div { class: "stats-next",
                    if let Some(text) = next {
                        p { {text} }
                    }
                    if let Some(text) = now {
                        p { {text} }
                    }
                }
            }
            if today != Today::Untold {
                button { class: "stats-outlined", r#type: "button", onclick: move |_| nav.go(Screen::StreakCalendar),
                    Icon { symbol: Symbol::Month, size: 18 }
                    span { {words.tr("See the calendar")} }
                }
            }
        }
    }
}

#[component]
fn Heading(daily: Daily) -> Element {
    let words = use_words();
    let under = if daily.current == 1 {
        words.tr("day in a row")
    } else {
        words.tr("days in a row")
    };
    let flame = if daily.current > 0 {
        "stats-orange"
    } else {
        "stats-cold"
    };
    rsx! {
        div { class: "stats-run",
            span { class: flame, Icon { symbol: Symbol::Fire, size: 52 } }
            div {
                strong { "{daily.current}" }
                span { {under} }
            }
            div { class: "stats-longest",
                span { {words.tr("Longest")} }
                b { {days(daily.longest, words)} }
            }
        }
    }
}

/// The three milestones that are near, a tick on those behind.
#[component]
fn Milestones(road: Road, best: i32) -> Element {
    let words = use_words();
    let name = |days: i32| fill(words.tr("{n}-day badge"), &[("n", &days.to_string())]);
    rsx! {
        div { class: "stats-road",
            i { width: "{road.done}%" }
            ol {
                for (days , stop) in road.near.into_iter().zip(STOPS) {
                    li { key: "{days}", class: if days <= best { "stats-behind" }, left: "{stop}%", title: name(days),
                        span {
                            if days <= best {
                                Icon { symbol: Symbol::Tick, size: 16 }
                            }
                        }
                        "{days}"
                    }
                }
            }
        }
    }
}

fn days(count: i32, words: Words) -> String {
    let text = if count == 1 { "{n} day" } else { "{n} days" };
    fill(words.lang().tr(text), &[("n", &count.to_string())])
}

/// "19 more days for the 30-day badge."
fn next_badge(left: i32, badge: i32, words: Words) -> String {
    let text = if left == 1 {
        words.tr("1 more day for the {days}-day badge.")
    } else {
        words.tr("{n} more days for the {days}-day badge.")
    };
    let values = [("n", left.to_string()), ("days", badge.to_string())];
    fill(
        text,
        &values
            .each_ref()
            .map(|(name, value)| (*name, value.as_str())),
    )
}

/// What marking something today does; `None` when nobody knows whether today has something.
fn of_today(current: i32, today: Today, words: Words) -> Option<String> {
    let start = "Mark an episode, a film or a book today to start a streak.";
    let go_on = "Mark an episode, a film or a book today to make it {n}.";
    match (today, current) {
        (Today::Counts, _) => Some(words.tr("Today already counts.").to_owned()),
        // no run reaches yesterday, so today has nothing either
        (_, 0) => Some(words.tr(start).to_owned()),
        (Today::Open, _) => {
            let longer = (current + 1).to_string();
            Some(fill(words.tr(go_on), &[("n", &longer)]))
        }
        (Today::Unknown | Today::Untold, _) => None,
    }
}
