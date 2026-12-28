/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.443392
+ Revised: 	2026/12/28 07:30:12.887184
*/

//! The page itself, from the cover down to the discussions.

use dioxus::prelude::*;
use renar_ui_home::wording::books::pages_text;
use renar_ui_shared::{IconButton, Loading, Nav, Opening, Picture, Symbol, use_words};
use renar_ui_talk::Failure;
use renar_ui_watch::use_here;

use crate::activity::Activity;
use crate::on_screen::OnScreen;
use crate::owned::{NotOwned, Owned};
use crate::store::{Book, Known, use_book};

/// The most genres shown.
const GENRES: usize = 6;

/// The page of the book `opening`. One found by its ISBN is added in that edition, and one the reader has already can
/// change to it.
#[component]
pub fn BookPage(opening: Opening) -> Element {
    let _ = use_here(); // for the parts drawn in it
    let words = use_words();
    let nav = use_context::<Nav>();
    let book = use_book(&opening);
    let title = book.title();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr("Book")} }
            }
            div { class: "page book-page",
                Cover { book }
                About { book }
                if let Some(id) = title.id {
                    OnScreen { title: id }
                }
                Mine { book }
                Activity { title }
            }
        }
    }
}

/// The cover and the book's facts.
#[component]
fn Cover(book: Book) -> Element {
    let words = use_words();
    let facts = book.facts();
    rsx! {
        div { class: "book-head",
            div { class: "book-cover", Picture { path: facts.cover, fallback: Symbol::Book } }
            div { class: "book-facts",
                h2 { dir: "auto", {facts.title} }
                p { class: "book-kind", {words.tr("Book")} }
                if let Some(year) = facts.year {
                    p { "{year}" }
                }
                if !facts.authors.is_empty() {
                    p { class: "book-authors", dir: "auto", {facts.authors} }
                }
                if let Some(pages) = facts.pages {
                    p { {pages_text(pages, words.lang())} }
                }
            }
        }
    }
}

/// What it is about and its genres.
#[component]
fn About(book: Book) -> Element {
    let words = use_words();
    let details = book.details.read();
    let Some(details) = details.as_ref() else {
        return rsx! {};
    };
    let overview = details.overview.clone().filter(|text| !text.is_empty());
    rsx! {
        if let Some(overview) = overview {
            p { class: "book-about", dir: "auto", {overview} }
        }
        if !details.genres.is_empty() {
            div { class: "book-genres",
                for genre in details.genres.iter().take(GENRES) {
                    span { key: "{genre}", {words.genre(genre)} }
                }
            }
        }
    }
}

/// The reader's part, once it is known whether the book is theirs.
#[component]
fn Mine(book: Book) -> Element {
    let is_owned = book.entry.read().is_some();
    let known = book.known.read();
    match &*known {
        Known::Waiting => rsx! { div { class: "book-waiting", Loading {} } },
        Known::Failed(why) => {
            rsx! { Failure { text: why.clone(), onretry: move |()| book.retry() } }
        }
        Known::Loaded if is_owned => rsx! { Owned { book } },
        Known::Loaded => rsx! { NotOwned { book } },
    }
}
