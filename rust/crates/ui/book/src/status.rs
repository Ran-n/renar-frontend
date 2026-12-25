/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.536573
+ Revised: 	2026/12/25 10:20:09.261765
*/

//! Where the reader is with the book: to read, reading, read.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange, Status};
use renar_platform_api::ApiError;
use renar_ui_home::wording::books::status_label;
use renar_ui_shared::{Dialog, Icon, Symbol, use_words};
use renar_ui_watch::complain;

use crate::saves::{After, use_saves};
use crate::store::Book;

/// The statuses in the order they are offered.
const STATUSES: [Status; 5] = [
    Status::WantToWatch,
    Status::Watching,
    Status::Paused,
    Status::Completed,
    Status::Dropped,
];

const fn stored(entry: &Entry) -> Status {
    entry.status
}

fn change(status: Status) -> EntryChange {
    EntryChange {
        status: Some(Some(status)),
        ..EntryChange::default()
    }
}

/// The status, and the dialog to choose another. The choice shows at once, and the last saved one again if it fails.
#[component]
pub fn StatusPicker(book: Book) -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    let saves = use_saves(book, Status::WantToWatch, stored);
    let now = saves.value();
    let pick = use_callback(move |status| {
        open.set(false);
        let after = After {
            saved: || {},
            failed: |error: &ApiError| complain(error, None),
        };
        saves.choose(status, change, after);
    });
    rsx! {
        button { class: "field book-status", r#type: "button", aria_haspopup: "dialog", onclick: move |_| open.set(true),
            span { {words.tr("Status")} }
            b { {words.tr(status_label(now))} }
            Icon { symbol: Symbol::Down }
        }
        if open() {
            Dialog {
                title: words.tr("Status"), onclose: move |()| open.set(false),
                actions: rsx! {
                    button { class: "text", r#type: "button", onclick: move |_| open.set(false), {words.tr("Close")} }
                },
                div { class: "options",
                    for status in STATUSES {
                        button { key: "{status:?}", r#type: "button", aria_pressed: status == now, onclick: move |_| pick.call(status),
                            span { {words.tr(status_label(status))} }
                            if status == now {
                                Icon { symbol: Symbol::Tick, size: 18 }
                            }
                        }
                    }
                }
            }
        }
    }
}
