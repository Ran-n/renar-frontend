/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.746579
+ Revised: 	2026/12/28 07:30:13.977314
*/

//! The posters.

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_model_i18n::fill;
use renar_platform_api::{PictureSize, sized};
use renar_ui_lists::{Tail, TailRow, is_near_the_end};
use renar_ui_shared::{
    Icon, Nav, Opening, Picture, PosterProgress, Screen, Symbol, said_of, symbol_of, use_words,
};

use crate::label::place;
use crate::manner::use_manner;
use crate::rows::Row;
use crate::store::Asking;
use crate::{Beyond, Library, Wanted};

/// As wide as a third of a phone needs.
const TILE: PictureSize = PictureSize("w342");

/// How many posters a block has: 40 rows. `styles.css` knows its height.
const BLOCK: usize = 120;

/// The scrolling grid of posters. It is cut in blocks of a known height, so a page added under thousands of posters
/// lays out its own ones and not all again.
#[component]
pub fn Shelf() -> Element {
    let library = use_context::<Library>();
    let rows = library.rows.read();
    let rows = rows.as_deref().unwrap_or_default();
    let last = rows.len() / BLOCK;
    rsx! {
        div {
            class: "library-shelf",
            onscroll: move |event| {
                library.saw(&event);
                if is_near_the_end(&event) {
                    library.load_more();
                }
            },
            // the last one is never whole, and stays the same when it becomes so: its posters aren't drawn again
            for at in 0..=last {
                div { key: "{at}", class: if at < last { "library-grid library-block" } else { "library-grid" },
                    for row in rows.iter().skip(at * BLOCK).take(BLOCK) {
                        Tile { key: "{row.id}", row: row.clone() }
                    }
                    if at == last {
                        Elsewhere {}
                    }
                }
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
    let more = said_of(words.tr("More options"), &name);
    let bar = row.progress();
    let is_favorite = row.is_favorite;
    rsx! {
        div { class: "library-tile",
            Picture { path: poster(&row), fallback: symbol_of(row.media_type) }
            button {
                class: if bar.is_some() { "library-open library-over-bar" } else { "library-open" }, r#type: "button",
                onclick: move |_| nav.go(Screen::Title(Box::new(opened.clone()))),
                small { {place(&row, manner.style, words.lang())} }
                b { dir: "auto", {name} }
            }
            if is_favorite {
                span { class: "library-heart", Icon { symbol: Symbol::Heart, size: 18, name: words.tr("Favorite") } }
            }
            if let Some(progress) = bar {
                PosterProgress { progress, kind: row.media_type }
            }
            button {
                class: "library-more", r#type: "button", aria_label: more,
                onclick: move |_| library.asking.set(Some(Asking::Menu(row.clone()))),
                Icon { symbol: Symbol::More, size: 16 }
            }
        }
    }
}
