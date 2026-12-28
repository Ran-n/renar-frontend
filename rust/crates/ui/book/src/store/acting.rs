/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.621938
+ Revised: 	2026/12/28 14:33:28.215071
*/

//! What the buttons of a book's page do.

use dioxus::prelude::*;
use renar_model_api::EntryChange;
use renar_platform_api::{Api, ApiError, Part};
use renar_ui_shared::{Change, Changes, remove_from_library, write_entry};
use renar_ui_talk::Job;
use renar_ui_watch::complain;

use super::Book;
use crate::facts::new_entry;

impl Book {
    /// Whether one of the page's buttons is waiting for its answer; the caller is redrawn when it changes.
    pub fn is_busy(self) -> bool {
        self.home.is_busy(Job::Book)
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
        let changes = consume_context::<Changes>();
        let send = move |api: Api| async move {
            let added = api.add_entry(&new).await;
            added.inspect(|entry| changes.note(Change::Entry(Box::new(entry.clone()))))
        };
        self.home
            .once(Job::Book, send, move |entry| self.take(entry));
    }

    /// Takes the book out of the library. The page stays, and offers to add it.
    pub fn remove(self) {
        let Some(entry) = self.entry_id() else {
            return;
        };
        self.home
            .run(remove_from_library(entry, |error| complain(error, None)));
    }

    /// The reader's edition is the one whose ISBN led here.
    pub fn switch_edition(mut self) {
        let Some(entry) = self.entry_id() else {
            return;
        };
        *self.switched.write() += 1;
        let change = EntryChange {
            isbn: Some(self.opening.read().isbn.clone()),
            ..EntryChange::default()
        };
        let send = move |api: Api| {
            let changing = async move { api.change_entry(entry, &change).await };
            write_entry(entry, changing, |saved| Some(saved))
        };
        self.home
            .once(Job::Book, send, move |entry| self.take(entry));
    }

    /// Starts the finished book anew.
    pub fn read_again(self) {
        let Some(entry) = self.entry_id() else {
            return;
        };
        let send = move |api: Api| {
            let starting = async move {
                api.rewatch(entry, Part::Whole).await?;
                Ok::<_, ApiError>(api.entry(entry).await.ok())
            };
            write_entry(entry, starting, Option::as_ref)
        };
        self.home.once(Job::Book, send, move |fresh| {
            if let Some(entry) = fresh {
                self.take(entry);
            }
        });
    }
}
