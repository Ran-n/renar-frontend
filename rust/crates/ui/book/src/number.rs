/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.288050
+ Revised: 	2026/12/28 05:51:18.065805
*/

//! The two numbers a reader types about a book: the page they are at, and how many pages their edition has.

mod kind;

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_platform_api::ApiError;
use renar_ui_shared::{Words, use_unsent, use_words};
use renar_ui_talk::is_over;

use crate::saves::{After, Saves, use_leaving, use_saves};
use crate::store::Book;
use crate::typed::{Typed, use_typed};
pub use kind::Number;
use kind::{Reading, written};

/// A field for one of the numbers.
#[derive(Clone, Copy)]
struct NumberState {
    book: Book,
    number: Number,
    typed: Typed,
    saves: Saves<Option<i32>>,
    problem: Signal<Option<String>>,
    words: Words,
}

fn use_number(book: Book, number: Number) -> NumberState {
    let stored = move |entry: &Entry| number.stored(entry);
    let first = use_hook(|| written(book.entry.peek().as_ref().and_then(stored)));
    let typed = use_typed(&first);
    use_effect(move || {
        if let Some(entry) = &*book.entry.read() {
            typed.follow(&written(stored(entry)));
        }
    });
    NumberState {
        book,
        number,
        typed,
        saves: use_saves(book, None, stored),
        problem: use_signal(|| None),
        words: use_words(),
    }
}

impl NumberState {
    /// Saves what is typed, or says why it can't be. The same number again sends nothing.
    fn save(mut self) {
        let Reading::Number(number) = self.number.read(&self.typed.hand_over()) else {
            let problem = self.words.tr("Enter a page number");
            self.problem.set(Some(problem.to_owned()));
            return;
        };
        self.problem.set(None);
        let field = self.number;
        let after = After {
            saved: move || self.saved(number),
            failed: move |error: &ApiError| self.failed(error),
        };
        self.saves
            .choose(number, move |number| field.change(number), after);
    }

    /// The number typed and not saved yet, if it is one.
    #[expect(clippy::option_option, reason = "an emptied field is typed too")]
    fn left(self) -> Option<Option<i32>> {
        match self.number.read(&self.typed.left()?) {
            Reading::Number(number) => Some(number),
            Reading::Wrong => None,
        }
    }

    fn failed(mut self, error: &ApiError) {
        self.typed.take_back();
        if !is_over(error) {
            self.problem.set(Some(self.words.error(error)));
        }
    }

    /// The field shows the number the server has, unless another was typed meanwhile.
    fn saved(self, sent: Option<i32>) {
        let entry = self.book.entry.peek();
        let Some(stored) = entry.as_ref().map(|entry| self.number.stored(entry)) else {
            return;
        };
        let typed = self.number.read(&self.typed.now());
        if typed == Reading::Number(sent) || typed == Reading::Number(stored) {
            self.typed.write(&written(stored));
        } else {
            self.save(); // what was typed while this one was on its way
        }
    }
}

/// The field for `number`, saved with Enter and when the cursor leaves it or the page is left.
#[component]
pub fn NumberField(book: Book, number: Number) -> Element {
    let field = use_number(book, number);
    use_unsent(move |()| field.save());
    use_leaving(
        &field.saves,
        move || field.left(),
        move |typed| number.change(typed),
    );
    let words = field.words;
    let problem = field.problem.read().clone();
    let is_wrong = problem.is_some();
    let entry = book.entry.read();
    let suffix = entry.as_ref().and_then(|entry| number.suffix(entry, words));
    let name = words.tr(number.label());
    let start = field.typed.start();
    rsx! {
        form {
            class: "book-number",
            onsubmit: move |event| {
                event.prevent_default();
                field.save();
            },
            label { class: if is_wrong { "field wrong" } else { "field" },
                if number == Number::Page {
                    b { {name} }
                } else {
                    span { {name} }
                }
                for start in [start] {
                    input {
                        key: "{start.round}", r#type: "text", inputmode: "numeric", enterkeyhint: "done",
                        autocomplete: "off", aria_label: name, aria_invalid: is_wrong,
                        initial_value: start.text.clone(), oninput: move |event| field.typed.edited(event.value()),
                        onblur: move |_| field.save(),
                    }
                }
                if let Some(suffix) = suffix {
                    small { {suffix} }
                }
            }
            if let Some(problem) = problem {
                p { class: "book-wrong", role: "alert", {problem} }
            }
        }
    }
}
