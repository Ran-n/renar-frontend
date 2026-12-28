/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.832683
+ Revised: 	2026/12/28 12:37:32.215803
*/

//! The state of the ISBN panel: what is typed, what came of it, and the camera.

use dioxus::core::{ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::{Details, Edition, IsbnLookup};
use renar_platform_api::{Api, ApiError};
use renar_platform_scanner::{Look, Scan, ScanError, scan};
use renar_ui_shared::{Nav, Theme, Toasts, Words, spawn_in};

use super::rules::{is_book, isbn13};
use crate::load::is_over;
use crate::typed::Typed;

/// The book an ISBN is on.
#[derive(Debug, Clone, PartialEq)]
pub struct FoundBook {
    /// Its ISBN-13.
    pub isbn: String,
    /// The book.
    pub title: Details,
    /// The edition the ISBN names.
    pub edition: Edition,
}

/// What the panel says under the field.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Outcome {
    /// Nothing.
    Quiet,
    /// The book is being looked for.
    Looking,
    /// No book has that ISBN.
    Unknown,
    /// The ISBN is wrong, and why.
    Refused(String),
    /// The camera didn't help: a text to translate.
    NoScan(&'static str),
}

/// The panel, whether it is on screen or not.
#[derive(Clone, Copy, PartialEq)]
pub struct Isbn {
    pub(super) typed: Typed,
    pub(super) outcome: Signal<Outcome>,
    shown: Signal<bool>,
    /// Counts the lookups: only the newest one acts.
    lookup: CopyValue<u64>,
    onfound: Callback<FoundBook>,
    scope: ScopeId,
}

/// The state of a panel; `onfound` gets each book found while the reader is still on the screen that looked for it.
#[must_use]
pub fn use_isbn(onfound: impl FnMut(FoundBook) + 'static) -> Isbn {
    let onfound = use_callback(onfound);
    use_hook(|| Isbn {
        typed: Typed::new(),
        outcome: Signal::new(Outcome::Quiet),
        shown: Signal::new(false),
        lookup: CopyValue::new(0),
        onfound,
        scope: current_scope_id(),
    })
}

impl Isbn {
    /// Whether the panel is to be drawn; the caller is redrawn when it changes.
    #[must_use]
    pub fn is_shown(self) -> bool {
        *self.shown.read()
    }

    /// Shows the panel, or hides it with all it says.
    pub fn toggle(mut self) {
        self.give_up();
        let shown = *self.shown.peek();
        self.shown.set(!shown);
    }

    /// Hides the panel; what is typed stays for the next time.
    pub fn close(mut self) {
        self.give_up();
        self.shown.set(false);
    }

    /// Whoever asked for a book wants something else now: an answer on its way does nothing any more.
    pub fn give_up(mut self) {
        *self.lookup.write() += 1;
        self.outcome.set(Outcome::Quiet);
    }

    fn run(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.scope, work);
    }

    /// Looks for the book of the ISBN typed.
    pub fn look_up(mut self) {
        let lookup = *self.lookup.peek() + 1;
        self.lookup.set(lookup);
        let words = consume_context::<Words>();
        let isbn = match isbn13(&self.typed.now()) {
            Ok(isbn) => isbn,
            Err(problem) => return self.refuse(words.tr(problem).to_owned()),
        };
        self.outcome.set(Outcome::Looking);
        let place = open_screen();
        self.run(async move {
            let answer = consume_context::<Api>().isbn(&isbn, words.lang()).await;
            let over = answer.as_ref().is_err_and(is_over);
            if over || *self.lookup.peek() != lookup {
                return;
            }
            if open_screen() == place {
                self.answered(isbn, answer);
            } else {
                self.outcome.set(Outcome::Quiet); // nobody is there to read it, or to be sent to a book
            }
        });
    }

    fn answered(mut self, isbn: String, answer: Result<IsbnLookup, ApiError>) {
        let words = consume_context::<Words>();
        match answer {
            Ok(IsbnLookup { title, edition }) => {
                self.outcome.set(Outcome::Quiet);
                self.onfound.call(FoundBook {
                    isbn,
                    title,
                    edition,
                });
            }
            Err(error) if error.is_missing() => self.outcome.set(Outcome::Unknown),
            Err(error @ ApiError::Refused { status: 422, .. }) => self.refuse(words.error(&error)),
            Err(error) => {
                self.outcome.set(Outcome::Quiet);
                consume_context::<Toasts>().complain(words.error(&error));
            }
        }
    }

    /// Says why the ISBN isn't one, and returns the cursor to it.
    fn refuse(mut self, why: String) {
        self.outcome.set(Outcome::Refused(why));
        self.typed.focus();
    }

    /// Opens the camera; the ISBN it reads is looked for.
    pub fn scan(self) {
        self.run(async move {
            let end = scan(&look()).await;
            self.scanned(end);
        });
    }

    fn scanned(mut self, end: Result<Scan, ScanError>) {
        match end {
            Ok(Scan::Closed) => return,
            Ok(Scan::Type) => self.typed.focus(),
            Ok(Scan::Isbn(code)) if is_book(&code) => {
                self.typed.write(&code);
                self.look_up();
            }
            Ok(Scan::Isbn(_)) => self.no_scan("That's not a book barcode"),
            Ok(Scan::Denied) => {
                self.no_scan(
                    "Camera access was refused. Allow it in the system settings, or type the ISBN.",
                );
            }
            Err(error) => {
                tracing::warn!(%error, "couldn't scan a book's barcode");
                self.no_scan("Couldn't scan the barcode");
            }
        }
        self.shown.set(true);
    }

    fn no_scan(mut self, why: &'static str) {
        self.outcome.set(Outcome::NoScan(why));
    }
}

/// The screen the reader is on.
fn open_screen() -> Option<u64> {
    let layers = consume_context::<Nav>().layers();
    layers
        .into_iter()
        .find(|layer| layer.open)
        .map(|layer| layer.key)
}

/// The camera screen's words and colours: it is Android's own and knows neither.
fn look() -> Look {
    let words = consume_context::<Words>();
    let colours = consume_context::<Signal<Theme>>().peek().look();
    let colour = |name| colours.get(name).to_string();
    Look {
        title: words.tr("Scan a book's barcode").to_owned(),
        hint: words
            .tr("Point the camera at the barcode on the back of the book")
            .to_owned(),
        not_book: words.tr("That's not a book barcode").to_owned(),
        close: words.tr("Close").to_owned(),
        reason: words
            .tr("Allow the camera to read the ISBN barcode on a book")
            .to_owned(),
        type_isbn: words.tr("Type the ISBN").to_owned(),
        light: words.tr("Light on or off").to_owned(),
        accent: colour("primary"),
        error: colour("error"),
        on_error: colour("on_error"),
    }
}

#[cfg(test)]
mod tests;
