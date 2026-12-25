/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.777114
+ Revised: 	2026/12/25 02:17:08.777114
*/

//! An authenticator's recovery codes, shown once right after they are made. The server keeps only their hashes, so this
//! is the one chance to save them.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Symbol, Toasts, Words, copy, use_words};

/// Copies `text` and says whether it worked.
pub fn copy_and_say(text: String, words: Words) {
    spawn(async move {
        let toasts = consume_context::<Toasts>();
        if copy(&text).await {
            toasts.say(words.tr("Copied to clipboard"));
        } else {
            toasts.complain(words.tr("Something went wrong"));
        }
    });
}

/// The `codes`, a way to copy them, and "I saved them", the only way on. `busy` while `onsaved`'s work is under way: a
/// failed one leaves the codes on screen.
#[component]
pub fn RecoveryCodes(
    codes: Vec<String>,
    #[props(default)] busy: bool,
    onsaved: EventHandler,
) -> Element {
    let words = use_words();
    let all = codes.join("\n");
    rsx! {
        div { class: "auth-steps",
            h2 { {words.tr("Recovery codes")} }
            p {
                {words.tr("Each of these codes signs you in once if you lose your authenticator. Keep them somewhere safe: they are shown only now.")}
            }
            div { class: "auth-codes",
                for code in codes {
                    code { key: "{code}", {code.clone()} }
                }
            }
            button { class: "text auth-copy", r#type: "button", onclick: move |_| copy_and_say(all.clone(), words),
                Icon { symbol: Symbol::Copy, size: 18 }
                span { {words.tr("Copy")} }
            }
            button { class: "auth-filled", r#type: "button", disabled: busy, aria_busy: busy,
                onclick: move |_| onsaved.call(()),
                {words.tr("I saved them")}
            }
        }
    }
}
