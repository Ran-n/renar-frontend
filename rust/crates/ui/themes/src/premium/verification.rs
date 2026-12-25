/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.995594
+ Revised: 	2026/12/25 02:50:45.995594
*/

//! Asking for the verified mark.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_api::Api;
use renar_ui_auth::{ended, remember_saved};
use renar_ui_profile::Verified;
use renar_ui_shared::{Icon, IconButton, Symbol, Toasts, Words, use_words};

use super::Part;

/// Where the request for the mark is.
#[component]
pub fn Verification(user: User) -> Element {
    let words = use_words();
    let about = words.tr("Verification is a Premium add-on for public figures: opt in and your badge upgrades from Premium to Verified.");
    rsx! {
        Part { label: "Verification",
            if user.verified {
                div { class: "themes-row",
                    Verified { size: 20 }
                    span { {words.tr("Your account is verified")} }
                }
            } else {
                Request { is_asked: user.verification_requested }
            }
            p { class: "dim", {about} }
        }
    }
}

/// The way to ask for the mark, or to take the request back.
#[component]
fn Request(is_asked: bool) -> Element {
    let words = use_words();
    let mut busy = use_signal(|| false);
    let wish = if is_asked { Wish::TakeBack } else { Wish::Make };
    let change = move |_: MouseEvent| {
        busy.set(true);
        spawn(async move {
            send(wish, words).await;
            busy.set(false);
        });
    };
    rsx! {
        if is_asked {
            div { class: "themes-row",
                span { {words.tr("Verification request pending")} }
                if busy() {
                    IconButton { symbol: Symbol::Clear, label: "Withdraw request" }
                } else {
                    IconButton { symbol: Symbol::Clear, label: "Withdraw request", onclick: change }
                }
            }
        } else {
            button { class: "themes-button", r#type: "button", disabled: busy(), onclick: change,
                Icon { symbol: Symbol::Verified, size: 18 }
                {words.tr("Request verification")}
            }
        }
    }
}

/// What a press does with the request.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Wish {
    Make,
    TakeBack,
}

async fn send(wish: Wish, words: Words) {
    let api = consume_context::<Api>();
    let answer = match wish {
        Wish::Make => api.request_verification().await,
        Wish::TakeBack => api.withdraw_verification().await,
    };
    match answer {
        Ok(user) => remember_saved(user),
        Err(error) if ended(&error) => {}
        Err(error) => consume_context::<Toasts>().complain(words.error(&error)),
    }
}
