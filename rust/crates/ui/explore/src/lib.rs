/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.869131
+ Revised: 	2026/12/25 02:50:28.869131
*/

//! Explore: a search over every film, series and book, what is trending and popular, and adding any of it to the
//! library. Also the way from a book's ISBN, typed or scanned, to the book ([`IsbnEntry`]), which other screens can use.

mod adding;
mod ask;
mod card;
mod controls;
mod fetch;
mod grade;
mod handed;
mod isbn;
mod load;
mod owned;
mod results;
mod store;
mod typed;

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_platform_scanner::available;
use renar_ui_shared::{IconButton, Nav, Opening, Screen, Symbol, use_words};

use controls::{Feeds, SearchBox, Tabs};
pub use handed::Handed;
pub use isbn::{FoundBook, Isbn, IsbnEntry, use_isbn};
use results::Results;
use store::{Explore, use_explore};

/// The screen's own rules, after the shared ones.
pub const STYLES: &str = include_str!("styles.css");

/// The Explore screen, without the tab bar under it.
#[component]
pub fn ExploreScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let explore = use_explore();
    let isbn = use_isbn(move |book| nav.go(Screen::Title(Box::new(opening(book)))));
    // the button that opens the panel is only among the books
    use_effect(move || {
        if !explore.shows_books() {
            isbn.put_away();
        }
    });
    rsx! {
        header { class: "bar",
            IconButton { symbol: Symbol::Home, label: "Home", onclick: move |_| nav.go(Screen::Home) }
            h1 { {words.tr("Explore")} }
        }
        SearchBox {}
        Tabs {}
        div { class: "explore-feeds",
            Feeds {}
            Barcode { isbn }
        }
        if explore.shows_books() && isbn.is_shown() {
            div { class: "explore-isbn",
                IsbnEntry { isbn, docked: available(), onsearch: move |()| explore.typed.focus() }
            }
        }
        Results {}
    }
}

/// Opens the camera where there is one, and the field to type an ISBN in where there isn't.
#[component]
fn Barcode(isbn: Isbn) -> Element {
    let explore = use_context::<Explore>();
    if !explore.shows_books() {
        return rsx! {};
    }
    rsx! {
        if available() {
            IconButton { symbol: Symbol::Barcode, label: "Scan barcode", onclick: move |_| isbn.scan() }
        } else {
            IconButton { symbol: Symbol::Barcode, label: "Type the ISBN", onclick: move |_| isbn.toggle() }
        }
    }
}

/// The page of a book found by its ISBN, with that edition's cover.
fn opening(book: FoundBook) -> Opening {
    Opening {
        isbn: Some(book.isbn),
        kind: Kind::Book,
        title_id: Some(book.title.id),
        name: book.title.title,
        poster: book.edition.poster_url.or(book.title.poster_url),
        entry: None,
    }
}
