/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.746579
+ Revised: 	2026/12/25 02:50:48.746579
*/

//! The posters.

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_model_i18n::fill;
use renar_platform_api::{PictureSize, sized};
use renar_ui_lists::{Tail, TailRow, is_near_the_end};
use renar_ui_shared::{Icon, Nav, Opening, Picture, Screen, Symbol, symbol_of, use_words};

use crate::label::{place, progress};
use crate::manner::use_manner;
use crate::rows::Row;
use crate::store::Asking;
use crate::{Beyond, Library, Wanted};

/// As wide as a third of a phone needs.
const TILE: PictureSize = PictureSize("w342");

/// The scrolling grid of posters.
#[component]
pub fn Shelf() -> Element {
    let library = use_context::<Library>();
    let rows = library.rows.read();
    rsx! {
        div {
            class: "library-shelf",
            onscroll: move |event| {
                if is_near_the_end(&event) {
                    library.load_more();
                }
            },
            div { class: "library-grid",
                for row in rows.iter().flatten() {
                    Tile { key: "{row.id}", row: row.clone() }
                }
                Elsewhere {}
            }
            Foot {}
        }
    }
}

/// What follows the last poster. It is apart from them, so a page on its way doesn't draw them again.
#[component]
fn Foot() -> Element {
    let library = use_context::<Library>();
    let words = use_words();
    let tail = *library.tail.read();
    let searches = !library.filter.read().search.is_empty();
    rsx! {
        TailRow { tail, onretry: move |()| library.load_more() }
        if tail == Tail::End && !searches {
            p { class: "library-end", {words.tr("— End of the list —")} }
        }
    }
}

/// After everything a search found: the same search in Explore.
#[component]
fn Elsewhere() -> Element {
    let library = use_context::<Library>();
    let beyond = use_context::<Beyond>();
    let words = use_words();
    let filter = library.filter.read();
    if filter.search.is_empty() || *library.tail.read() != Tail::End {
        return rsx! {};
    }
    let text = words.tr(r#"Search Explore for "{query}""#);
    let wanted = Wanted {
        search: filter.search.clone(),
        kind: filter.kind,
    };
    rsx! {
        button { class: "library-elsewhere", r#type: "button", onclick: move |_| beyond.explore(wanted.clone()),
            Icon { symbol: Symbol::World, size: 32 }
            span { {fill(text, &[("query", &filter.search)])} }
        }
    }
}

fn poster(entry: &Entry) -> Option<String> {
    let edition = entry.edition.as_ref();
    let own = edition.and_then(|edition| edition.poster_url.as_deref());
    let path = own
        .filter(|path| !path.is_empty())
        .or(entry.poster_url.as_deref())?;
    Some(sized(path, TILE).into_owned())
}

#[component]
fn Tile(row: Row) -> Element {
    let nav = use_context::<Nav>();
    let mut library = use_context::<Library>();
    let words = use_words();
    let manner = use_manner();
    let manner = manner.read();
    let name = manner.name(&row);
    let opened = Opening {
        kind: row.media_type,
        title_id: row.title_id,
        name: name.clone(),
        poster: row.poster_url.clone(),
        entry: Some(Box::new(Entry::clone(&row))),
        isbn: None,
    };
    let bar = progress(&row).zip(manner.paint(row.status));
    let is_favorite = row.is_favorite;
    rsx! {
        div { class: "library-tile",
            Picture { path: poster(&row), fallback: symbol_of(row.media_type) }
            button {
                class: if bar.is_some() { "library-open library-over-bar" } else { "library-open" }, r#type: "button",
                onclick: move |_| nav.go(Screen::Title(Box::new(opened.clone()))),
                small { {place(&row, manner.style, words.lang())} }
                b { {name} }
            }
            if is_favorite {
                span { class: "library-heart", Icon { symbol: Symbol::Heart, size: 18 } }
            }
            if let Some((share, paint)) = bar {
                div { class: if paint.is_faint { "library-track library-faint" } else { "library-track" },
                    i { width: "{share * 100.0}%", background: "{paint.colour}" }
                }
            }
            button {
                class: "library-more", r#type: "button", aria_label: words.tr("More options"),
                onclick: move |_| library.asking.set(Some(Asking::Menu(row.clone()))),
                Icon { symbol: Symbol::More, size: 16 }
            }
        }
    }
}
