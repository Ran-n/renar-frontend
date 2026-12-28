/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.062388
+ Revised: 	2026/12/28 16:33:08.722285
*/

//! The edition the reader has, and choosing it: from the book's editions, or by its ISBN.

mod list;
mod picker;

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_platform_api::ApiError;
use renar_ui_explore::{FoundBook, Isbn, IsbnEntry, use_isbn};
use renar_ui_home::wording::editions::{edition_line, edition_tag};
use renar_ui_shared::{Icon, Symbol, use_words};
use renar_ui_watch::complain;

use crate::saves::{After, Saves, use_saves};
use crate::store::Book;
use list::Editions;
use picker::{Choice, Picker, change, use_picker};

/// The entry whose edition is shown: it waits while a choice is on its way, so an edition the reader has moved off never
/// shows.
fn use_settled(book: Book, saves: &Saves<Option<Choice>>) -> Signal<Option<Entry>> {
    let saves = *saves;
    let mut settled = use_signal(|| book.entry.peek().clone());
    use_effect(move || {
        let entry = book.entry.read().clone();
        if !saves.is_saving() && *settled.peek() != entry {
            settled.set(entry);
        }
    });
    settled
}

/// Choosing an edition from the list or by its ISBN: what to call with the choice, and the ISBN's panel. Both ways close
/// once the choice is saved, and the panel when `switched` counts one more "Use this edition".
fn use_choosing(
    mut picker: Picker,
    saves: &Saves<Option<Choice>>,
    switched: Signal<u32>,
) -> (Callback<Choice>, Isbn) {
    let saves = *saves;
    let mut chosen = use_signal(|| 0_u32);
    let pick = use_callback(move |choice: Choice| {
        let done = move || {
            let mut chosen = chosen;
            chosen += 1;
        };
        let after = After {
            saved: done,
            failed: |error: &ApiError| complain(error, None),
        };
        saves.choose(Some(choice), change, after);
    });
    let isbn = use_isbn(move |found: FoundBook| pick.call(Choice::Isbn(found.isbn)));
    use_effect(move || {
        if chosen() > 0 {
            chosen.set(0);
            picker.open.set(false);
            isbn.close();
        }
    });
    // a book found later would take the place of the edition that led here
    use_effect(move || {
        if switched() > 0 {
            isbn.close();
        }
    });
    (pick, isbn)
}

/// The reader's edition on one line, and under it the ways to choose another.
#[component]
pub fn EditionPicker(book: Book, switched: Signal<u32>) -> Element {
    let words = use_words();
    let picker = use_picker(book);
    // what is chosen isn't what is shown, and choosing it again later is a new choice
    let saves = use_saves(book, None, |_| None);
    let settled = use_settled(book, &saves);
    let (pick, isbn) = use_choosing(picker, &saves, switched);
    let settled = settled.read();
    let Some(entry) = settled.as_ref() else {
        return rsx! {};
    };
    let current = entry.edition.as_ref().map(|edition| edition.edition_id);
    rsx! {
        div { class: "book-editions",
            Line { entry: entry.clone(), open: *picker.open.read(), onpress: move |()| picker.toggle() }
            if *picker.open.read() {
                Editions { picker, current,
                    onpick: move |edition| {
                        isbn.give_up(); // else a book found later would take this one's place
                        pick.call(Choice::Listed(edition));
                    },
                }
            }
            button { class: "text", r#type: "button", aria_expanded: isbn.is_shown(), onclick: move |_| isbn.toggle(),
                {words.tr("Type the ISBN")}
            }
            if isbn.is_shown() {
                IsbnEntry { isbn }
            }
        }
    }
}

#[component]
fn Line(entry: Entry, open: bool, onpress: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        button { class: "book-edition", r#type: "button", aria_expanded: open, onclick: move |_| onpress.call(()),
            span { {edition_line(&entry, words.lang())} }
            if let Some(tag) = edition_tag(entry.edition_source) {
                small { {words.tr(tag)} }
            }
            Icon { symbol: Symbol::Down, size: 18 }
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_ui_explore::Isbn;
    use renar_ui_shared::Opening;
    use renar_ui_shared::testing::use_app;
    use serde_json::json;

    use super::picker::use_picker;
    use super::{Choice, use_choosing};
    use crate::saves::use_saves;
    use crate::store::use_book;
    use crate::testing::entry;

    /// "Use this edition" left a lookup by ISBN under way, and the book it found took that edition's place.
    #[test]
    fn taking_the_edition_that_led_here_ends_a_lookup() {
        fn app() -> Element {
            use_app();
            let book = use_book(&Opening::from(entry(&json!({}))));
            let switched = use_context_provider(|| Signal::new(0));
            let saves = use_saves(book, None::<Choice>, |_| None);
            let (_, isbn) = use_choosing(use_picker(book), &saves, switched);
            use_context_provider(|| isbn);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let isbn = dom.in_scope(ScopeId::APP, consume_context::<Isbn>);
        dom.in_scope(ScopeId::APP, || isbn.toggle());
        dom.render_immediate_to_vec();
        assert!(dom.in_scope(ScopeId::APP, || isbn.is_shown()));
        dom.in_scope(ScopeId::APP, || {
            *consume_context::<Signal<u32>>().write() += 1;
        });
        dom.render_immediate_to_vec();
        assert!(!dom.in_scope(ScopeId::APP, || isbn.is_shown()));
    }
}
