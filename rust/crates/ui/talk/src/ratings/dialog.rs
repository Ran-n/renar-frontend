/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.326332
+ Revised: 	2026/12/25 02:50:44.326332
*/

//! The dialog that gives something a rating.

use dioxus::prelude::*;
use renar_ui_shared::{Dialog, IconButton, Symbol};

use super::gauge::{Gauge, use_grade};

/// Gives a rating, starting at `current`. `onsave` gets it, or `None` to take away the one there was; `title` is
/// already translated.
#[component]
pub fn RatingDialog(
    title: String,
    current: Option<i32>,
    onsave: EventHandler<Option<i32>>,
    onclose: EventHandler,
) -> Element {
    let grade = use_grade(current);
    rsx! {
        Dialog {
            title, onclose,
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| onclose.call(()) }
                if current.is_some() {
                    IconButton { symbol: Symbol::Delete, label: "Remove rating",
                        onclick: move |_| {
                            onclose.call(());
                            onsave.call(None);
                        },
                    }
                }
                IconButton { symbol: Symbol::Tick, label: "Save",
                    onclick: move |_| {
                        let Some(rating) = grade.to_save() else { return };
                        onclose.call(());
                        onsave.call(Some(rating));
                    },
                }
            },
            Gauge { grade }
        }
    }
}
