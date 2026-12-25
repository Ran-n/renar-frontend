/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.592108
+ Revised: 	2026/12/25 02:50:43.592108
*/

//! Blocking a reader. It is asked first: it ends the follows both ways, and undoing it doesn't bring them back.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_shared::{Dialog, Toasts, use_words};

use crate::failure::complain_of_post;
use crate::home::see_through;

/// Blocks `user` and says `done`. Whether it did.
async fn block(user: i64, done: String) -> bool {
    let api = consume_context::<Api>();
    match see_through(async move { api.block(user).await }).await {
        Some(Ok(())) => {
            consume_context::<Toasts>().say(done);
            true
        }
        Some(Err(error)) => {
            complain_of_post(&error);
            false
        }
        None => false,
    }
}

/// Asks whether to block the reader `user`, called `username`, and does it. `onblocked` runs once it is done; a failure
/// is told and changes nothing. `onclose` runs last, whatever happened.
#[component]
pub fn BlockDialog(
    user: i64,
    username: String,
    onblocked: EventHandler,
    onclose: EventHandler,
) -> Element {
    let words = use_words();
    let mut sending = use_signal(|| false);
    let mut left = use_signal(|| false);
    let named = [("username", username.as_str())];
    let title = fill(words.tr("Block {username}?"), &named);
    let done = fill(words.tr("{username} blocked"), &named);
    let send = move |()| {
        if sending() {
            return;
        }
        sending.set(true);
        let blocking = block(user, done.clone());
        spawn(async move {
            if blocking.await {
                onblocked.call(());
            }
            onclose.call(());
        });
    };
    // a dialog closed while the block is on its way stays to hear the answer, unseen
    let close = move |()| {
        if sending() {
            left.set(true);
        } else {
            onclose.call(());
        }
    };
    if left() {
        return rsx! {};
    }
    rsx! {
        Question { title, sending: sending(), onyes: send, onclose: close }
    }
}

#[component]
fn Question(title: String, sending: bool, onyes: EventHandler, onclose: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        Dialog {
            title, onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button { class: "text talk-danger", r#type: "button", disabled: sending, onclick: move |_| onyes.call(()),
                    {words.tr("Block")}
                }
            },
            p { {words.tr("You won't see each other's comments, reviews or profile, and you'll stop following each other.")} }
        }
    }
}
