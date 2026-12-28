/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.245327
+ Revised: 	2026/12/28 07:30:12.760140
*/

//! The reader's own notes on the book, kept when the cursor leaves them, the page is left or the app closes.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::ApiError;
use renar_ui_shared::{use_unsent, use_words};
use renar_ui_watch::complain;

use crate::saves::{After, use_leaving, use_saves};
use crate::store::Book;
use crate::typed::use_typed;

/// The longest notes the server takes.
const LONGEST: u32 = 10_000;
/// The most lines the field shows at once.
const MOST_LINES: usize = 4;
/// About as many letters as fit on a line of a phone.
const LINE: usize = 40;

/// How many lines the field needs for `text`, within its limits.
fn lines(text: &str) -> usize {
    let lines = text.split('\n').map(|line| line.chars().count() / LINE + 1);
    lines.sum::<usize>().min(MOST_LINES)
}

fn stored(entry: &Entry) -> String {
    entry.notes.clone().unwrap_or_default()
}

fn change(text: String) -> EntryChange {
    EntryChange {
        notes: Some(Some(text).filter(|text| !text.is_empty())),
        ..EntryChange::default()
    }
}

/// The notes' field. What couldn't be saved stays in it, and is sent again the next time the cursor leaves it.
#[component]
pub fn Notes(book: Book) -> Element {
    let words = use_words();
    let first = use_hook(|| book.entry.peek().as_ref().map(stored).unwrap_or_default());
    let typed = use_typed(&first);
    let saves = use_saves(book, first, stored);
    use_effect(move || {
        if let Some(entry) = &*book.entry.read() {
            typed.follow(&stored(entry));
        }
    });
    let save = move || {
        let after = After {
            saved: || {},
            failed: move |error: &ApiError| {
                typed.take_back();
                complain(error, None);
            },
        };
        saves.choose(typed.hand_over(), change, after);
    };
    use_unsent(move |()| save());
    use_leaving(&saves, move || typed.left(), change);
    let start = typed.start();
    rsx! {
        label { class: "field book-notes",
            span { {words.tr("Notes")} }
            for start in [start] {
                textarea {
                    key: "{start.round}", dir: "auto", rows: "{lines(&typed.text())}", maxlength: "{LONGEST}",
                    initial_value: start.text.clone(), oninput: move |event| typed.edited(event.value()),
                    onblur: move |_| save(),
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::EntryChange;

    use super::{change, lines};

    #[test]
    fn the_field_grows_with_the_text_up_to_a_limit() {
        assert_eq!((lines(""), lines("one"), lines("one\ntwo")), (1, 1, 2));
        assert_eq!(lines(&"long ".repeat(20)), 3);
        assert_eq!(lines(&"line\n".repeat(50)), 4);
    }

    #[test]
    fn emptied_notes_are_taken_away() {
        let cleared = EntryChange {
            notes: Some(None),
            ..EntryChange::default()
        };
        assert_eq!(change(String::new()), cleared);
    }
}
