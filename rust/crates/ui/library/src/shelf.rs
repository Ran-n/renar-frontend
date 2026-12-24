/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.439677
+ Revised: 	2026/12/24 09:41:13.439677
*/

//! The posters.

use dioxus::prelude::*;
use renar_model_library::{Entry, Status};
use renar_ui_shared::{Icon, Nav, Picture, Screen, Symbol, symbol_of};

use crate::Library;

/// Distance from the end, in pixels, at which the next page is asked for.
const PRELOAD: f64 = 900.0;

/// The scrolling grid of posters.
#[component]
pub fn Shelf() -> Element {
    let mut library = use_context::<Library>();
    let rows = library.rows.read();
    rsx! {
        div {
            class: "shelf",
            onmounted: move |event| async move {
                let top = *library.scrolled.peek();
                if top > 0.0 {
                    let to = dioxus::html::geometry::PixelsVector2D::new(0.0, top);
                    if let Err(error) = event.scroll(to, ScrollBehavior::Instant).await {
                        tracing::debug!(%error, "the shelf opens at its top");
                    }
                }
            },
            onscroll: move |event| {
                let top = event.scroll_top();
                library.scrolled.set(top);
                if top + f64::from(event.client_height()) + PRELOAD > f64::from(event.scroll_height()) {
                    library.load_more();
                }
            },
            div { class: "grid",
                for entry in rows.iter().flatten() {
                    Tile { key: "{entry.id}", entry: entry.clone() }
                }
            }
        }
    }
}

#[component]
fn Tile(entry: Entry) -> Element {
    let nav = use_context::<Nav>();
    let bar = match entry.status {
        Status::Completed => Some(1.0),
        _ => entry.progress(),
    };
    let opened = entry.clone();
    rsx! {
        button { class: "tile", onclick: move |_| nav.go(Screen::Title(Box::new(opened.clone()))),
            Picture { path: entry.poster_url.clone(), fallback: symbol_of(entry.media_type) }
            div { class: "shade" }
            if entry.is_favorite {
                span { class: "heart", Icon { symbol: Symbol::Heart, size: 18 } }
            }
            span { class: "more", Icon { symbol: Symbol::More, size: 16 } }
            div { class: "words",
                small { {entry.position()} }
                b { {entry.display_title.clone()} }
            }
            if let Some(share) = bar {
                div { class: "track", i { class: entry.status.wire(), width: "{share * 100.0}%" } }
            }
        }
    }
}
