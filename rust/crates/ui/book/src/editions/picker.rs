/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.137136
+ Revised: 	2026/12/25 02:50:27.137136
*/

//! The editions there are and the one the reader chooses.

use dioxus::prelude::*;
use renar_model_api::{Edition, EntryChange};
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Words, use_words};
use renar_ui_talk::{Home, is_over, use_home};
use renar_ui_watch::complain;

use crate::store::Book;

/// How many the server lists at a time.
const PAGE: usize = 50;

/// An edition the reader chose.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Choice {
    /// One of the list, by its id.
    Listed(i64),
    /// The one with this ISBN.
    Isbn(String),
}

/// The list of editions.
#[derive(Debug, Clone, PartialEq)]
pub enum Rows {
    /// None has come yet.
    Waiting,
    /// The first ones couldn't be loaded, and why.
    Failed(String),
    /// The ones loaded so far.
    Listed(Vec<Edition>),
}

/// The list's state. It outlives the list, which can be closed while more are on their way.
#[derive(Clone, Copy, PartialEq)]
pub struct Picker {
    book: Book,
    /// Whether it is open.
    pub open: Signal<bool>,
    /// The editions.
    pub rows: Signal<Rows>,
    /// Whether the server has more.
    pub has_more: Signal<bool>,
    /// Whether some are on their way.
    pub loading: Signal<bool>,
    home: Home,
    words: Words,
}

/// The change of an entry that saves `choice`.
pub fn change(choice: Option<Choice>) -> EntryChange {
    let mut change = EntryChange::default();
    match choice {
        Some(Choice::Listed(edition)) => change.edition_id = Some(Some(edition)),
        Some(Choice::Isbn(isbn)) => change.isbn = Some(Some(isbn)),
        None => {}
    }
    change
}

/// The editions of `book`, not loaded until they are asked for.
pub fn use_picker(book: Book) -> Picker {
    Picker {
        book,
        open: use_signal(|| false),
        rows: use_signal(|| Rows::Waiting),
        has_more: use_signal(|| false),
        loading: use_signal(|| false),
        home: use_home(),
        words: use_words(),
    }
}

impl Picker {
    /// Opens the list, or closes it.
    pub fn toggle(mut self) {
        let open = !*self.open.peek();
        self.open.set(open);
        if open && self.count() == 0 {
            self.load();
        }
    }

    fn count(self) -> usize {
        match &*self.rows.peek() {
            Rows::Listed(editions) => editions.len(),
            Rows::Waiting | Rows::Failed(_) => 0,
        }
    }

    /// Loads the next ones, unless some are on their way.
    pub fn load(mut self) {
        if *self.loading.peek() {
            return;
        }
        let Some(title) = self.book.title_id() else {
            self.rows.set(Rows::Listed(Vec::new()));
            return;
        };
        let from = self.count();
        if from == 0 {
            self.rows.set(Rows::Waiting);
        }
        self.loading.set(true);
        self.home.run(async move {
            let api = consume_context::<Api>();
            let answer = api.editions(title, self.words.lang(), from).await;
            self.loading.set(false);
            self.answered(from, answer);
        });
    }

    fn answered(mut self, from: usize, answer: Result<Vec<Edition>, ApiError>) {
        match answer {
            Ok(new) => {
                self.has_more.set(new.len() == PAGE);
                let mut rows = self.rows.write();
                if let Rows::Listed(editions) = &mut *rows {
                    editions.extend(new);
                } else {
                    *rows = Rows::Listed(new);
                }
            }
            Err(error) if is_over(&error) => {}
            Err(error) if from == 0 => {
                tracing::warn!(%error, "a book's editions couldn't be loaded");
                self.rows.set(Rows::Failed(self.words.error(&error)));
            }
            Err(error) => complain(&error, None),
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::EntryChange;

    use super::{Choice, change};

    #[test]
    fn a_choice_is_sent_by_its_id_or_by_its_isbn_and_never_by_both() {
        let listed = EntryChange {
            edition_id: Some(Some(7)),
            ..EntryChange::default()
        };
        assert_eq!(change(Some(Choice::Listed(7))), listed);
        let typed = EntryChange {
            isbn: Some(Some("9780306406157".into())),
            ..EntryChange::default()
        };
        assert_eq!(change(Some(Choice::Isbn("9780306406157".into()))), typed);
    }
}
