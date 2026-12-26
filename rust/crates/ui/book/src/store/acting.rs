/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.621938
+ Revised: 	2026/12/26 19:40:37.398876
*/

//! What the buttons of a book's page do.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::{Api, ApiError, Part};
use renar_ui_shared::{Change, Changes, remove_from_library};
use renar_ui_watch::complain;

use super::Book;
use crate::facts::new_entry;

impl Book {
    /// Whether one of the page's buttons is waiting for its answer; the caller is redrawn when it changes.
    pub fn is_busy(self) -> bool {
        self.home.is_busy()
    }

    /// The ISBN that led here, when the reader's edition is another; the caller is redrawn when it changes.
    pub fn other_isbn(self) -> Option<String> {
        let entry = self.entry.read();
        let edition = entry.as_ref().and_then(|entry| entry.edition.as_ref());
        let own = edition.and_then(|edition| edition.isbn_13.as_ref());
        self.opening
            .read()
            .isbn
            .clone()
            .filter(|isbn| own != Some(isbn))
    }

    /// Puts the book in the library.
    pub fn add(self) {
        let new = new_entry(
            &self.opening.read(),
            self.details.peek().as_ref(),
            self.words.lang(),
        );
        self.once(move |api| async move { api.add_entry(&new).await });
    }

    /// Takes the book out of the library. The page stays, and offers to add it.
    pub fn remove(self) {
        let Some(entry) = self.entry_id() else {
            return;
        };
        self.home.run(async move {
            if let Err(error) = remove_from_library(entry).await {
                complain(&error, None);
            }
        });
    }

    /// The reader's edition is the one whose ISBN led here.
    pub fn switch_edition(self) {
        let Some(entry) = self.entry_id() else {
            return;
        };
        let change = EntryChange {
            isbn: Some(self.opening.read().isbn.clone()),
            ..EntryChange::default()
        };
        self.once(move |api| async move { api.change_entry(entry, &change).await });
    }

    /// Starts the finished book anew.
    pub fn read_again(self) {
        let Some(entry) = self.entry_id() else {
            return;
        };
        let changes = consume_context::<Changes>();
        let send = move |api: Api| async move {
            api.rewatch(entry, Part::Whole).await?;
            let fresh = api.entry(entry).await.ok();
            changes.note(
                fresh
                    .clone()
                    .map_or(Change::Everything, |entry| Change::Entry(Box::new(entry))),
            );
            Ok::<_, ApiError>(fresh)
        };
        self.home.once(send, move |fresh| {
            if let Some(entry) = fresh {
                self.take(entry);
            }
        });
    }

    /// Sends what one of the page's buttons asks for, one at a time, and tells every screen of the entry it answers.
    fn once<F>(self, send: impl FnOnce(Api) -> F)
    where
        F: Future<Output = Result<Entry, ApiError>> + 'static,
    {
        let changes = consume_context::<Changes>();
        let telling = move |api| {
            let sending = send(api);
            async move {
                let saved = sending.await;
                saved.inspect(|entry| changes.note(Change::Entry(Box::new(entry.clone()))))
            }
        };
        self.home.once(telling, move |entry| self.take(entry));
    }
}
