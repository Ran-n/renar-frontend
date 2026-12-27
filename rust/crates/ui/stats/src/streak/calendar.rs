/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.037297
+ Revised: 	2026/12/27 19:43:09.758648
*/

//! The history of the streak as a calendar, a month at a time, and under it what a pressed day holds.

mod grid;
mod history;
mod month;

use dioxus::prelude::*;
use jiff::civil::Date;
use renar_model_api::StreakDay;
use renar_platform_api::ApiError;
use renar_ui_shared::{IconButton, Loading, Screen, Symbol, use_words};
use renar_ui_watch::{day_text, month_text, use_here};

use crate::diary::{Filter, Row, Watches};
use crate::fresh::use_fresh;
use crate::pieces::{Failure, Page};
use crate::{List, Loaded, Scroll, Tail, use_list};
use grid::{Grid, Legend};
use history::History;
use month::Month;

/// The calendar's screen.
#[component]
pub fn StreakCalendarScreen() -> Element {
    let words = use_words();
    let _here = use_here();
    let history = use_hook(History::new);
    let mut chosen = use_signal(|| None::<Date>);
    let mut filter = use_signal(Filter::default);
    let list = use_list(Watches(filter));
    use_fresh(Screen::StreakCalendar, move || {
        history.refresh();
        if chosen.peek().is_some() {
            list.refresh();
        }
    });
    let choose = move |day: Date| {
        chosen.set(Some(day));
        filter.set(Filter::only(day));
        list.restart();
    };
    let turn = move |month: Month| {
        chosen.set(None);
        list.forget();
        history.open(month);
    };
    rsx! {
        Page { title: words.tr("Streak calendar"),
            Scroll { list,
                Turner { history, onturn: turn }
                if let Some(error) = (history.problem)() {
                    Failure { text: why(&error, words), onretry: move |()| history.refresh() }
                } else if history.is_known() {
                    Grid { history, chosen: chosen(), onchoose: choose }
                    Legend {}
                    if let Some(day) = chosen() {
                        Held { day, held: history.on(day), list }
                    } else {
                        p { class: "dim", {words.lang().tr(history.nothing().unwrap_or("Press a day to see what you watched."))} }
                    }
                } else {
                    Loading {}
                }
            }
        }
    }
}

/// Why there is no calendar; a server that never heard of it says so.
fn why(error: &ApiError, words: renar_ui_shared::Words) -> String {
    match error {
        ApiError::Refused { status: 404, .. } => {
            words.tr("The calendar can't be shown yet.").to_owned()
        }
        error => words.error(error),
    }
}

/// The month's name between the ways to the ones beside it.
#[component]
fn Turner(history: History, onturn: EventHandler<Month>) -> Element {
    let words = use_words();
    let (earlier, later) = (history.earlier(), history.later());
    let turn = move |month: Option<Month>| {
        if let Some(month) = month {
            onturn.call(month);
        }
    };
    rsx! {
        div { class: "stats-turner",
            span { class: "stats-flipped",
                IconButton { symbol: Symbol::Chevron, label: "Previous month", disabled: earlier.is_none(), onclick: move |_| turn(earlier) }
            }
            h2 { aria_live: "polite", {month_text((history.month)().first(), words)} }
            IconButton { symbol: Symbol::Chevron, label: "Next month", disabled: later.is_none(), onclick: move |_| turn(later) }
        }
    }
}

/// What `day` holds: whether it counts, and its part of the diary.
#[component]
fn Held(day: Date, held: Option<StreakDay>, list: List<Watches>) -> Element {
    let words = use_words();
    let text = held.map(|held| match (held.counts, held.watched) {
        (true, 0) => "You started something new or repeated something. It counts for the streak.",
        (true, _) => "Counts for the streak",
        (false, _) => {
            "It doesn't count for the streak: only what you mark on the day, one at a time, does."
        }
    });
    let rows = list.rows.read().clone().unwrap_or_default();
    rsx! {
        h2 { {day_text(day, words)} }
        if let Some(text) = text {
            p { class: "dim", {words.lang().tr(text)} }
        }
        Loaded { list, empty: rsx! { if held.is_none() { p { class: "dim", {words.tr("Nothing on this day.")} } } },
            for (index , entry) in rows.into_iter().enumerate() {
                Row { key: "{index}", entry }
            }
            Tail { list }
        }
    }
}
