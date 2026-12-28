/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.649340
+ Revised: 	2026/12/28 07:30:13.851395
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

fn on<T: PartialEq>(chosen: &T, value: &T) -> &'static str {
    if chosen == value { "library-on" } else { "" }
}

/// The search box: it searches when the reader stops typing or submits.
#[component]
pub fn SearchBox() -> Element {
    let library = use_context::<Library>();
    let round = *library.round.read();
    let is_empty = use_memo(move || library.typed.read().is_empty());
    rsx! {
        form {
            class: "library-search",
            onsubmit: move |event| {
                event.prevent_default();
                library.search();
            },
            label {
                Icon { symbol: Symbol::Search }
                // the box keeps its own text, so emptying it takes another box
                for round in [round] {
                    Typed { key: "{round}" }
                }
                if !is_empty() {
                    IconButton { symbol: Symbol::Clear, label: "Clear search", onclick: move |_| library.clear_search() }
                }
            }
            IconButton { symbol: Symbol::Refresh, label: "Refresh", onclick: move |_| library.refresh() }
        }
    }
}

#[component]
fn Typed() -> Element {
    let library = use_context::<Library>();
    let words = use_words();
    let start = use_hook(|| library.typed.peek().clone());
    rsx! {
        input {
            r#type: "text", dir: "auto", enterkeyhint: "search", autocomplete: "off", initial_value: start,
            placeholder: words.tr("Search your library…"), aria_label: words.tr("Search your library…"),
            oninput: move |event| library.typing(event.value()),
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
        div { class: "library-tabs", role: "tablist",
            for (value , label , symbol) in TABS {
                button {
                    key: "{label}", r#type: "button", role: "tab", aria_selected: kind == value, class: on(&kind, &value),
                    onclick: move |_| {
                        if library.filter.peek().kind != value {
                            library.change(|filter| filter.kind = value);
                        }
                    },
                    Icon { symbol }
                    span { {words.tr(label)} }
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
        div { class: "library-chips sideways",
            for value in chips {
                button {
                    key: "{value.map_or(\"all\", Status::wire)}", r#type: "button", aria_pressed: status == value,
                    class: on(&status, &value),
                    onclick: move |_| library.change(|filter| filter.status = value),
                    {words.tr(value.map_or("All", Status::label))}
                }
            }
        }
    }
}
