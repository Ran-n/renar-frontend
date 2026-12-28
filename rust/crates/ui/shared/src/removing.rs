/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/26 18:59:30.321940
+ Revised: 	2026/12/28 07:56:19.196626
*/

//! Taking a title out of the library, wherever its button is: the question before it, and telling every screen.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError};

use crate::entries::end_entry;
use crate::{Change, Changes, Dialog, IconButton, Symbol, use_words};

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
                    {words.tr("This will also erase its logged progress and rating. It can't be undone.")}
                }
            }
        }
    }
}

/// Takes `entry` out of the library after what was asked of it before, to the end even when the screen that asked closes meanwhile, and tells every
/// screen. One that another device removed first is simply gone. `complain` tells the reader why it stayed; it runs in
/// the app's scope, so it is heard on whatever screen is open by then.
pub async fn remove_from_library(entry: i64, complain: fn(&ApiError)) {
    let (api, changes) = (consume_context::<Api>(), consume_context::<Changes>());
    let removing = async move {
        match api.remove_entry(entry).await {
            Err(error) if !error.is_missing() => {
                complain(&error);
                false
            }
            _ => {
                changes.note(Change::Removed(entry));
                true
            }
        }
    };
    end_entry(entry, removing).await;
}
