/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.403099
+ Revised: 	2026/12/28 16:33:08.813535
*/

//! What the reader keeps of a book in their library, and the button that puts it there.

use dioxus::prelude::*;
use renar_model_api::{Entry, Kind, Status};
use renar_ui_shared::{AskToRemove, Icon, IconButton, PageProgress, Symbol, use_words};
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
    let mut switched = use_signal(|| 0_u32);
    let finished = entry
        .as_ref()
        .is_some_and(|entry| entry.status == Status::Completed);
    rsx! {
        if book.other_isbn().is_some() {
            button { class: "tonal book-button", r#type: "button", disabled: book.is_busy(),
                onclick: move |_| {
                    switched += 1;
                    book.switch_edition();
                },
                Icon { symbol: Symbol::Tick, size: 18 }
                {words.tr("Use this edition")}
            }
        }
        EditionPicker { book, switched }
        div { class: "book-standing",
            StatusPicker { book }
            Remove { book }
        }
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

/// Takes the book out of the library, once the reader says so.
#[component]
fn Remove(book: Book) -> Element {
    let mut asks = use_signal(|| false);
    let entry = book.entry.read();
    rsx! {
        IconButton { symbol: Symbol::Delete, label: "Remove from library", onclick: move |_| asks.set(true) }
        if asks() {
            AskToRemove {
                name: book.facts().title, loses_marks: entry.as_ref().is_some_and(Entry::has_marks),
                onclose: move |()| asks.set(false), onremove: move |()| book.remove(),
            }
        }
    }
}

/// The page the reader is at, and a bar of how much that is of the book when its length is known.
#[component]
fn Progress(book: Book) -> Element {
    let entry = book.entry.read();
    let progress = entry.as_ref().and_then(Entry::progress);
    rsx! {
        div { class: "book-progress",
            NumberField { book, number: Number::Page }
            if let Some(progress) = progress {
                PageProgress { progress, kind: Kind::Book }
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
