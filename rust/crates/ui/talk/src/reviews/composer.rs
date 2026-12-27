/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.714852
+ Revised: 	2026/12/27 23:47:06.600715
*/

//! Writing a review: a rating and a text.

use dioxus::prelude::*;
use renar_model_api::Review;
use renar_platform_api::Api;
use renar_ui_shared::{Dialog, IconButton, Symbol, use_words};

use super::store::{Asking, Shelf};
use crate::home::Job;
use crate::ratings::{Gauge, use_grade};

/// Sends the review `written` with `rating`, in the place of `old` when there is one.
fn send(shelf: Shelf, old: Option<Review>, written: String, rating: i32) {
    let title = shelf.title();
    let id = old.as_ref().map(|review| review.id);
    let asking = Asking::Write(old.map(Box::new));
    let call = move |api: Api| async move {
        match id {
            Some(id) => api.edit_review(id, &written, rating).await,
            None => api.post_review(&title, &written, rating).await,
        }
    };
    // the reviews are loaded again even when the dialog was closed meanwhile
    shelf.home.once(Job::Review, call, move |_| {
        shelf.answered(&asking);
        shelf.reload();
    });
}

/// Writes a review for `shelf`, or changes `review`. It closes once the server has it; a failure is told and leaves
/// everything as it was typed.
#[component]
pub fn Composer(shelf: Shelf, review: Option<Review>, onclose: EventHandler) -> Element {
    let words = use_words();
    let grade = use_grade(review.as_ref().map(|review| review.rating));
    let start = use_hook(|| {
        review
            .as_ref()
            .map(|review| review.text.clone())
            .unwrap_or_default()
    });
    let mut text = use_signal(|| start.clone());
    let is_old = review.is_some();
    let save = move |_| {
        let written = text.peek().trim().to_owned();
        if let Some(rating) = grade.to_save() {
            send(shelf, review.clone(), written, rating);
        }
    };
    let is_empty = text.read().trim().is_empty();
    let hint = words.tr("Write your review…");
    rsx! {
        Dialog {
            title: if is_old { words.tr("Edit review") } else { words.tr("Write a review") }, onclose,
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Close", onclick: move |_| onclose.call(()) }
                button { class: "text", r#type: "button", disabled: is_empty || shelf.home.is_busy(Job::Review), onclick: save,
                    {words.tr("Save")}
                }
            },
            Gauge { grade }
            textarea {
                class: "talk-box talk-review", rows: "6", placeholder: hint, aria_label: hint, initial_value: start.clone(),
                oninput: move |event| text.set(event.value()),
            }
        }
    }
}
