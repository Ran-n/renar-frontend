/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.714852
+ Revised: 	2026/12/28 07:30:16.531179
*/

//! Writing a review: a rating and a text. What is half written stays for the next time when the dialog is closed.

use dioxus::prelude::*;
use renar_model_api::Review;
use renar_platform_api::{Api, TitleRef};
use renar_ui_shared::{Account, Dialog, IconButton, Symbol, half_done, use_half_done, use_words};

use super::store::{Asking, Shelf};
use crate::home::Job;
use crate::ratings::{Gauge, number_of, use_grade_from};

/// Which review of whom is being written.
#[derive(Debug, Clone, PartialEq)]
struct Which {
    reader: Option<i64>,
    title: TitleRef,
    /// The one being changed; `None` for a new one.
    review: Option<i64>,
}

/// What is in the dialog, as typed.
#[derive(Debug, Clone, PartialEq)]
struct Written {
    text: String,
    rating: String,
}

impl Written {
    fn of(review: Option<&Review>) -> Self {
        Self {
            text: review.map_or_else(String::new, |review| review.text.clone()),
            rating: number_of(review.map(|review| review.rating)),
        }
    }
}

/// Sends what is `written` with `rating`, in the place of `old` when there is one. Once the server has it, it is no
/// longer half done.
fn send(shelf: Shelf, old: Option<Review>, (which, written): (Which, Written), rating: i32) {
    let asking = Asking::Write(old.map(Box::new));
    let drafts = half_done();
    let call = move |api: Api| async move {
        let text = written.text.trim();
        let answer = match which.review {
            Some(id) => api.edit_review(id, text, rating).await,
            None => api.post_review(&which.title, text, rating).await,
        };
        answer.inspect(|_| drafts.done(&which, &written))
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
    let account = use_context::<Account>();
    let which = use_hook(|| Which {
        reader: account.now().map(|user| user.id),
        title: shelf.title(),
        review: review.as_ref().map(|review| review.id),
    });
    let original = Written::of(review.as_ref());
    let start = use_hook(|| half_done().get(&which).unwrap_or_else(|| original.clone()));
    let grade = use_grade_from(&start.rating);
    let mut text = use_signal(|| start.text.clone());
    let now = move || Written {
        text: text.read().clone(),
        rating: grade.number(),
    };
    use_half_done(which.clone(), original, now);
    let is_old = review.is_some();
    let save = move |_| {
        if let Some(rating) = grade.to_save() {
            send(shelf, review.clone(), (which.clone(), now()), rating);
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
                class: "talk-box talk-review", dir: "auto", rows: "6", placeholder: hint, aria_label: hint, initial_value: start.text.clone(),
                oninput: move |event| text.set(event.value()),
            }
        }
    }
}
