/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/26 18:59:30.321940
+ Revised: 	2026/12/26 18:59:30.321940
*/

//! Taking a title out of the library, wherever its button is: the question before it, and telling every screen.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError};

use crate::{Change, Changes, Dialog, IconButton, Symbol, outlive, use_words};

/// Asks before the title `name` is removed. It closes before it is answered, so it is answered once.
#[component]
pub fn AskToRemove(
    name: String,
    /// Whether something the reader put in goes with it.
    loses_marks: bool,
    onclose: EventHandler,
    onremove: EventHandler,
) -> Element {
    let words = use_words();
    let title = fill(words.tr(r#"Remove "{title}"?"#), &[("title", &name)]);
    rsx! {
        Dialog {
            title, onclose,
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| onclose.call(()) }
                span { class: "warns",
                    IconButton { symbol: Symbol::DeleteForever, label: "Remove",
                        onclick: move |_| {
                            onclose.call(());
                            onremove.call(());
                        },
                    }
                }
            },
            if loses_marks {
                p { class: "warns",
                    {words.tr("This will also erase its logged progress and rating — this can't be undone.")}
                }
            }
        }
    }
}

/// Takes `entry` out of the library, to the end even when the screen that asked closes meanwhile, and tells every
/// screen. One that another device removed first is simply gone.
///
/// # Errors
/// What the server or the way to it failed with.
pub async fn remove_from_library(entry: i64) -> Result<(), ApiError> {
    let (api, changes) = (consume_context::<Api>(), consume_context::<Changes>());
    let removing = outlive(async move {
        let removed = match api.remove_entry(entry).await {
            Err(error) if error.is_missing() => Ok(()),
            answer => answer,
        };
        if removed.is_ok() {
            changes.note(Change::Removed(entry));
        }
        removed
    });
    removing.await.unwrap_or(Ok(()))
}
