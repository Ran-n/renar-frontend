/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.675609
+ Revised: 	2026/12/25 02:50:44.675609
*/

//! The reviews under a title: longer texts with a rating, by the readers who may write them. The others see no button
//! to write one, and no reason either.

mod composer;
mod store;
mod tile;

use dioxus::prelude::*;
use renar_platform_api::{Post, Thread, TitleRef};
use renar_ui_shared::{Account, Icon, Loading, Symbol, use_words};

use crate::ask::Ask;
use crate::failure::Failure;
use crate::identity::identity;
use crate::{BlockDialog, ReportDialog};
use composer::Composer;
use store::{Asking, Shelf, use_shelf};
use tile::Tile;

/// The reviews of `title`.
#[component]
pub fn Reviews(title: TitleRef) -> Element {
    let of = Thread {
        title,
        episode: None,
    };
    // another title's are others, built afresh: only a list tells its rows apart by key
    rsx! {
        for of in [of] {
            Section { key: "{identity(&of)}", title: of.title }
        }
    }
}

#[component]
fn Section(title: TitleRef) -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let shelf = use_shelf(&title);
    let can_write = use_memo(move || {
        let may = account.user().is_some_and(|user| user.can_review);
        may && shelf.rows.read().is_some() && !shelf.has_mine()
    });
    rsx! {
        section { class: "talk",
            if can_write() {
                button { class: "talk-outlined", r#type: "button", onclick: move |_| shelf.ask(Asking::Write(None)),
                    Icon { symbol: Symbol::Review, size: 18 }
                    {words.tr("Write a review")}
                }
            }
            Rows { shelf }
            for asking in shelf.asking.read().iter().cloned() {
                Asked { key: "{asking:?}", shelf, asking }
            }
        }
    }
}

#[component]
fn Rows(shelf: Shelf) -> Element {
    let words = use_words();
    if *shelf.failed.read() {
        return rsx! { Failure { text: words.tr("Could not load reviews"), onretry: move |()| shelf.retry() } };
    }
    match &*shelf.rows.read() {
        None => rsx! { Loading {} },
        Some(rows) if rows.is_empty() => {
            rsx! { p { class: "talk-none", {words.tr("No reviews yet")} } }
        }
        Some(rows) => rsx! {
            div { class: "talk-rows",
                for row in rows {
                    Tile { key: "{row.id}", shelf, review: row.clone() }
                }
            }
        },
    }
}

#[component]
fn Asked(shelf: Shelf, asking: Asking) -> Element {
    let words = use_words();
    let this = asking.clone();
    let close = move |()| shelf.answered(&this);
    match asking {
        Asking::Write(review) => rsx! {
            Composer { shelf, review: review.map(|review| *review), onclose: close }
        },
        Asking::Delete(review) => rsx! {
            Ask {
                title: words.tr("Delete your review?"), action: words.tr("Delete"),
                onyes: move |()| shelf.delete(review), onclose: close,
            }
        },
        Asking::Block { author, name } => rsx! {
            BlockDialog { user: author, username: name, onblocked: move |()| shelf.reload(), onclose: close }
        },
        Asking::More {
            review,
            author,
            name,
        } => rsx! { More { shelf, review, author, name, onclose: close } },
    }
}

#[component]
fn More(shelf: Shelf, review: i64, author: i64, name: String, onclose: EventHandler) -> Element {
    let reported = use_memo(move || {
        let rows = shelf.rows.read();
        rows.iter()
            .flatten()
            .any(|row| row.id == review && row.reported_by_me)
    });
    rsx! {
        ReportDialog {
            post: Post::Review(review), reported: reported(),
            onreported: move |now| shelf.report(review, now), onclose,
            onblock: move |()| {
                shelf.ask(Asking::Block { author, name: name.clone() });
                onclose.call(());
            },
        }
    }
}
