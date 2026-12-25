/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.571700
+ Revised: 	2026/12/25 02:50:28.571700
*/

//! What is searched for, the kind of title, and the list shown without a search.

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_ui_shared::{Icon, IconButton, Symbol, use_words};

use crate::ask::{Feed, Filters};
use crate::store::Explore;
use crate::typed::TypedField;

const TABS: [(Option<Kind>, &str, Symbol); 4] = [
    (None, "All", Symbol::All),
    (Some(Kind::Film), "Films", Symbol::Film),
    (Some(Kind::TvShow), "TV Shows", Symbol::Tv),
    (Some(Kind::Book), "Books", Symbol::Book),
];

/// The search box: it searches when the reader pauses, or at once when they submit.
#[component]
pub fn SearchBox() -> Element {
    let explore = use_context::<Explore>();
    let words = use_words();
    rsx! {
        form {
            class: "search explore-search",
            onsubmit: move |event| {
                event.prevent_default();
                explore.search();
            },
            label {
                Icon { symbol: Symbol::Search }
                TypedField {
                    typed: explore.typed, name: words.tr("Search films, shows & books\u{2026}"),
                    onedit: move |()| explore.edited(),
                }
                Clear {}
            }
        }
    }
}

/// Shown once there is something to clear.
#[component]
fn Clear() -> Element {
    let explore = use_context::<Explore>();
    let empty = use_memo(move || explore.typed.is_empty());
    rsx! {
        if !empty() {
            IconButton { symbol: Symbol::Clear, label: "Clear search", onclick: move |_| explore.clear() }
        }
    }
}

/// All, films, series, books.
#[component]
pub fn Tabs() -> Element {
    let explore = use_context::<Explore>();
    let words = use_words();
    let filters = *explore.filters.read();
    rsx! {
        div { class: "tabs", role: "tablist",
            for (kind , name , symbol) in TABS {
                button {
                    key: "{name}", role: "tab", aria_selected: filters.kind == kind,
                    class: if filters.kind == kind { "on" },
                    onclick: move |_| explore.pick(Filters { kind, ..filters }),
                    Icon { symbol }
                    {words.tr(name)}
                }
            }
        }
    }
}

/// Trending or popular.
#[component]
pub fn Feeds() -> Element {
    let explore = use_context::<Explore>();
    let words = use_words();
    let filters = *explore.filters.read();
    rsx! {
        div { class: "explore-feed",
            for feed in Feed::ALL {
                button {
                    key: "{feed.wire()}", aria_pressed: filters.feed == feed, class: if filters.feed == feed { "on" },
                    onclick: move |_| explore.pick(Filters { feed, ..filters }),
                    if filters.feed == feed {
                        Icon { symbol: Symbol::Tick, size: 18 }
                    }
                    {words.tr(feed.name())}
                }
            }
        }
    }
}
