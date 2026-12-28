/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.791441
+ Revised: 	2026/12/28 07:30:16.591506
*/

//! One review.

use dioxus::prelude::*;
use renar_model_api::Review;
use renar_platform_api::Post;
use renar_ui_shared::{Symbol, use_words};

use super::store::{Asking, Shelf};
use crate::author::{Author, Face, Name};
use crate::reactions::Reactions;
use crate::share::{Share, ShareCard};
use crate::small::{SmallButton, written_on};

/// The review, its rating, and what can be done to it.
#[component]
pub fn Tile(shelf: Shelf, review: Review) -> Element {
    let words = use_words();
    let id = review.id;
    rsx! {
        article { class: "talk-tile",
            Face { author: Author::from(&review) }
            div { class: "talk-body",
                div { class: "talk-head",
                    Name { author: Author::from(&review) }
                    span { class: "talk-rating", "{review.rating}" }
                    span { class: "talk-when", {written_on(review.created_at, words)} }
                    Menu { shelf, review: review.clone() }
                }
                p { class: "talk-text", dir: "auto", {review.text.clone()} }
                div { class: "talk-actions",
                    Reactions { post: Post::Review(id), of: review.username.clone(), tally: (&review).into(), onmark: move |mark| shelf.mark(id, mark) }
                    span { class: "talk-space" }
                    Share { card: ShareCard::of_review(shelf.title(), review) }
                }
            }
        }
    }
}

/// Changing and deleting one's own, or the menu of somebody else's.
#[component]
fn Menu(shelf: Shelf, review: Review) -> Element {
    let (id, author, bad) = (review.id, review.user_id, review.reported_by_me);
    let name = review.username.clone();
    if review.mine {
        return rsx! {
            SmallButton {
                symbol: Symbol::Edit, label: "Edit", of: name.clone(),
                onclick: move |()| shelf.ask(Asking::Write(Some(Box::new(review.clone())))),
            }
            SmallButton { symbol: Symbol::Delete, label: "Delete", of: name, bad: true, onclick: move |()| shelf.ask(Asking::Delete(id)) }
        };
    }
    rsx! {
        SmallButton {
            symbol: Symbol::More, label: "More options", of: name.clone(), bad,
            onclick: move |()| shelf.ask(Asking::More { review: id, author, name: name.clone() }),
        }
    }
}
