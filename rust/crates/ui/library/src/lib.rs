/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.382910
+ Revised: 	2026/12/25 01:41:27.191383
*/

//! The library: a shelf of posters, filtered by kind, status, favourites and a search.

mod filters;
mod shelf;
mod store;

use dioxus::prelude::*;
use renar_platform_api::LibraryFilter;
use renar_ui_shared::{IconButton, MARK, Nav, Screen, Symbol, use_words};

use filters::{Chips, SearchBox, Tabs};
use shelf::Shelf;
pub use store::Library;

/// The library screen, without the tab bar under it.
#[component]
pub fn LibraryScreen() -> Element {
    let library = use_context::<Library>();
    let nav = use_context::<Nav>();
    use_hook(|| library.open());
    let favorites = library.filter.read().favorites;
    rsx! {
        header { class: "bar",
            IconButton { symbol: Symbol::Home, label: "Home", onclick: move |_| nav.go(Screen::Missing("Home")) }
            h1 { "Renar" }
            IconButton { symbol: Symbol::Bell, label: "Notifications", onclick: move |_| nav.go(Screen::Missing("Notifications")) }
            if library.unread.read().is_positive() {
                span { class: "badge", "{library.unread}" }
            }
            IconButton {
                symbol: if favorites { Symbol::Heart } else { Symbol::HeartOutline },
                label: "Show favorites only",
                onclick: move |_| library.change(|filter| filter.favorites = !filter.favorites),
            }
        }
        SearchBox {}
        Tabs {}
        Chips {}
        Body {}
    }
}

#[component]
fn Body() -> Element {
    let words = use_words();
    let library = use_context::<Library>();
    let rows = library.rows.read();
    let problem = library.problem.read();
    match (&*rows, &*problem) {
        (Some(rows), _) if rows.is_empty() => rsx! {
            div { class: "message",
                strong { {words.tr("No matches for this filter")} }
                {words.tr("Try a different tab, or clear the filters to see your whole library.")}
                button { class: "tonal", onclick: move |_| library.change(|filter| *filter = LibraryFilter::default()), {words.tr("Clear filters")} }
            }
        },
        (Some(_), _) => rsx! { Shelf {} },
        (None, Some(problem)) => rsx! {
            div { class: "message",
                {words.error(problem)}
                button { class: "tonal", onclick: move |_| library.refresh(), {words.tr("Try again")} }
            }
        },
        (None, None) => rsx! { div { class: "loading", dangerous_inner_html: MARK } },
    }
}
