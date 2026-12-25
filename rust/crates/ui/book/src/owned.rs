/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.403099
+ Revised: 	2026/12/25 02:50:27.403099
*/

//! What the reader keeps of a book in their library, and the button that puts it there.

use dioxus::prelude::*;
use renar_model_api::Status;
use renar_ui_home::wording::books::percent;
use renar_ui_shared::{Icon, Symbol, use_words};
use renar_ui_talk::Ratings;

use crate::editions::EditionPicker;
use crate::notes::Notes;
use crate::number::{Number, NumberField};
use crate::status::StatusPicker;
use crate::store::Book;

/// Everything of the reader's own, in the order it is used.
#[component]
pub fn Owned(book: Book) -> Element {
    let words = use_words();
    let entry = book.entry.read().clone();
    let finished = entry
        .as_ref()
        .is_some_and(|entry| entry.status == Status::Completed);
    rsx! {
        if book.other_isbn().is_some() {
            button { class: "tonal book-button", r#type: "button", disabled: book.is_busy(), onclick: move |_| book.switch_edition(),
                Icon { symbol: Symbol::Tick, size: 18 }
                {words.tr("Use this edition")}
            }
        }
        EditionPicker { book }
        StatusPicker { book }
        Progress { book }
        NumberField { book, number: Number::EditionPages }
        Ratings { title: book.title(), entry }
        Notes { book }
        if finished {
            button { class: "text book-button", r#type: "button", disabled: book.is_busy(), onclick: move |_| book.read_again(),
                Icon { symbol: Symbol::Rewatch, size: 18 }
                {words.tr("Read again")}
            }
        }
    }
}

/// The page the reader is at, and a bar of how much that is of the book when its length is known.
#[component]
fn Progress(book: Book) -> Element {
    let words = use_words();
    let entry = book.entry.read();
    let read = entry
        .as_ref()
        .and_then(|entry| percent(entry.pages_read, entry.pages_total));
    rsx! {
        div { class: "book-progress",
            NumberField { book, number: Number::Page }
            if let Some(read) = read {
                div { class: "line", role: "progressbar", aria_label: words.tr("Page"), aria_valuemin: "0", aria_valuemax: "100",
                    aria_valuenow: "{read}", aria_valuetext: "{read}%",
                    i { style: "width: {read}%" }
                }
            }
        }
    }
}

/// The way into the library.
#[component]
pub fn NotOwned(book: Book) -> Element {
    let words = use_words();
    rsx! {
        button { class: "book-filled book-button", r#type: "button", disabled: book.is_busy(), onclick: move |_| book.add(),
            Icon { symbol: Symbol::Add, size: 18 }
            {words.tr("Add to library")}
        }
        Ratings { title: book.title() }
    }
}
