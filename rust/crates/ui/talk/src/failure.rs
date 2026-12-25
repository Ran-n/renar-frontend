/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.039714
+ Revised: 	2026/12/25 02:50:44.039714
*/

//! What failed, in the page.

use dioxus::prelude::*;
use renar_platform_api::ApiError;
use renar_ui_shared::{Icon, Symbol, Toasts, Words, use_words};
use renar_ui_watch::complain;

/// A part that couldn't be loaded: why, and a button to load it again.
#[component]
pub fn Failure(text: String, onretry: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        div { class: "talk-failure",
            p { role: "alert", {text} }
            button { class: "talk-outlined", r#type: "button", onclick: move |_| onretry.call(()),
                Icon { symbol: Symbol::Refresh, size: 18 }
                {words.tr("Try again")}
            }
        }
    }
}

/// Whether `error` says that the session ended: the reader is on the way to signing in, and nothing else is said.
#[must_use]
pub fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}

/// Says why something the reader did to a post failed: it may have been deleted since it was drawn.
pub fn complain_of_post(error: &ApiError) {
    if error.is_missing() {
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.tr("That was deleted meanwhile."));
    } else {
        complain(error, None);
    }
}
