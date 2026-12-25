/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.441440
+ Revised: 	2026/12/25 02:50:47.441440
*/

//! The list: the past above, once the reader asks for it, then today and what is to come.

use dioxus::prelude::*;
use renar_model_api::UpcomingItem;
use renar_ui_shared::{Icon, IconButton, Loading, Symbol, use_words};

use crate::countdown::use_pills;
use crate::page::{PAST, TODAY, back_to_today, past_is_sought};
use crate::row::Row;
use crate::store::Upcoming;

/// Said when nothing is to come. Its line break keeps it out of `tr("…")`.
const NOTHING: &str =
    "Nothing upcoming.\nShows you track will appear here when new episodes are scheduled.";

/// The list, the wait for it or what went wrong, with the way back to today over it.
#[component]
pub fn Body() -> Element {
    let upcoming = use_context::<Upcoming>();
    let words = use_words();
    let is_here = use_memo(move || upcoming.items.read().is_some());
    let problem = upcoming.problem.read();
    let list = *upcoming.list.read();
    rsx! {
        div { class: "upcoming-body",
            if is_here() {
                for list in [list] {
                    List { key: "{list}" }
                }
            } else if let Some(problem) = &*problem {
                div { class: "message", role: "alert",
                    span { class: "upcoming-wrong", {words.error(problem)} }
                    button { class: "tonal", onclick: move |_| upcoming.retry(), {words.tr("Try again")} }
                }
            } else {
                Loading {}
            }
            div { class: "upcoming-back",
                IconButton { symbol: Symbol::Today, label: "Back to today", onclick: move |_| back_to_today() }
            }
        }
    }
}

#[component]
fn List() -> Element {
    let upcoming = use_context::<Upcoming>();
    let mut sought = upcoming.sought;
    rsx! {
        div { class: "upcoming-list",
            Older {}
            div {
                id: PAST,
                onmounted: move |_| async move {
                    if past_is_sought().await {
                        sought.set(true);
                    }
                },
                Past {}
            }
            div { id: TODAY }
            Coming {}
        }
    }
}

/// The way to the past: only once the reader scrolls up for it, and while there is more.
#[component]
fn Older() -> Element {
    let upcoming = use_context::<Upcoming>();
    let words = use_words();
    let waiting = use_memo(move || !*upcoming.revealed.read() && !upcoming.past.read().is_empty());
    let fetching = *upcoming.fetching.read() && !waiting();
    let more = fetching || waiting() || !*upcoming.finished.read();
    if !more || !*upcoming.sought.read() {
        return rsx! {};
    }
    rsx! {
        button { class: "upcoming-older", disabled: fetching, onclick: move |_| upcoming.load_older(),
            if fetching {
                Loading {}
                {words.tr("Loading\u{2026}")}
            } else {
                Icon { symbol: Symbol::History, size: 16 }
                b { {words.tr("Load older")} }
            }
        }
    }
}

#[component]
fn Past() -> Element {
    let upcoming = use_context::<Upcoming>();
    let pills = use_pills();
    if !*upcoming.revealed.read() {
        return rsx! {};
    }
    rsx! {
        for item in upcoming.past.read().iter() {
            Row { key: "{key(item)}", item: item.clone(), pills }
        }
    }
}

#[component]
fn Coming() -> Element {
    let upcoming = use_context::<Upcoming>();
    let words = use_words();
    let pills = use_pills();
    let items = upcoming.items.read();
    let items = items.as_deref().unwrap_or_default();
    if items.is_empty() {
        return rsx! {
            div { class: "upcoming-nothing", role: "status",
                Icon { symbol: Symbol::EventAvailable, size: 48 }
                {words.tr(NOTHING)}
            }
        };
    }
    let (today, later) = split(items);
    rsx! {
        if !today.is_empty() {
            Divider { name: words.tr("Today") }
        }
        for item in today {
            Row { key: "{key(item)}", item: item.clone(), pills }
        }
        if !today.is_empty() && !later.is_empty() {
            Divider { name: words.tr("Coming up") }
        }
        for item in later {
            Row { key: "{key(item)}", item: item.clone(), pills }
        }
        p { class: "upcoming-end", {words.tr("— End of the list —")} }
    }
}

/// What comes out today, and the rest. The soonest come first, so today's are together.
fn split(items: &[UpcomingItem]) -> (&[UpcomingItem], &[UpcomingItem]) {
    items.split_at(items.partition_point(|item| item.days_until <= 0))
}

fn key(item: &UpcomingItem) -> String {
    let number = |number: Option<i32>| number.map(|number| number.to_string()).unwrap_or_default();
    let (season, episode) = (number(item.season), number(item.episode));
    format!("{}-{}-{season}-{episode}", item.item_id, item.date)
}

#[component]
fn Divider(name: &'static str) -> Element {
    rsx! {
        h2 { class: "upcoming-divider", {name} }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::UpcomingItem;

    use super::split;

    #[test]
    fn today_is_told_from_the_rest() {
        let items = [0, 0, 1, 9].map(|days_until| UpcomingItem {
            days_until,
            ..UpcomingItem::default()
        });
        let (today, later) = split(&items);
        assert_eq!((today.len(), later.len()), (2, 2));
        assert_eq!(split(&items[2..]).0.len(), 0);
    }
}
