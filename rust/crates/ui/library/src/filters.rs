/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.337038
+ Revised: 	2026/12/25 01:41:27.081830
*/

//! The controls over the shelf.

use dioxus::prelude::*;
use renar_model_api::{Kind, Status};
use renar_ui_shared::{Icon, IconButton, Symbol, use_words};

use crate::Library;

const TABS: [(Option<Kind>, &str, Symbol); 4] = [
    (None, "All", Symbol::All),
    (Some(Kind::Film), "Films", Symbol::Film),
    (Some(Kind::TvShow), "TV Shows", Symbol::Tv),
    (Some(Kind::Book), "Books", Symbol::Book),
];

fn on<T: PartialEq + Copy>(chosen: T, value: T) -> &'static str {
    if chosen == value { "on" } else { "" }
}

/// The search box; it searches when the reader submits.
#[component]
pub fn SearchBox() -> Element {
    let library = use_context::<Library>();
    let words = use_words();
    let mut text = use_signal(|| library.filter.peek().search.clone());
    rsx! {
        form {
            class: "search",
            onsubmit: move |event| {
                event.prevent_default();
                library.change(|filter| filter.search.clone_from(&text.peek()));
            },
            label {
                Icon { symbol: Symbol::Search }
                input {
                    r#type: "text", enterkeyhint: "search", placeholder: words.tr("Search your library\u{2026}"),
                    aria_label: words.tr("Search your library\u{2026}"), initial_value: text.peek().clone(),
                    oninput: move |event| text.set(event.value()),
                }
            }
            IconButton { symbol: Symbol::Refresh, label: "Refresh", onclick: move |_| library.refresh() }
        }
    }
}

/// All, films, series, books.
#[component]
pub fn Tabs() -> Element {
    let library = use_context::<Library>();
    let words = use_words();
    let kind = library.filter.read().kind;
    rsx! {
        div { class: "tabs", role: "tablist",
            for (value , label , symbol) in TABS {
                button {
                    key: "{label}", role: "tab", aria_selected: kind == value, class: on(kind, value),
                    onclick: move |_| library.change(|filter| filter.kind = value),
                    Icon { symbol }
                    {words.tr(label)}
                }
            }
        }
    }
}

/// The status filter.
#[component]
pub fn Chips() -> Element {
    let library = use_context::<Library>();
    let words = use_words();
    let status = library.filter.read().status;
    let chips = std::iter::once(None).chain(Status::FILTERS.map(Some));
    rsx! {
        div { class: "chips",
            for value in chips {
                button {
                    key: "{value.map_or(\"all\", Status::wire)}", aria_pressed: status == value, class: on(status, value),
                    onclick: move |_| library.change(|filter| filter.status = value),
                    {words.tr(value.map_or("All", Status::label))}
                }
            }
        }
    }
}
