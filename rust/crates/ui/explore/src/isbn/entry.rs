/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.755434
+ Revised: 	2026/12/25 02:50:28.755434
*/

//! The ISBN panel as it is drawn.

use dioxus::prelude::*;
use renar_platform_scanner::available;
use renar_ui_shared::{Icon, IconButton, Loading, Symbol, use_words};

use super::state::{Isbn, Outcome};
use crate::typed::TypedField;

/// The field for an ISBN, its button, and what came of it.
#[component]
pub fn IsbnEntry(
    isbn: Isbn,
    /// The screen opens the camera with a button of its own: this one can be closed instead.
    #[props(default)]
    docked: bool,
    /// Where to look for the book by its title, on a screen that has such a search.
    onsearch: Option<EventHandler>,
) -> Element {
    let words = use_words();
    rsx! {
        form {
            class: "explore-entry",
            onsubmit: move |event| {
                event.prevent_default();
                isbn.look_up();
            },
            div { class: "explore-code",
                TypedField { typed: isbn.typed, name: words.tr("Type the ISBN"), keyboard: "numeric" }
                if docked {
                    IconButton { symbol: Symbol::Clear, label: "Close", onclick: move |_| isbn.close() }
                }
            }
            button { class: "tonal", r#type: "submit",
                Icon { symbol: Symbol::Search, size: 18 }
                {words.tr("Look up")}
            }
            if !docked && available() {
                IconButton { symbol: Symbol::Barcode, label: "Scan barcode", onclick: move |_| isbn.scan() }
            }
        }
        Said { isbn, onsearch }
    }
}

#[component]
fn Said(isbn: Isbn, onsearch: Option<EventHandler>) -> Element {
    let words = use_words();
    let wrong = |text: String| rsx! { p { class: "explore-wrong", role: "alert", {text} } };
    match &*isbn.outcome.read() {
        Outcome::Quiet => rsx! {},
        Outcome::Looking => rsx! { div { class: "explore-looking", Loading {} } },
        Outcome::Refused(why) => wrong(why.clone()),
        Outcome::NoScan(why) => wrong(words.tr(why).to_owned()),
        Outcome::Unknown => rsx! {
            {wrong(words.tr("No book with that ISBN").to_owned())}
            if let Some(onsearch) = onsearch {
                button { class: "explore-text", r#type: "button", onclick: move |_| onsearch.call(()),
                    {words.tr("Search by title")}
                }
            }
        },
    }
}
