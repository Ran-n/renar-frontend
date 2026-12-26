/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.579698
+ Revised: 	2026/12/26 19:40:37.370063
*/

//! A book on its page: what is known of it, loading the rest, and changing the reader's entry.

mod acting;

use dioxus::prelude::*;
use renar_model_api::{Details, Entry, Kind};
use renar_platform_api::{Api, ApiError, TitleRef};
use renar_ui_shared::{Change, Opening, Words, use_changes, use_words};
use renar_ui_talk::{Home, is_over, use_home};
use renar_ui_watch::complain;

use crate::facts::Facts;

/// Whether it is known if the book is in the reader's library.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Known {
    /// Not yet.
    Waiting,
    /// It couldn't be found out, and why.
    Failed(String),
    /// Yes: the entry is the reader's, or there is none.
    Loaded,
}

/// The book, for the parts of its page to draw and act on.
#[derive(Clone, Copy, PartialEq)]
pub struct Book {
    opening: CopyValue<Opening>,
    /// The reader's entry.
    pub entry: Signal<Option<Entry>>,
    /// What the catalog says of the book.
    pub details: Signal<Option<Details>>,
    /// Whether `entry` is known.
    pub known: Signal<Known>,
    /// Counts the loads of the entry: only the newest one is shown, and none that started before a change.
    load: CopyValue<u32>,
    home: Home,
    words: Words,
}

/// The book of `opening`, shown as far as it is known and already loading the rest.
pub fn use_book(opening: &Opening) -> Book {
    let entry = opening.entry.as_deref().cloned();
    let known = if entry.is_some() {
        Known::Loaded
    } else {
        Known::Waiting
    };
    let book = Book {
        opening: use_hook(|| CopyValue::new(opening.clone())),
        entry: use_signal(|| entry),
        details: use_signal(|| None),
        known: use_signal(|| known),
        load: use_hook(|| CopyValue::new(0)),
        home: use_home(),
        words: use_words(),
    };
    use_hook(|| book.load());
    use_changes(move |change| book.hear(change));
    book
}

impl Book {
    /// What discussions and ratings know the book by; the caller is redrawn when it changes.
    pub fn title(self) -> TitleRef {
        let (opening, entry) = (self.opening.read(), self.entry.read());
        let own = entry.as_ref();
        TitleRef {
            kind: Kind::Book,
            id: own.and_then(|entry| entry.title_id).or(opening.title_id),
            name: own.map_or_else(|| opening.name.clone(), |entry| entry.title.clone()),
        }
    }

    /// The book's id in the catalog, without following changes.
    pub fn title_id(self) -> Option<i64> {
        let entry = self.entry.peek();
        let own = entry.as_ref().and_then(|entry| entry.title_id);
        own.or(self.opening.read().title_id)
    }

    /// The id of the reader's entry, without following changes.
    pub fn entry_id(self) -> Option<i64> {
        self.entry.peek().as_ref().map(|entry| entry.id)
    }

    /// The lines beside the cover.
    pub fn facts(self) -> Facts {
        Facts::new(
            &self.opening.read(),
            self.entry.read().as_ref(),
            self.details.read().as_ref(),
        )
    }

    /// Loads all of it again. What is on screen stays until the answers come.
    pub fn load(self) {
        self.load_entry();
        self.load_details();
    }

    /// Loads it after a failure, saying so.
    pub fn retry(mut self) {
        self.known.set(Known::Waiting);
        self.load();
    }

    /// Drops the answers still on their way. The number of the load that starts now.
    fn next_load(mut self) -> u32 {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        load
    }

    fn load_entry(mut self) {
        let load = self.next_load();
        self.home.run(async move {
            let answer = self.fetch_entry().await;
            if *self.load.peek() != load {
                return;
            }
            match answer {
                Ok(Some(entry)) => self.take(entry),
                Ok(None) => {
                    self.forget();
                    self.known.set(Known::Loaded);
                }
                Err(error) if is_over(&error) => {}
                Err(error) => self.failed(&error),
            }
        });
    }

    async fn fetch_entry(self) -> Result<Option<Entry>, ApiError> {
        let api = consume_context::<Api>();
        let (entry, title) = (self.entry_id(), self.title_id());
        match (entry, title) {
            (Some(entry), _) => match api.entry(entry).await {
                // another device removed it; it may be there again as a new one
                Err(error) if error.is_missing() => self.fetch_by_title(title).await,
                answer => answer.map(Some),
            },
            (None, title) => self.fetch_by_title(title).await,
        }
    }

    async fn fetch_by_title(self, title: Option<i64>) -> Result<Option<Entry>, ApiError> {
        match title {
            Some(title) => consume_context::<Api>().entry_of(title).await,
            None => Ok(None),
        }
    }

    /// The book left the library. It keeps its place in the catalog, so it can be added again.
    fn forget(mut self) {
        let title = self.title_id();
        self.opening.write().title_id = title;
        self.entry.set(None);
    }

    /// The page stays when there is one to show.
    fn failed(mut self, error: &ApiError) {
        if *self.known.peek() == Known::Loaded {
            complain(error, None);
        } else {
            tracing::warn!(%error, "a book's page couldn't be loaded");
            self.known.set(Known::Failed(self.words.error(error)));
        }
    }

    /// The page does without: the library knows enough of the book.
    fn load_details(mut self) {
        let Some(title) = self.title_id() else {
            return;
        };
        self.home.run(async move {
            let api = consume_context::<Api>();
            match api.details(title, self.words.lang()).await {
                Ok(details) => self.details.set(Some(details)),
                Err(error) if is_over(&error) => {}
                Err(error) => tracing::warn!(%error, "a book's details couldn't be loaded"),
            }
        });
    }

    /// The reader's entry is `entry` now, whatever a load that is still on its way says.
    pub fn take(mut self, entry: Entry) {
        self.next_load();
        let had_title = self.title_id().is_some();
        self.entry.set(Some(entry));
        self.known.set(Known::Loaded);
        if !had_title {
            self.load_details();
        }
    }

    /// Something changed on this device or another.
    fn hear(self, change: Change) {
        match change {
            Change::Entry(entry) if self.is_mine(&entry) => self.take(*entry),
            Change::Removed(entry) if Some(entry) == self.entry_id() => {
                self.next_load();
                self.forget();
            }
            Change::Everything => self.load(),
            Change::Entry(_) | Change::Removed(_) => {}
        }
    }

    fn is_mine(self, entry: &Entry) -> bool {
        let same_title = entry.title_id.is_some() && entry.title_id == self.title_id();
        same_title || Some(entry.id) == self.entry_id()
    }
}
