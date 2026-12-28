/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.084337
+ Revised: 	2026/12/28 07:30:14.120237
*/

//! One list: its titles, in the reader's order.

use dioxus::prelude::*;
use renar_model_api::ListItem;
use renar_platform_api::{PictureSize, sized};
use renar_ui_shared::{Icon, IconButton, Loading, Nav, Picture, Symbol, said_of, use_words};

use crate::Failure;
use crate::items::{Items, Move, use_items};

/// As wide as a row's small poster needs.
const SMALL: PictureSize = PictureSize("w92");

/// The list `id`.
#[component]
pub fn ListScreen(id: i64) -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    let items = use_items(id);
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr("List")} }
            }
            Rows { items }
        }
    }
}

#[component]
fn Rows(items: Items) -> Element {
    let words = use_words();
    if *items.failed.read() {
        return rsx! {
            div { class: "lists-page",
                Failure { text: words.tr("Could not load list"), onretry: move |()| items.retry() }
            }
        };
    }
    let rows = items.rows.read();
    let Some(rows) = &*rows else {
        return rsx! { Loading {} };
    };
    let last = rows.len().saturating_sub(1);
    rsx! {
        div { class: "lists-page",
            if rows.is_empty() {
                p { class: "lists-dim", {words.tr("This list is empty")} }
            }
            for (at , item) in rows.iter().enumerate() {
                Row { key: "{item.id}", item: item.clone(), items, first: at == 0, last: at == last }
            }
        }
    }
}

#[component]
fn Row(item: ListItem, items: Items, first: bool, last: bool) -> Element {
    let words = use_words();
    let id = item.id;
    let poster = item
        .poster_url
        .as_deref()
        .map(|path| sized(path, SMALL).into_owned());
    rsx! {
        div { class: "lists-item",
            div { class: "lists-poster", Picture { path: poster, fallback: Symbol::Film } }
            span { class: "lists-name", dir: "auto", {item.title.clone()} }
            div { class: "lists-moves",
                button {
                    r#type: "button", disabled: first, aria_label: said_of(words.tr("Move up"), &item.title),
                    onclick: move |_| items.shift(id, Move::Up),
                    Icon { symbol: Symbol::Up, size: 20 }
                }
                button {
                    r#type: "button", disabled: last, aria_label: said_of(words.tr("Move down"), &item.title),
                    onclick: move |_| items.shift(id, Move::Down),
                    Icon { symbol: Symbol::Down, size: 20 }
                }
            }
            IconButton { symbol: Symbol::Clear, label: "Remove", of: item.title.clone(), onclick: move |_| items.remove(id) }
        }
    }
}
