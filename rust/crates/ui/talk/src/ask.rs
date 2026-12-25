/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.511120
+ Revised: 	2026/12/25 02:50:43.511120
*/

//! "Are you sure?" for what can't be undone.

use dioxus::prelude::*;
use renar_ui_shared::{Dialog, use_words};

/// Asks `title`; `action` is what the button that says yes is called. Both are already translated.
#[component]
pub fn Ask(title: String, action: String, onyes: EventHandler, onclose: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        Dialog {
            title, onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button {
                    class: "text talk-danger", r#type: "button",
                    onclick: move |_| {
                        onclose.call(());
                        onyes.call(());
                    },
                    {action}
                }
            },
            p { {words.tr("This can't be undone.")} }
        }
    }
}
